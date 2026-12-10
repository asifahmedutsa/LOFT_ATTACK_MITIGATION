# Hardened secure aggregation

fl/fever_secagg.py with FSA_HARDEN=1: signed keys, no mask material ever revealed (a dropout discards the message and the phase is repeated), and every reply checked by signatures of all live controllers. Runs by fl/run_fevsa_hard.sh, 8-bit gradients as fever-sa8, 3 controllers unless noted. Not preregistered: an implementation check.

## Attacks by the aggregator (3 trees, attack at the first tree level)

| Attack | Protocol | C1's data obtained | Noticed |
|---|---|---|---|
| Aggregator tells controller C1 that all others dropped out | default | yes: C1's vector is its real data | not noticed |
| Aggregator tells controller C1 that all others dropped out | hardened | no (nothing received) | 3 of 3 controllers stopped: C1: reply 3: 1 live controllers, a sum would reveal too much; C2: reply 3: controllers [0] did not sign the same replies; C3: reply 3: controllers [0] did not sign the same replies |
| Aggregator sends C2 and C3 a split that leaves C1 alone in one child (Pasquini et al.) | default | yes: the summed block equals C1's own histogram (largest difference 0) | training finished, not noticed |
| Aggregator sends C2 and C3 a split that leaves C1 alone in one child (Pasquini et al.) | hardened | no (nothing received) | 3 of 3 controllers stopped: C1: reply 3: controllers [1, 2] did not sign the same replies; C2: reply 3: controllers [0] did not sign the same replies; C3: reply 3: controllers [0] did not sign the same replies |
| Aggregator swaps C1's public keys for its own (man in the middle) | default | yes: C1's vector is its real data | not noticed |
| Aggregator swaps C1's public keys for its own (man in the middle) | hardened | no (nothing received) | 3 of 3 controllers stopped: C1: public key of controller 1 not signed by it; C2: public key of controller 0 not signed by it; C3: public key of controller 0 not signed by it |

## Full trainings (300 trees)

| Run | Protocol | Controllers | Trees | Model SHA-256 (first 12) | Time (s) | Rounds (aggregator) | Controller sent (MB) | Controller received (MB) | Masking (s) | Dropouts |
|---|---|---|---|---|---|---|---|---|---|---|
| n3_q8 (results/fevsa) | default | 3 | 300 | 4527bf841d42 | 412 | 1804 | 138.7 | 0.34 | 1.37 | - |
| h_n3 | hardened | 3 | 300 | 4527bf841d42 | 439 | 3606 | 138.9 | 0.79 | 1.46 | - |
| h_n12_drop | hardened | 12 | 300 | 7b2ce55ebd31 | 422 | 3616 | 139.4 | 1.89 | 14.84 | [{'controllers': [4], 'message': 900}] |
| h_n24 | hardened | 24 | 300 | 7062c7a9e99c | 531 | 3606 | 138.9 | 3.48 | 33.29 | - |
| d_n24 | default | 24 | 300 | 7062c7a9e99c | 431 | 1804 | 138.8 | 0.34 | 34.00 | - |

## Checks

- Hardened, 3 controllers: trees identical to fever-sa8 (results/fevsa/n3_q8), so its testbed results apply unchanged.
- 24 controllers: hardened and default trees identical; time 531 s against 431 s; aggregator rounds 3606 against 1804.
- Dropout, 12 controllers: [{'controllers': [4], 'message': 900}]; trees finished 300; no key was rebuilt and no earlier message of the dropped controller can be unmasked.

Limits: the aggregator still sees the summed histograms of all live controllers and the final model goes to every controller (no differential privacy); controllers that collude with the aggregator learn the sum of the others (with 3 controllers, two colluders expose the third); long-term signing keys must be installed out of band; a controller that sends false histograms is not detected (poisoning).
