"""Hardened secure aggregation (fl/fever_secagg.py, FSA_HARDEN=1; runs by fl/run_fevsa_hard.sh): attack tests
against the default and the hardened protocol, and the cost and trees of full trainings with 8-bit
gradients. Writes results/fevsa_hard/report.md.

    PYTHONPATH=. ~/.venvs/loft/bin/python -m loftbench.fevsa_hard_eval
"""
import json
import os

OUT = "results/fevsa_hard"
ATTACKS = [("isolate", "Aggregator tells controller C1 that all others dropped out"),
           ("inconsistent", "Aggregator sends C2 and C3 a split that leaves C1 alone in one child (Pasquini et al.)"),
           ("keyswap", "Aggregator swaps C1's public keys for its own (man in the middle)")]


def log(name):
    p = f"{OUT}/{name}_log.json"
    return json.load(open(p)) if os.path.exists(p) else None


def agg(lg):
    return next(p for p in lg["parties"] if p["client"] == "aggregator")


def outcome(lg, kind):
    a = agg(lg).get("attack", {})
    det = lg["detections"]
    if kind == "inconsistent":
        leak = (f"yes: the summed block equals C1's own histogram (largest difference {a['max_difference']:.0f})"
                if a.get("recovered") else "no" if a.get("sum_received") else "no (nothing received)")
    else:
        leak = ("yes: C1's vector is its real data" if a.get("recovered") else
                "no (nothing received)" if a.get("controller0_vector") == "not received" else "no")
    stop = (f"{len(det)} of {lg['controllers']} controllers stopped: " +
            "; ".join(f"{d['client']}: {d['detected']}" for d in det)) if det else \
        ("training finished, not noticed" if lg["trees"] else "not noticed")
    return leak, stop


def main():
    L = ["# Hardened secure aggregation", "",
         "fl/fever_secagg.py with FSA_HARDEN=1: signed keys, no mask material ever revealed (a dropout discards "
         "the message and the phase is repeated), and every reply checked by signatures of all live controllers. "
         "Runs by fl/run_fevsa_hard.sh, 8-bit gradients as fever-sa8, 3 controllers unless noted. Not "
         "preregistered: an implementation check.", "",
         "## Attacks by the aggregator (3 trees, attack at the first tree level)", "",
         "| Attack | Protocol | C1's data obtained | Noticed |", "|---|---|---|---|"]
    for kind, what in ATTACKS:
        for h, proto in (("0", "default"), ("1", "hardened")):
            lg = log(f"att_{kind}_h{h}")
            if lg is None:
                L.append(f"| {what} | {proto} | run missing | |")
                continue
            leak, stop = outcome(lg, kind)
            L.append(f"| {what} | {proto} | {leak} | {stop} |")
    L += ["", "## Full trainings (300 trees)", "",
          "| Run | Protocol | Controllers | Trees | Model SHA-256 (first 12) | Time (s) | Rounds (aggregator) | "
          "Controller sent (MB) | Controller received (MB) | Masking (s) | Dropouts |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    ref = json.load(open("results/fevsa/n3_q8_log.json"))
    rows = [("n3_q8 (results/fevsa)", ref, "default")]
    for name, proto in (("h_n3", "hardened"), ("h_n12_drop", "hardened"), ("h_n24", "hardened"),
                        ("d_n24", "default")):
        lg = log(name)
        if lg:
            rows.append((name, lg, proto))
    for name, lg, proto in rows:
        a = agg(lg)
        L.append(f"| {name} | {proto} | {lg['controllers']} | {lg['trees']} | {(lg['model_sha256'] or '')[:12]} | "
                 f"{lg['seconds']:.0f} | {a.get('rounds')} | {lg['max_controller_sent'] / 1e6:.1f} | "
                 f"{lg['max_controller_received'] / 1e6:.2f} | {lg['max_mask_seconds']:.2f} | "
                 f"{a.get('drops') or '-'} |")
    L += ["", "## Checks", ""]
    h3 = log("h_n3")
    if h3:
        same = h3["model_sha256"] == ref["model_sha256"]
        L.append(f"- Hardened, 3 controllers: trees {'identical to' if same else 'DIFFERENT from'} fever-sa8 "
                 f"(results/fevsa/n3_q8), so its testbed results {'apply unchanged' if same else 'do not carry over'}.")
    h24, d24 = log("h_n24"), log("d_n24")
    if h24 and d24:
        L.append(f"- 24 controllers: hardened and default trees {'identical' if h24['model_sha256'] == d24['model_sha256'] else 'DIFFERENT'}; "
                 f"time {h24['seconds']:.0f} s against {d24['seconds']:.0f} s; aggregator rounds "
                 f"{agg(h24).get('rounds')} against {agg(d24).get('rounds')}.")
    dr = log("h_n12_drop")
    if dr:
        L.append(f"- Dropout, 12 controllers: {agg(dr).get('drops')}; trees finished {dr['trees']}; no key was "
                 f"rebuilt and no earlier message of the dropped controller can be unmasked.")
    L += ["", "Limits: the aggregator still sees the summed histograms of all live controllers and the final model "
          "goes to every controller (no differential privacy); controllers that collude with the aggregator learn "
          "the sum of the others (with 3 controllers, two colluders expose the third); long-term signing keys must be installed out of band; "
          "a controller that sends false histograms is not detected (poisoning)."]
    open(f"{OUT}/report.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
