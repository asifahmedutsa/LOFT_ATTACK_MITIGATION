"""Summarise one testbed run directory (no root needed).

    python3 testbed/summarize_run.py ~/loft-runs/tb_D1_benign_v3 [--attack-start 50]

Reports, per domain: monitored-table entries over time (before and after the attack
start), TABLE_FULL errors, Packet-Ins, installs vs distinct flows, deletes and demotes,
controller decision time, ping loss and RTT, the E5 new-connection probe (success and
setup time before and after the attack), the flows each host sent, and benign harm:
refused an entry (TABLE_FULL, the defense, or its drop rule) or evicted while active, as
in the simulator; and flows lost on the way to the controller (never installed).
"""
import argparse
import bisect
import csv
import glob
import os
import re
import statistics as st


def is_attacker(mac):
    """Hosts 1-4 are benign, hosts 5 and up attackers (MAC ...:05, :06, ...; the server is :64)."""
    try:
        return 5 <= int(mac[-2:], 16) < 0x64
    except ValueError:
        return False


def _rows(path):
    with open(path) as f:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]


def _stats(v):
    if not v:
        return "n/a"
    return f"mean {st.mean(v):.0f}, max {max(v):.0f}"


def summarize(d, attack_start, capacity=3500):
    out = {}
    for log in sorted(glob.glob(os.path.join(d, "controller_*.csv"))):
        if log.endswith(("_flows.csv", "_macs.csv", "_keys.csv")):
            continue
        dom = os.path.basename(log)[len("controller_"):-4]
        r = _rows(log)
        pre = [x["entries"] for x in r if x["t"] < attack_start]
        post = [x["entries"] for x in r if x["t"] >= attack_start]
        last = r[-1] if r else {}
        with open(log.replace(".csv", "_flows.csv")) as f:
            ev = list(csv.DictReader(f))
        inst = [e for e in ev if e["event"] == "install"]
        key = lambda e: tuple(e[k] for k in ("src", "dst", "proto", "sport", "dport"))  # noqa: E731
        keys = {key(e) for e in inst}
        refused = {key(e) for e in ev if e["event"] == "refused"}
        blocked = {key(e) for e in ev if e["event"] == "blocked"}
        # A deleted or demoted flow that comes back (installed, refused or blocked again) was
        # still active: the simulator's eviction harm.
        last_seen, back = {}, set()
        for e in ev:
            if e["event"] in ("install", "refused", "blocked"):
                last_seen[key(e)] = float(e["t"])
        # Open vSwitch evicts only from a full table: an inferred eviction (loft_ryu_app
        # _evictions) counts only if that switch held >= 98 % of the capacity at the poll it is
        # logged at or the next one; otherwise the entry expired between polls (the inference
        # flagged 1,351 such entries in a benign-only tree run with the tables 42 % full).
        polls = {}
        for e in ev:
            if e["event"] == "evict" and e.get("sw") and e["sw"] not in polls:
                f = os.path.join(d, f"switch_{dom}_{e['sw']}.csv")
                rr_ = _rows(f if os.path.exists(f) else log)
                polls[e["sw"]] = ([x["t"] for x in rr_], [x["entries"] for x in rr_])

        def full_at(sw, t):
            if not sw or sw not in polls:
                return True
            ts, n = polls[sw]
            i = bisect.bisect_left(ts, t - 1e-6)
            return any(n[j] >= 0.98 * capacity for j in (i, i + 1) if j < len(n))
        ev = [e for e in ev if e["event"] != "evict" or full_at(e.get("sw"), float(e["t"]))]
        for e in ev:
            if e["event"] in ("delete", "evict", "ctl_evict") and last_seen.get(key(e), -1.0) > float(e["t"]):
                back.add(key(e))
        drops = [(float(e["t"]), e["src"]) for e in ev if e["event"] == "drop_rule"]
        # Baselines' source blocks (permanent drop rules on a source IP): first time per address.
        src_drops, ingress = {}, {}
        for e in ev:
            if e["event"] == "src_drop":
                src_drops.setdefault(e["src"], float(e["t"]))
            elif e["event"] == "ingress_drop":      # FEVER's block at the host's access port
                ingress.setdefault(e["src"], float(e["t"]))
        t0f = log.replace(".csv", "_t0.txt")
        t0 = float(open(t0f).read()) if os.path.exists(t0f) else None
        info = dict(seconds=round(last.get("t", 0)), entries_before_attack=_stats(pre),
                    entries_after_attack=_stats(post), table_full=int(last.get("table_full", 0)),
                    packet_in=int(last.get("packet_in", 0)), installs=len(inst),
                    distinct_flows_installed=len(keys), distinct_flows_refused=len(refused),
                    deletes=int(last.get("deletes", 0)),
                    evictions=sum(e["event"] == "evict" for e in ev),
                    ctl_evictions=sum(e["event"] == "ctl_evict" for e in ev),
                    demotes=int(last.get("demotes", 0)),
                    decision_ms=_stats([x["decision_ms"] for x in r]))
        ping = os.path.join(d, f"ping_{dom}.txt")
        if os.path.exists(ping):
            txt = open(ping).read()
            m = re.search(r"(\d+) packets transmitted, (\d+) received.*?(\d+(?:\.\d+)?)% packet loss", txt)
            rtt = re.search(r"= ([\d.]+)/([\d.]+)/([\d.]+)", txt)
            if m:
                info["ping"] = f"{m.group(2)}/{m.group(1)} received, {m.group(3)}% loss"
            if rtt:
                info["rtt_ms"] = f"min {rtt.group(1)}, avg {rtt.group(2)}, max {rtt.group(3)}"
        pr = os.path.join(d, f"probe_{dom}.csv")
        t0p = log.replace(".csv", "_t0.txt")
        if os.path.exists(pr) and os.path.exists(t0p):
            # E5 new-connection probe: success and setup time before and after the attack.
            t0c = float(open(t0p).read())
            with open(pr) as f:
                pp = list(csv.DictReader(f))
            for tag, sel in (("pre", lambda t: t < attack_start), ("post", lambda t: t >= attack_start)):
                q = [x for x in pp if sel(float(x["t_wall"]) - t0c)]
                ok = [float(x["connect_ms"]) for x in q if x["ok"] == "1"]
                ok.sort()
                info[f"probe_{tag}_attempts"] = len(q)
                info[f"probe_{tag}_success_pct"] = round(100 * len(ok) / max(len(q), 1), 2)
                info[f"probe_{tag}_connect_ms_median"] = round(st.median(ok), 1) if ok else "n/a"
                info[f"probe_{tag}_connect_ms_p95"] = round(ok[int(0.95 * (len(ok) - 1))], 1) if ok else "n/a"
        ff = os.path.join(d, f"final_flows_{dom}.txt")
        if os.path.exists(ff):
            info["final_dump_flows_lines"] = open(ff).read().strip()
        # The papers' table columns, per monitored switch (one log in the dumbbell, one per
        # switch in the tree): attack share Pa (entries of the attacker hosts, 5 and up, over the
        # capacity), table usage, earliest overflow and seconds at the limit after the attack.
        k_dom = len(out) + 1
        pre = f"00:00:00:00:{k_dom:02x}:"
        sw_logs = sorted(glob.glob(os.path.join(d, f"switch_{dom}_s*.csv")))
        sw_logs = [x for x in sw_logs if not x.endswith(("_macs.csv", "_keys.csv"))] or [log]
        for sl in sw_logs:
            tag = "" if sl == log else "_" + os.path.basename(sl)[:-4].rsplit("_", 1)[1]
            rr = _rows(sl)
            mf = sl.replace(".csv", "_macs.csv")
            pa = {}
            if os.path.exists(mf):
                with open(mf) as f:
                    for x in csv.DictReader(f):
                        if x["mac"].startswith(pre) and is_attacker(x["mac"]):
                            pa[float(x["t"])] = pa.get(float(x["t"]), 0) + int(x["entries"])
            post_r = [x for x in rr if x["t"] >= attack_start]
            cap = capacity
            pas = [pa.get(x["t"], 0) / cap for x in post_r] if os.path.exists(mf) else []
            full = [x["t"] for x in rr if x["entries"] >= 0.99 * cap]
            info[f"attack_share_avg_pct{tag}"] = round(100 * st.mean(pas), 2) if pas else "n/a"
            info[f"attack_share_max_pct{tag}"] = round(100 * max(pas), 2) if pas else "n/a"
            info[f"table_usage_avg_pct{tag}"] = (round(100 * st.mean(x["entries"] for x in post_r) / cap, 2)
                                                 if post_r else "n/a")
            info[f"first_overflow_s{tag}"] = round(min(full) - attack_start, 1) if full else "none"
            info[f"overflow_s_post{tag}"] = sum(1 for x in post_r if x["entries"] >= 0.99 * cap)
            if tag:
                info[f"table_full{tag}"] = int(rr[-1]["table_full"]) if rr else 0
        # Entries the defense deleted (one per flow and switch), for the benign ones below: the
        # detector's false alarms in deployment (docs/final_campaign_prereg.md, section 6).
        info["_deleted"] = [(key(e), float(e["t"])) for e in ev if e["event"] == "delete"]
        info["_refused"], info["_installed"] = refused, keys
        info["_blocked"], info["_back"], info["_drops"], info["_t0"] = blocked, back, drops, t0
        info["drop_rules"] = len(drops)
        info["_src_drops"], info["_ingress"] = src_drops, ingress
        if ingress:
            info["ingress_drops"] = len(ingress)
        # ensguard: hosts the evict-block layer blocked (a host counts once, on any switch).
        # Attackers are the hosts from :05 up (h5, h6, ...), benign hosts :01-:04.
        hb = {e["src"] for e in ev if e["event"] == "host_block"}
        if hb:
            info["hosts_blocked_attack"] = sum(is_attacker(m) for m in hb)
            info["hosts_blocked_benign"] = sum(not is_attacker(m) for m in hb)
            t_hb = [float(e["t"]) for e in ev if e["event"] == "host_block" and is_attacker(e["src"])]
            info["first_attack_block_s"] = round(min(t_hb) - attack_start, 1) if t_hb else "none"
        out[dom] = info
    hosts, benign, first = {}, {}, {}
    for t in sorted(glob.glob(os.path.join(d, "truth_*.csv"))):
        with open(t) as f:
            rows = list(csv.DictReader(f))
        h = os.path.basename(t)[6:-4]
        hosts[h] = (len(rows), sum(r["label"] == "1" for r in rows))
        # Hosts are named d<k>h<i>, k = position of the domain in --domains (1-based).
        k_, i_ = int(h[1:h.index("h")]), int(h[h.index("h") + 1:])
        mac = f"00:00:00:00:{k_:02x}:{i_:02x}"
        for r in rows:
            if r["label"] == "0":
                kk = tuple(r[k] for k in ("src", "dst", "proto", "sport", "dport"))
                benign.setdefault(str(k_), set()).add(kk)
                if r.get("t_first"):
                    first[kk] = (float(r["t_first"]), mac)
    # Benign flows refused an entry at least once (the simulator's rejection harm), and
    # benign flows that never got an entry (needs no refusal log). Domains are matched to
    # host prefixes in sorted-name order, which equals --domains order for D1,D2,D3.
    for k, info in enumerate(out.values(), start=1):
        b = benign.get(str(k), set())
        info["benign_flows"] = len(b)
        info["_ref_b"] = b & info.pop("_refused")
        info["benign_refused_at_least_once_pct"] = round(100 * len(info["_ref_b"]) / max(len(b), 1), 2)
        never = b - info.pop("_installed")
        info["benign_never_installed_pct"] = round(100 * len(never) / max(len(b), 1), 2)
        # Never installed because a drop rule for the flow's source address or host was in
        # force when it started (the defense's refusal), or lost on the way to the controller.
        drops, t0 = info.pop("_drops"), info.pop("_t0")
        by_rule = set()
        if drops and t0 is not None:
            win = {}
            for tr, v in drops:
                win.setdefault(v, []).append(tr)
            for kk in never:
                if kk in first:
                    tf, mac = first[kk]
                    tf -= t0
                    if any(tr <= tf < tr + 2.05 for v in (kk[0], mac) for tr in win.get(v, ())):
                        by_rule.add(kk)
        # Baselines' source blocks and FEVER's ingress blocks are permanent: every later benign
        # flow from that address or host.
        src_drops, ingress = info.pop("_src_drops"), info.pop("_ingress")
        if (src_drops or ingress) and t0 is not None:
            for kk in never:
                if kk not in first:
                    continue
                tf, mac = first[kk][0] - t0, first[kk][1]
                if (kk[0] in src_drops and tf >= src_drops[kk[0]]) or (mac in ingress and tf >= ingress[mac]):
                    by_rule.add(kk)
        if src_drops:
            ben_src = {kk[0] for kk in b}
            info["sources_blocked_benign"] = sum(a in ben_src for a in src_drops)
            info["sources_blocked_attack"] = sum(a not in ben_src for a in src_drops)
            t_att = [tr for a, tr in src_drops.items() if a not in ben_src]
            info["first_source_block_s"] = round(min(t_att) - attack_start, 1) if t_att else "none"
        # The simulator's harm: refused an entry (TABLE_FULL, the defense, or its drop rule),
        # or evicted while still active.
        harmed = (b & (info.pop("_blocked") | info.pop("_back"))) | by_rule | info["_ref_b"]
        info["benign_dropped_by_rule_pct"] = round(100 * len(by_rule) / max(len(b), 1), 2)
        info["benign_packet_in_lost_pct"] = round(100 * len(never - by_rule) / max(len(b), 1), 2)
        info.pop("_ref_b")
        # Benign entries deleted by the defense: entries (a flow on two switches counts twice),
        # per minute of the run, and the share of benign flows that lost an entry this way.
        # Deletes of a blocked host's entries are included (benign hosts blocked are reported).
        dl = [(kk, t) for kk, t in info.pop("_deleted") if kk in b]
        mins = max(info["seconds"], 1) / 60.0
        info["benign_deleted_entries"] = len(dl)
        info["benign_deleted_per_min"] = round(len(dl) / mins, 2)
        info["benign_deleted_flows_pct"] = round(100 * len({kk for kk, _ in dl}) / max(len(b), 1), 2)
        info["benign_harmed_pct"] = round(100 * len(harmed) / max(len(b), 1), 2)
        info["benign_impact_pct"] = round(100 * len(harmed | never) / max(len(b), 1), 2)
    return out, hosts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--attack-start", type=float, default=50.0)
    ap.add_argument("--capacity", type=int, default=3500)
    a = ap.parse_args()
    out, hosts = summarize(os.path.expanduser(a.run_dir), a.attack_start, a.capacity)
    for dom, info in out.items():
        print(f"== {dom}")
        for k, v in info.items():
            print(f"  {k:26s} {v}")
    print("== flows sent per host (total, attack)")
    for h, (n, na) in hosts.items():
        print(f"  {h:8s} {n:6d} {na:6d}")


if __name__ == "__main__":
    main()
