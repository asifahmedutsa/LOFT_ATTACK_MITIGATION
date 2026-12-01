# Gate G0a of the new-flow attacker study, one attacker (offline)

docs/adaptive1_prereg.md, section 3. Schedules as sent on the testbed (T1B, benign scale 0.5), seeds 4409 (G0b's run) and 4410-4412, one attacker. K_h as in docs/keepalive_prereg.md. Flows held: flows with a packet in the last 10 s, about the entries held without a defense (not tested).

| Attack | Seed | Attacker port | K_h largest | Flows held, mean 70-300 s | Flows held, largest | Packets per second | Result |
|---|---|---|---|---|---|---|---|
| NF | 4409 | 4 | 0 | 1000 | 1000 | 99.7 | pass |
| NFX | 4409 | 4 | 0 | 630 | 630 | 63.0 | pass |
| NF | 4410 | 4 | 0 | 1000 | 1000 | 99.7 | pass |
| NFX | 4410 | 4 | 0 | 630 | 630 | 62.8 | pass |
| NF | 4411 | 4 | 0 | 1000 | 1000 | 100.0 | pass |
| NFX | 4411 | 4 | 0 | 630 | 630 | 63.0 | pass |
| NF | 4412 | 4 | 0 | 1000 | 1000 | 99.7 | pass |
| NFX | 4412 | 4 | 0 | 630 | 630 | 62.9 | pass |

G0a: pass
