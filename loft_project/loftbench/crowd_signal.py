"""Can a controller tell a benign flash crowd from a low-rate flow table overflow attack by whether a
host's entries are refreshed? (Exploratory, offline; before any preregistration of a crowd guard.)

A low-rate attacker keeps each entry alive by sending a packet before the idle timeout, again and
again. A crowd flow sends a few packets and goes quiet. At the controller's 1 s polls, an entry is
"refreshed" when its packet counter rises after at least IDLE_POLLS polls without change, while the
entry is still alive (gap below the idle timeout). Feature `idle_polls` of loftbench.features is the
same count.

Rebuilds the exact packet schedules the testbed hosts sent (loftbench.traffic.build_traffic, as
testbed/traffic_driver.py does) for T1B at benign scale 0.5: the round-2 crowds (F2, F2H, seed 4187)
and every campaign attack (seed 4160). For each kind of flow it reports, per host, the share of flows
that were refreshed within their first REFRESH_BY seconds, and the time to the first refresh.

Gate G0 of docs/crowdguard_prereg.md (section 3): a flow is refreshed when a packet of it comes at least
G_MIN s and less than IDLE s after its previous packet; a host's refresh share at time t is the share
of its flows seen in (t - WINDOW, t] that were refreshed at least once by t. G0 passes if the crowd
host's share stays at most 0.3 during each crowd and the 10 s after it (F2H, seed 4187), and every
attacker host's share is at least 0.7 from 20 s after the attack starts to the end of the run, for all
seven attacks (seed 4160). Seconds in which a host has no flow in the window are skipped.

    PYTHONPATH=. ~/.venvs/loft/bin/python -B -m loftbench.crowd_signal   # writes results/crowd_signal/report.md

Gate G0 of docs/keepalive_prereg.md (section 5), with --keepalive: a host's keep-alive count K_h(t) is
the number of its flows refreshed (gap of at least G_MIN s and less than IDLE s) at least KA_REFRESHES
times in (t - WINDOW, t] with at most KA_PKTS packets per refresh on average in that window. Packet
and refresh times are counted at the poll that follows them (1 s polls). G0a: every benign host's
K_h < 50 at every second (no crowd, no attack); G0b: the crowd host's K_h < 50 during each crowd and
the 10 s after it (F2H and RH); G0c: every attacker reaches K_h >= 100 within 60 s of the attack's
start (50 s) and stays at or above 100 to the end; Pulse reaches 100 within 20 s of the start of each
on period. Seeds 4300-4302.

    PYTHONPATH=. ~/.venvs/loft/bin/python -B -m loftbench.crowd_signal --keepalive   # results/keepalive_gate/report.md
"""
import dataclasses
import os
import sys

import numpy as np

from .config import attack_variant
from .data import profile_of
from .ports import assign_ports
from .traffic import KIND_CODE, build_traffic, replay_crowd

OUT = "results/crowd_signal"
IDLE = 10.0          # switch idle timeout (s)
IDLE_POLLS = 2       # polls without change before a packet counts as a refresh
REFRESH_BY = 20.0    # look at each flow's first 20 s
G_MIN = 2.0         # G0: shortest gap that counts as a refresh (s)
WINDOW = 30.0       # G0: refresh share over the host's flows seen in the last 30 s
DUR = 300
CROWD_HOST = 2      # F<k>H: benign host 2 (d1h3) sends every crowd flow
ATTACKS = ["A2", "A5", "A7", "A4", "E9P", "A6", "EVX"]
KA_OUT = "results/keepalive_gate"
KA_SEEDS = (4300, 4301, 4302)
KA_REFRESHES = 2    # refreshes in the window for a flow to count as kept alive
KA_PKTS = 4         # at most this many packets per refresh on average
KA_BENIGN = 50      # G0a, G0b: benign and crowd hosts stay below this
KA_ATTACK = 100     # G0c: attackers reach and keep this
ATTACK_START = 50.0
KA_ATTACKS = ATTACKS + ["DIL"]
NAME = {"DIL": "DIL", "A2": "G2", "A5": "Spoof", "A7": "Pulse", "A4": "Mimic", "E9P": "Aware", "A6": "Slow", "EVX": "EVX"}


def schedule(variant, seed, crowd=None, one_host=False, n_att=None):
    prof, didx = profile_of("T1B")
    if hasattr(prof, "loop"):
        prof = dataclasses.replace(prof, loop=True)
    prof = dataclasses.replace(prof, rate_pps=0.5 * prof.rate_pps)
    if crowd:
        prof = dataclasses.replace(prof, flash_mult=float(crowd))
    v = attack_variant(variant) if variant else None
    if v is not None and n_att is not None:
        v = dataclasses.replace(v, n_attackers=n_att)
    tr = build_traffic(prof, didx, v, seed, 300.0, 50.0)
    tr = assign_ports(tr, "dedicated")
    if one_host:
        tr.flow_port[tr.flow_kind == KIND_CODE["flash"]] = CROWD_HOST
    return tr


def host_share(tr, port):
    """Per second t = 0..DUR: (flows of the host seen in (t - WINDOW, t], of which refreshed by t)."""
    sel = tr.flow_port[tr.pkt_fid] == port
    t, f = tr.pkt_t[sel], tr.pkt_fid[sel]
    order = np.lexsort((t, f))
    t, f = t[order], f[order]
    seen, ref = np.zeros(DUR + 2), np.zeros(DUR + 2)
    start = np.flatnonzero(np.r_[True, f[1:] != f[:-1]])
    for a, b in zip(start, np.r_[start[1:], len(f)]):
        tt = t[a:b]
        gap = np.diff(tt)
        hit = np.flatnonzero((gap >= G_MIN) & (gap < IDLE))
        first_ref = np.ceil(tt[hit[0] + 1]) if len(hit) else np.inf
        secs = np.unique(np.ceil(tt).astype(int))
        # Seen at t when it has a packet in (t - WINDOW, t]: the union of [s, s + WINDOW) over its seconds.
        brk = np.flatnonzero(np.diff(secs) >= WINDOW)
        for lo, hi in zip(secs[np.r_[0, brk + 1]], secs[np.r_[brk, len(secs) - 1]] + int(WINDOW)):
            lo, hi = min(lo, DUR + 1), min(hi, DUR + 1)
            seen[lo] += 1
            seen[hi] -= 1
            r = max(lo, int(first_ref)) if np.isfinite(first_ref) else hi
            if r < hi:
                ref[r] += 1
                ref[hi] -= 1
    return np.cumsum(seen)[:DUR + 1], np.cumsum(ref)[:DUR + 1]


def keepalive_count(tr, port):
    """K_h(t) for t = 0..DUR for the host on `port`."""
    sel = tr.flow_port[tr.pkt_fid] == port
    t, f = tr.pkt_t[sel], tr.pkt_fid[sel]
    order = np.lexsort((t, f))
    t, f = t[order], f[order]
    k = np.zeros(DUR + 1, int)
    start = np.flatnonzero(np.r_[True, f[1:] != f[:-1]])
    for a, b in zip(start, np.r_[start[1:], len(f)]):
        tt = t[a:b]
        gap = np.diff(tt)
        r = np.ceil(tt[1:][(gap >= G_MIN) & (gap < IDLE)])
        if len(r) < KA_REFRESHES:
            continue
        p = np.ceil(tt)
        secs = np.arange(int(r[KA_REFRESHES - 1]), min(DUR, int(r[-1]) + int(WINDOW) - 1) + 1)
        nr = np.searchsorted(r, secs, "right") - np.searchsorted(r, secs - WINDOW, "right")
        npk = np.searchsorted(p, secs, "right") - np.searchsorted(p, secs - WINDOW, "right")
        k[secs[(nr >= KA_REFRESHES) & (npk <= KA_PKTS * nr)]] += 1
    return k


def on_periods(tr, port):
    """Start times of an attacker's on periods: its first packet, and every packet after a gap of
    more than 20 s (Pulse's off period is 30 s; other attacks never pause that long)."""
    t = np.sort(tr.pkt_t[tr.flow_port[tr.pkt_fid] == port])
    return t[np.r_[0, np.flatnonzero(np.diff(t) > 20.0) + 1]]


def main_keepalive():
    os.makedirs(KA_OUT, exist_ok=True)
    L = ["# Gate G0 of the keep-alive study (offline)", "",
         "docs/keepalive_prereg.md, section 5. Schedules as sent on the testbed (T1B, benign scale 0.5), "
         "seeds 4300-4302. K_h(t): flows of host h refreshed (gap 2-10 s) at least twice in (t - 30 s, t], "
         "with at most 4 packets per refresh on average; counted at every 1 s poll.", "",
         "| Check | Host | Seed | Seconds | K_h smallest | K_h largest | Reached 100 at (s) | Rule | Result |",
         "|---|---|---|---|---|---|---|---|---|"]
    ok = {"G0a": True, "G0b": True, "G0c": True}
    desc = []

    def row(check, host, seed, k, ts, reach, rule, p):
        ok[check] &= bool(p)
        L.append(f"| {check} | {host} | {seed} | {len(ts)} | {k[ts].min()} | {k[ts].max()} | {reach} | {rule} | "
                 f"{'pass' if p else 'fail'} |")

    for seed in KA_SEEDS:
        tr = schedule(None, seed)
        for port in sorted(set(tr.flow_port[tr.flow_owner < 0].tolist())):
            k = keepalive_count(tr, port)
            ts = np.arange(DUR + 1)
            row("G0a", f"benign host {port + 1}", seed, k, ts, "-", "largest < 50", k.max() < KA_BENIGN)
        f2h = schedule(None, seed, crowd=2, one_host=True)
        for lab, tc in (("F2H", f2h), ("RH", replay_crowd(f2h, seed, float(DUR)))):
            k = keepalive_count(tc, CROWD_HOST)
            ts = np.array(sorted({x for a, b in crowd_windows(tc)
                                  for x in range(int(np.floor(a)), int(np.ceil(b)) + 11) if x <= DUR}))
            row("G0b", f"crowd host d1h3, {lab}, crowds and 10 s after", seed, k, ts, "-", "largest < 50",
                k[ts].max() < KA_BENIGN)
            desc.append(f"| {lab} | {seed} | {k.max()} | "
                        f"{int((tc.flow_kind[np.unique(tc.pkt_fid)] == KIND_CODE['flash']).sum()):,} |")
        print(seed, "G0a G0b", flush=True)
        for v in KA_ATTACKS:
            tr = schedule(v, seed)
            for port in sorted(set(tr.flow_port[tr.flow_owner >= 0].tolist())):
                k = keepalive_count(tr, port)
                if v == "A7":
                    for s0 in on_periods(tr, port):
                        s0 = int(np.ceil(s0))
                        if s0 + 20 > DUR:
                            continue
                        ts = np.arange(s0, s0 + 21)
                        hit = np.flatnonzero(k[ts] >= KA_ATTACK)
                        reach = f"{ts[hit[0]]}" if len(hit) else "never"
                        row("G0c", f"Pulse attacker port {port}, on period from {s0} s", seed, k, ts, reach,
                            "reaches 100 within 20 s", len(hit) > 0)
                    continue
                hit = np.flatnonzero(k >= KA_ATTACK)
                first = int(hit[0]) if len(hit) else DUR + 1
                p = first <= ATTACK_START + 60 and (k[first:] >= KA_ATTACK).all()
                ts = np.arange(min(first, DUR), DUR + 1)
                row("G0c", f"{NAME[v]} attacker port {port}, from first reach to 300 s", seed, k, ts,
                    first if first <= DUR else "never", "by 110 s, then >= 100", p)
            print(seed, v, flush=True)
    L += ["", "Crowd host d1h3, whole run (not tested):", "", "| Crowd | Seed | K_h largest | Crowd flows |",
          "|---|---|---|---|"] + desc
    L += ["", "| Part | Result |", "|---|---|"] + [f"| {a} | {'pass' if b else 'fail'} |" for a, b in ok.items()]
    L += ["", f"G0: {'pass' if all(ok.values()) else 'fail'}"]
    open(f"{KA_OUT}/report.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


def crowd_windows(tr):
    fids, idx = np.unique(tr.pkt_fid, return_index=True)      # packets are sorted by time
    st = np.sort(tr.pkt_t[idx][tr.flow_kind[fids] == KIND_CODE["flash"]])
    out = []
    for x in st:
        if out and x - out[-1][1] <= 5:
            out[-1][1] = x
        else:
            out.append([x, x])
    return out


def refresh_stats(tr, flows):
    """For each flow id: time from its first packet to its first refresh (inf if none within
    REFRESH_BY s). A refresh is a packet in a poll that follows >= IDLE_POLLS polls without packets of
    that flow, less than IDLE s after the flow's previous packet."""
    sel = np.isin(tr.pkt_fid, flows)
    t, f = tr.pkt_t[sel], tr.pkt_fid[sel]
    order = np.lexsort((t, f))
    t, f = t[order], f[order]
    out = {}
    start = np.flatnonzero(np.r_[True, f[1:] != f[:-1]])
    end = np.r_[start[1:], len(f)]
    for a, b in zip(start, end):
        tt = t[a:b]
        polls = np.unique(np.floor(tt))
        first = tt[0]
        hit = np.inf
        for p0, p1 in zip(polls[:-1], polls[1:]):
            if p1 - first > REFRESH_BY:
                break
            if p1 - p0 - 1 >= IDLE_POLLS and p1 - p0 < IDLE:
                hit = p1 - np.floor(first)
                break
        out[int(f[a])] = hit
    return out


def summarize(label, tr, flows):
    st = refresh_stats(tr, flows)
    v = np.array(list(st.values()))
    ok = np.isfinite(v)
    med = f"{np.median(v[ok]):.0f}" if ok.any() else "–"
    return f"| {label} | {len(v):,} | {100 * ok.mean():.1f} | {med} |"


def main():
    os.makedirs(OUT, exist_ok=True)
    L = ["# Refresh signal: flash crowds against low-rate attacks (offline, exploratory)", "",
         f"Schedules as sent on the testbed (T1B, benign scale 0.5). A flow is refreshed when it sends after "
         f">= {IDLE_POLLS} idle polls and within the {IDLE:.0f} s idle timeout; counted in its first "
         f"{REFRESH_BY:.0f} s.", "",
         "| Flows | Number | Refreshed (%) | Median time to first refresh (s) |", "|---|---|---|---|"]
    tr = schedule(None, 4187, crowd=2)
    crowd = np.flatnonzero(tr.flow_kind == KIND_CODE["flash"])
    benign = np.flatnonzero((tr.flow_kind != KIND_CODE["flash"]) & (tr.flow_owner < 0))
    L.append(summarize("Flash crowd F2 (seed 4187)", tr, crowd))
    L.append(summarize("Benign replay T1B (seed 4187)", tr, benign))
    for i in range(4):
        L.append(summarize(f"Benign replay, host {i + 1}", tr, benign[tr.flow_port[benign] == i]))
    for v in ATTACKS:
        tr = schedule(v, 4160)
        att = np.flatnonzero(tr.flow_owner >= 0)
        L.append(summarize(f"Attack {NAME[v]} (seed 4160)", tr, att))
        print(v, flush=True)
    # Gate G0 (docs/crowdguard_prereg.md, section 3).
    L += ["", "## Gate G0 (refresh share per host, 30 s window)", "",
          "| Host | Seconds checked | Share: smallest | largest | Rule | Result |", "|---|---|---|---|---|---|"]
    ok = True
    tr = schedule(None, 4187, crowd=2, one_host=True)
    seen, ref = host_share(tr, CROWD_HOST)
    ts = sorted({int(x) for a, b in crowd_windows(tr) for x in range(int(np.floor(a)), int(np.ceil(b)) + 11)
                 if x <= DUR and seen[x] > 0})
    sh = ref[ts] / seen[ts]
    p = sh.max() <= 0.3
    ok &= p
    L.append(f"| Crowd host d1h3, F2H seed 4187, crowds and 10 s after | {len(ts)} | {sh.min():.2f} | "
             f"{sh.max():.2f} | largest <= 0.3 | {'pass' if p else 'fail'} |")
    for v in ATTACKS:
        tr = schedule(v, 4160)
        for port in sorted(set(tr.flow_port[tr.flow_owner >= 0].tolist())):
            seen, ref = host_share(tr, port)
            ts = [x for x in range(70, DUR + 1) if seen[x] > 0]
            sh = ref[ts] / seen[ts]
            p = sh.min() >= 0.7
            ok &= p
            L.append(f"| {NAME[v]} attacker on port {port}, seed 4160, 70-300 s | {len(ts)} | {sh.min():.2f} | "
                     f"{sh.max():.2f} | smallest >= 0.7 | {'pass' if p else 'fail'} |")
        print(v, "G0", flush=True)
    L += ["", f"G0: {'pass' if ok else 'fail'}"]
    open(f"{OUT}/report.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


AD_OUT = "results/adaptive_gate"
AD_SEEDS = (4399, 4400, 4401, 4402)
AD1_OUT = "results/adaptive1_gate"
AD1_SEEDS = (4409, 4410, 4411, 4412)


def held(tr, port):
    """Per second t = 0..DUR: the host's flows with a packet in (t - IDLE, t], about its entries
    under no defense."""
    sel = tr.flow_port[tr.pkt_fid] == port
    h = np.zeros(DUR + 2)
    for t in np.unique(np.c_[tr.pkt_fid[sel], np.ceil(tr.pkt_t[sel])], axis=0)[:, 1]:
        if t <= DUR:
            h[int(t)] += 1
            h[min(int(t) + int(IDLE), DUR + 1)] -= 1
    return np.cumsum(h)[:DUR + 1]


def main_adaptive(one=False):
    """Gate G0a of docs/adaptive_prereg.md (two attackers) or, with one=True, of
    docs/adaptive1_prereg.md (one attacker): every NF and NFX attacker's K_h is 0 at every second."""
    out, seeds, n_att = (AD1_OUT, AD1_SEEDS, 1) if one else (AD_OUT, AD_SEEDS, None)
    os.makedirs(out, exist_ok=True)
    L = [f"# Gate G0a of the new-flow attacker study{', one attacker' if one else ''} (offline)", "",
         f"docs/adaptive{'1' if one else ''}_prereg.md, section 3. Schedules as sent on the testbed (T1B, "
         f"benign scale 0.5), seeds {seeds[0]} (G0b's run) and {seeds[1]}-{seeds[-1]}"
         f"{', one attacker' if one else ''}. K_h as in docs/keepalive_prereg.md. Flows held: flows "
         "with a packet in the last 10 s, about the entries held without a defense (not tested).", "",
         "| Attack | Seed | Attacker port | K_h largest | Flows held, mean 70-300 s | Flows held, largest | "
         "Packets per second | Result |", "|---|---|---|---|---|---|---|---|"]
    ok = True
    for seed in seeds:
        for v in ("NF", "NFX"):
            tr = schedule(v, seed, n_att=n_att)
            for port in sorted(set(tr.flow_port[tr.flow_owner >= 0].tolist())):
                k = keepalive_count(tr, port)
                h = held(tr, port)
                sel = tr.flow_port[tr.pkt_fid] == port
                pps = sel.sum() / (DUR - ATTACK_START)
                ok &= bool(k.max() == 0)
                L.append(f"| {v} | {seed} | {port} | {k.max()} | {h[70:].mean():.0f} | {h.max():.0f} | "
                         f"{pps:.1f} | {'pass' if k.max() == 0 else 'fail'} |")
            print(seed, v, flush=True)
    L += ["", f"G0a: {'pass' if ok else 'fail'}"]
    open(f"{out}/report.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    if "--keepalive" in sys.argv[1:]:
        main_keepalive()
    elif "--adaptive" in sys.argv[1:]:
        main_adaptive()
    elif "--adaptive1" in sys.argv[1:]:
        main_adaptive(one=True)
    else:
        main()
