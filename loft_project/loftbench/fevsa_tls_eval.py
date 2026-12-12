"""Secure trainer after the transport change (fl/run_fevsa_tls.sh): the attack tests of
loftbench/fevsa_hard_eval.py again, and each full training against the same setting before the change.
Writes results/fevsa_tls/report.md.

    PYTHONPATH=. ~/.venvs/loft/bin/python -m loftbench.fevsa_tls_eval
"""
import json
import os

from loftbench import fevsa_hard_eval as H

OUT = "results/fevsa_tls"
PAIRS = [("h_n3", "fevsa_hard/h_n3", "hardened, 3 controllers, 8-bit"),
         ("h_n12_drop", "fevsa_hard/h_n12_drop", "hardened, 12, dropout at message 900"),
         ("h_n24", "fevsa_hard/h_n24", "hardened, 24"),
         ("d_n24", "fevsa_hard/d_n24", "default, 24"),
         ("n12_drop", "fevsa/n12_drop", "default, 12, dropout (key shares used), steps (i)-(iii)"),
         ("n24_reg4", "fevsa/n24_reg4", "default, 24, 4 regional aggregators, steps (i)-(iii)")]


def main():
    H.OUT = OUT
    L = ["# Secure trainer over TLS", "",
         "fl/fever_secagg.py after the transport change: TLS 1.3 with certificates on both sides from one "
         "authority per training, the receiver checks that the certificate names the claimed sender, messages "
         "in a fixed format (JSON header and raw byte blocks) instead of pickle, key shares encrypted with the "
         "sender's rank as nonce, TCP_NODELAY. Runs by fl/run_fevsa_tls.sh. Not preregistered: an "
         "implementation check.", "",
         "## Attacks by the aggregator (3 trees, attack at the first tree level)", "",
         "| Attack | Protocol | C1's data obtained | Noticed |", "|---|---|---|---|"]
    for kind, what in H.ATTACKS:
        for h, proto in (("0", "default"), ("1", "hardened")):
            lg = H.log(f"att_{kind}_h{h}")
            leak, stop = H.outcome(lg, kind) if lg else ("run missing", "")
            L.append(f"| {what} | {proto} | {leak} | {stop} |")
    L += ["", "## Full trainings (300 trees) against the same setting before the change", "",
          "| Run | Setting | Same trees | Time (s), before | Time (s), TLS | Controller sent (MB), before | TLS | "
          "Controller received (MB), before | TLS |", "|---|---|---|---|---|---|---|---|---|"]
    for a, b, what in PAIRS:
        n = json.load(open(f"{OUT}/{a}_log.json"))
        o = json.load(open(f"results/{b}_log.json"))
        L.append(f"| {a} | {what} | {'yes' if n['model_sha256'] == o['model_sha256'] else 'NO'} | {o['seconds']:.0f} | "
                 f"{n['seconds']:.0f} | {o['max_controller_sent'] / 1e6:.2f} | {n['max_controller_sent'] / 1e6:.2f} | "
                 f"{o['max_controller_received'] / 1e6:.2f} | {n['max_controller_received'] / 1e6:.2f} |")
    L += ["", "h_n3 and h_n24 were run again after TCP_NODELAY was set; the first runs (before_nodelay/) took "
          f"{json.load(open(f'{OUT}/before_nodelay/h_n3_log.json'))['seconds']:.0f} s and "
          f"{json.load(open(f'{OUT}/before_nodelay/h_n24_log.json'))['seconds']:.0f} s with the same trees. The "
          "other four runs were made before that setting. Received data grew because the small replies are JSON "
          "text instead of pickle; byte counts are message payloads, without TLS framing.", "",
          "Certificate checks (one-off test, not a run): a party with a certificate from another authority is "
          "refused by both sides; a server holding a controller's certificate is refused by the controller; a "
          "valid controller certificate that claims another rank in its HELLO is rejected by the aggregator."]
    open(f"{OUT}/report.md", "w").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
