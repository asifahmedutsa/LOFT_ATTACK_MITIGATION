# Proof of the simple secure protocol: pass criteria

Fixed before any run of fl/run_secproof.sh; evaluated by loftbench/secproof_eval.py. A 1-tree smoke test (scratch
directory, not counted) checked that the evaluator recomputes every controller's true vectors exactly; it
showed that a fixed limit of 0.02 on |r| would fail by chance on the 4,492-entry root message (one standard
deviation is about 0.015), so correlation is tested with its p-value instead.

Protocol under test: fl/fever_secagg.py with FSA_SIMPLE=1 and FSA_GRAPH=ring, 8-bit gradients (FSA_QBITS=8),
split-only replies, TLS 1.3 with certificates on both sides. Threat model: controllers are trusted; the
aggregator follows the protocol but may look at everything it receives; outsiders can capture traffic.

| Claim | Test | Pass if |
|---|---|---|
| P1 Sums are correct | For each saved message, compare the aggregator's total with the sum of what it received and with the sum of the controllers' true vectors, recomputed from their data files | Equal, bit for bit (when no controller is missing) |
| P2 Each controller's data is hidden from the aggregator | For every single controller and every proper subset (all 6 for 3 controllers; all 552 arcs of the ring for 24; the 12-controller dropout run before and after the resend), compare the sum the aggregator can form with the true sum, on the bin counts (message 0) and the first tree's root histograms | At most 0.1 % of entries equal, and neither the test of zero Pearson correlation nor the chi-square test of the top 8 bits against uniform rejected at 0.001 divided by the number of tests (Bonferroni) |
| P3 The tests can detect a leak | The same tests with masks off (FSA_NOMASK=1, control) | Every test fails, and each controller's vector equals its true vector |
| P4 Security does not change the model | Model hashes | a3 = a3_nomask; w3 (64-bit sums) = a3; f3 = fever-sa8 (results/fevsa/n3_q8); f24 = results/fevsa_hard/d_n24; f12_drop has 300 trees |
| P5 Controllers learn only decisions | Fields of every reply a controller received; bytes received | Only bounds, base score, 64-bit flag, drops, split decisions, restarts and the end; at most 2 MB per training |
| P6 Outsiders read nothing | tcpdump on the loopback interface during a 3-tree training; count protocol words (HELLO, bounds, base_margin, level, restart) | None in the new trainer's traffic; at least one in the trainer before TLS (commit 53bc7c7, control) |
| P7 Only certified parties take part | fl/test_secagg_certs.py | A certificate from another authority, a server posing as the aggregator, and a controller claiming another's rank are all refused |

Not tested here: an aggregator that cheats, a controller that is slow rather than gone, and the sums of one
that the aggregator may see by design (4.6 % of tree nodes, measured earlier).
