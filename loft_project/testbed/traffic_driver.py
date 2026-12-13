"""Send real packets for a simulator schedule from inside a Mininet host.

The host builds the simulator's whole episode (loftbench.traffic.build_traffic, the same
random streams, packets after --duration dropped) and the simulator's dedicated-port
assignment (loftbench.ports), then sends the flows of its own access port: benign host i
sends port i (benign flows hashed by client address, or by the trace anchor for replayed
traces T1-T3), attacker j sends port 4 + j. Both modes write the 5-tuples they emit
(ground truth) to --truth. Run as root inside the host namespace:

  python3 traffic_driver.py --mode benign --domain D1 --seed 4000 --share 0/4 \
      --iface h1-eth0 --dst 10.1.0.100 --duration 300 --truth h1_truth.csv
  python3 traffic_driver.py --mode attack --domain D1 --variant A2 --seed 4000 \
      --attacker 0 --iface h5-eth0 --dst 10.1.0.100 --start 50 --duration 300 --truth h5_truth.csv
Lab use only, inside an isolated emulated network.
"""
import argparse
import csv
import dataclasses
import os
import socket
import struct
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from loftbench.config import attack_variant  # noqa: E402
from loftbench.data import profile_of  # noqa: E402
from loftbench.ports import assign_ports  # noqa: E402
from loftbench.traffic import KIND_CODE, build_traffic, replay_crowd  # noqa: E402

CROWD_HOST = 2   # F<k>H: benign host 2 (d1h3, on s13) sends every crowd flow


def int2ip(x):
    return socket.inet_ntoa(struct.pack("!I", int(x) & 0xFFFFFFFF))


def checksum(b):
    if len(b) % 2:
        b += b"\0"
    s = sum(struct.unpack("!%dH" % (len(b) // 2), b))
    s = (s >> 16) + (s & 0xFFFF)
    s += s >> 16
    return (~s) & 0xFFFF


def frame(src_mac, dst_mac, src, dst, sport, dport, size):
    payload = b"\0" * max(0, size - 42)
    udp = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0) + payload
    iph = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(udp), 0, 0, 64, 17, 0,
                      socket.inet_aton(src), socket.inet_aton(dst))
    iph = iph[:10] + struct.pack("!H", checksum(iph)) + iph[12:]
    return dst_mac + src_mac + b"\x08\x00" + iph + udp


def mac_bytes(m):
    return bytes(int(x, 16) for x in m.split(":"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["benign", "attack"], required=True)
    ap.add_argument("--domain", default="D1")
    ap.add_argument("--variant", default="A2")
    ap.add_argument("--seed", type=int, default=4000)
    ap.add_argument("--share", default="0/4", help="i/4: benign host i sends access port i's flows")
    ap.add_argument("--attacker", type=int, default=0)
    ap.add_argument("--n-attackers", type=int, default=2, help="attackers in the run (each sends its own share)")
    ap.add_argument("--iface", required=True)
    ap.add_argument("--dst", required=True)
    ap.add_argument("--dst-mac", default="00:00:00:00:00:64")
    ap.add_argument("--start", type=float, default=50.0)
    ap.add_argument("--duration", type=float, default=300.0)
    ap.add_argument("--truth", required=True)
    ap.add_argument("--benign-scale", type=float, default=1.0,
                    help="multiplies the domain's benign new-flow rate (testbed load calibration)")
    a = ap.parse_args()

    prof, didx = profile_of(a.domain)
    if hasattr(prof, "loop"):
        # Trace domains loop the capture past one replay pass (the 600 s runs); up to one pass
        # the schedule is unchanged.
        prof = dataclasses.replace(prof, loop=True)
    if a.benign_scale != 1.0:
        # Synthetic domains scale their new-flow rate; trace domains (T1-T3) their replay rate,
        # which scales the trace's packets and new flows per second alike.
        f = "new_flow_rate" if hasattr(prof, "new_flow_rate") else "rate_pps"
        prof = dataclasses.replace(prof, **{f: a.benign_scale * getattr(prof, f)})
    one_host = a.variant.startswith("F") and a.variant.endswith(("H", "R"))
    if a.variant.startswith("F"):
        # F<k>: benign flash crowds without attack, as in loftbench.sweeps (E8): three 12 s
        # crowds per 300 s at k times the domain's new-flow rate, from many external sources.
        # Trace domains take k times the replay's own new-flow rate (loftbench.trace.flash_crowds).
        # F<k>H (docs/flash2_prereg.md): the same crowds, all sent by benign host 2.
        # F<k>R (crowd RH, docs/keepalive_prereg.md): as F<k>H, but each crowd flow replays the
        # packet times and sizes of a benign replayed flow drawn at random.
        k = a.variant[1:].rstrip("HR")
        if hasattr(prof, "new_flow_rate"):
            prof = dataclasses.replace(prof, flash_events=3, flash_rate=int(k) * prof.new_flow_rate,
                                       flash_len=12.0)
        else:
            prof = dataclasses.replace(prof, flash_mult=float(k))
    if a.mode == "benign":
        # Benign flows do not depend on the attack, so any variant gives the same schedule.
        tr = build_traffic(prof, didx, None, a.seed, a.duration, a.start)
        if a.variant.startswith("F") and a.variant.endswith("R"):
            tr = replay_crowd(tr, a.seed, a.duration)
        port = int(a.share.split("/")[0])
    else:
        # A trailing "M" (for example A2M): the same attack from a fresh source MAC per flow,
        # against per-host quotas keyed on MAC (T4, reviewer item R7).
        base = a.variant[:-1] if a.variant.endswith("M") else a.variant
        v = attack_variant(base)
        if a.n_attackers != v.n_attackers:
            v = dataclasses.replace(v, n_attackers=a.n_attackers)
        tr = build_traffic(prof, didx, v, a.seed, a.duration, a.start)
        port = 4 + a.attacker
    tr = assign_ports(tr, "dedicated")
    if one_host:
        tr.flow_port[tr.flow_kind == KIND_CODE["flash"]] = CROWD_HOST
    keep = tr.flow_port[tr.pkt_fid] == port
    t, fid, size, src = tr.pkt_t[keep], tr.pkt_fid[keep].astype(np.int64), tr.pkt_size[keep], tr.flow_src
    order = np.argsort(t, kind="stable")
    t, fid, size = t[order], fid[order], np.clip(size[order], 60, 1500)

    s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW)
    s.bind((a.iface, 0))
    src_mac = s.getsockname()[4]
    dst_mac = mac_bytes(a.dst_mac)
    rotate = a.mode == "attack" and a.variant.endswith("M")
    sport = lambda f: 1024 + (f * 7919) % 60000  # noqa: E731
    dport = lambda f: 1 + (f * 104729) % 1023    # noqa: E731
    seen = set()
    with open(a.truth, "w", newline="") as fh:
        w = csv.writer(fh)
        # t_first: wall-clock time of the flow's first packet (aligns with controller_*_t0.txt).
        w.writerow(["src", "dst", "proto", "sport", "dport", "label", "t_first"])
        t0 = time.time()
        sent = 0
        for tt, f, sz in zip(t, fid, size):
            delay = t0 + tt - time.time()
            if delay > 0:
                time.sleep(delay)
            sip = int2ip(src[f])
            smac = src_mac
            if rotate:
                smac = b"\x02" + int(f).to_bytes(5, "big")      # locally administered, one per flow
            s.send(frame(smac, dst_mac, sip, a.dst, sport(int(f)), dport(int(f)), int(sz)))
            sent += 1
            if f not in seen:
                seen.add(f)
                w.writerow([sip, a.dst, 17, sport(int(f)), dport(int(f)), int(a.mode == "attack"),
                            f"{t0 + tt:.3f}"])
    lag = time.time() - t0 - a.duration
    print(f"{a.mode}: sent {sent} packets on {len(seen)} flows; lag {lag:.1f}s")
    if a.mode == "attack":
        # Packets per second actually sent while attacking (docs/alfo_plan.md reports it).
        span = float(t[-1] - t[0]) if len(t) > 1 else 0.0
        with open(a.truth.replace(".csv", "_sent.txt"), "w") as fh:
            fh.write(f"packets {sent} flows {len(seen)} schedule_span_s {span:.1f} lag_s {lag:.1f}\n")


if __name__ == "__main__":
    main()
