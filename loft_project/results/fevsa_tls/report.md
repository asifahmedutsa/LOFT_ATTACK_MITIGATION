# Secure trainer over TLS

fl/fever_secagg.py after the transport change: TLS 1.3 with certificates on both sides from one authority per training, the receiver checks that the certificate names the claimed sender, messages in a fixed format (JSON header and raw byte blocks) instead of pickle, key shares encrypted with the sender's rank as nonce, TCP_NODELAY. Runs by fl/run_fevsa_tls.sh. Not preregistered: an implementation check.

## Attacks by the aggregator (3 trees, attack at the first tree level)

| Attack | Protocol | C1's data obtained | Noticed |
|---|---|---|---|
| Aggregator tells controller C1 that all others dropped out | default | yes: C1's vector is its real data | not noticed |
| Aggregator tells controller C1 that all others dropped out | hardened | no (nothing received) | 3 of 3 controllers stopped: C1: reply 3: 1 live controllers, a sum would reveal too much; C2: reply 3: controllers [0] did not sign the same replies; C3: reply 3: controllers [0] did not sign the same replies |
| Aggregator sends C2 and C3 a split that leaves C1 alone in one child (Pasquini et al.) | default | yes: the summed block equals C1's own histogram (largest difference 0) | training finished, not noticed |
| Aggregator sends C2 and C3 a split that leaves C1 alone in one child (Pasquini et al.) | hardened | no (nothing received) | 3 of 3 controllers stopped: C1: reply 3: controllers [1, 2] did not sign the same replies; C2: reply 3: controllers [0] did not sign the same replies; C3: reply 3: controllers [0] did not sign the same replies |
| Aggregator swaps C1's public keys for its own (man in the middle) | default | yes: C1's vector is its real data | not noticed |
| Aggregator swaps C1's public keys for its own (man in the middle) | hardened | no (nothing received) | 3 of 3 controllers stopped: C1: public key of controller 1 not signed by it; C2: public key of controller 0 not signed by it; C3: public key of controller 0 not signed by it |

## Full trainings (300 trees) against the same setting before the change

| Run | Setting | Same trees | Time (s), before | Time (s), TLS | Controller sent (MB), before | TLS | Controller received (MB), before | TLS |
|---|---|---|---|---|---|---|---|---|
| h_n3 | hardened, 3 controllers, 8-bit | yes | 439 | 384 | 138.86 | 138.92 | 0.79 | 1.28 |
| h_n12_drop | hardened, 12, dropout at message 900 | yes | 422 | 590 | 139.38 | 139.45 | 1.89 | 2.56 |
| h_n24 | hardened, 24 | yes | 531 | 481 | 138.94 | 139.00 | 3.48 | 4.46 |
| d_n24 | default, 24 | yes | 431 | 448 | 138.78 | 138.80 | 0.34 | 0.76 |
| n12_drop | default, 12, dropout (key shares used), steps (i)-(iii) | yes | 404 | 425 | 279.31 | 279.33 | 0.34 | 0.77 |
| n24_reg4 | default, 24, 4 regional aggregators, steps (i)-(iii) | yes | 469 | 519 | 277.65 | 277.68 | 0.34 | 0.77 |

h_n3 and h_n24 were run again after TCP_NODELAY was set; the first runs (before_nodelay/) took 597 s and 682 s with the same trees. The other four runs were made before that setting. Received data grew because the small replies are JSON text instead of pickle; byte counts are message payloads, without TLS framing.

Certificate checks (one-off test, not a run): a party with a certificate from another authority is refused by both sides; a server holding a controller's certificate is refused by the controller; a valid controller certificate that claims another rank in its HELLO is rejected by the aggregator.
