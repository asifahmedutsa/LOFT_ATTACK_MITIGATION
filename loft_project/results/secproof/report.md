# Proof of the simple secure protocol

fl/fever_secagg.py with FSA_SIMPLE=1 (no key shares, no signatures; a dropout means the current message is sent again without that controller), FSA_GRAPH=ring (two masking partners per controller), exact 64-bit fixed-point sums (no 8-bit gradients), histogram subtraction and used bins only, split-only replies, TLS 1.3 with certificates on both sides. Runs by fl/run_secproof.sh; criteria P1-P7 fixed before the runs (results/secproof/criteria.md). Each controller's true vectors are recomputed here from its own data file, independently of the trainer.

## P1-P3: what the aggregator holds

Messages saved: 0 = bin counts of every feature (17 x 4,096 cells, 64-bit), 1 = row and attack-row counts, 2 on = histograms of the first tree's root (64-bit fixed point). For each controller and each proper subset, the sum the aggregator can form is compared with the true sum.

| Run | Controllers | Tests | Sums correct (P1) | Largest share of equal entries | Largest abs(r) | Smallest p (correlation) | Smallest p (uniform) | Bonferroni level | Failed tests | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| a3 | 3 | 12 | yes | 0.00000 | 0.0334 | 2.53e-02 | 5.10e-02 | 6.8e-07 | 0 | hidden |
| a3_nomask | 3 | 12 | yes | 1.00000 | 1.0000 | 0.00e+00 | 0.00e+00 | 6.8e-07 | 12 | control: every test fails, each vector is the true one |
| a24 | 24 | 1104 | yes | 0.00000 | 0.0457 | 2.18e-03 | 9.29e-04 | 6.8e-07 | 0 | hidden |
| a12_drop | 12 | 353 | yes | 0.00000 | 0.0576 | 1.12e-04 | 3.67e-04 | 6.8e-07 | 0 | hidden |

Dropout (a12_drop): controller [4] left before message 2; the sum of the 11 vectors received for that message, and every arc of them, hides the survivors' data (included above), and the resend's total equals the survivors' true sum.

## P4: same models

- masks do not change the trees: a3 = a3_nomask: yes
- 3 controllers, 300 trees: f3 = fever-sa (results/fevsa/n3_all, tested on the testbed): yes
- 24 controllers, ring: f24 = results/fevsa/n24_all (10 neighbours): yes
- 12 controllers with a dropout: f12_drop finishes 300 trees: yes

| Run | Controllers | Trees | Model SHA-256 (first 12) | Time (s) | Sent per controller (MB) | Received per controller (MB) | Masking (s) | Aggregator in (MB) |
|---|---|---|---|---|---|---|---|---|
| a3 | 3 | 3 | 3d5097f106e7 | 6 | 3.15 | 0.02 | 0.03 | 9 |
| a3_nomask | 3 | 3 | 3d5097f106e7 | 6 | 3.15 | 0.02 | 0.00 | 9 |
| f3 | 3 | 300 | de83f7f2e1b3 | 371 | 277.68 | 0.77 | 1.94 | 833 |
| f24 | 24 | 300 | 1a4f30d3fcfb | 400 | 277.68 | 0.77 | 15.73 | 6664 |
| f12_drop | 12 | 300 | 65e8cb8c20f7 | 381 | 279.33 | 0.77 | 6.89 | 3217 |

## P5: split-only replies

Every field any controller was sent in f3, f24 and f12_drop: base_margin, bounds, drop, level, restart, wide. Largest data received by a controller in a training: 0.77 MB. Verdict: only decisions, never a histogram.

## P6: what an eavesdropper on the network sees

Loopback traffic captured with tcpdump during a 3-tree training; count of each protocol word in the raw capture.

| Trainer | Captured bytes | HELLO | bounds | base_margin | level | restart |
|---|---|---|---|---|---|---|
| new (TLS 1.3) | 9,666,038 | 0 | 0 | 0 | 0 | 0 |
| before TLS, commit 53bc7c7 (control) | 9,514,291 | 3 | 3 | 3 | 54 | 0 |

Verdict: nothing readable with TLS; the control shows the words, so the scan would find them.

## P7: certificates

```
certificate from another authority: refused by the controller's side too (SSLCertVerificationError)
server posing as the aggregator: refused by the controller (SSLCertVerificationError)
accepted controller-0 claiming rank 0: identity matches
accepted controller-1 claiming rank 0: identity does not match, rejected
refused by the aggregator: SSLError
```

Verdict: all refused.

## Summary

- P1: met
- P2: met
- P3: met
- P4: met
- P5: met
- P6: met
- P7: met

Not covered: a controller that is slow rather than gone (dropouts are detected only when a connection closes, so a late message cannot arrive; a deployment with timeouts must keep that rule), an aggregator that cheats, and the sums of one (4.6 % of nodes) that the aggregator may see by design.
