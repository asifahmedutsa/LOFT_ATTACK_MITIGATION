# Gate G0a of the new-flow attacker study (offline)

docs/adaptive_prereg.md, section 3. Schedules as sent on the testbed (T1B, benign scale 0.5), seeds 4399 (G0b's run) and 4400-4402. K_h as in docs/keepalive_prereg.md. Flows held: flows with a packet in the last 10 s, about the entries held without a defense (not tested).

| Attack | Seed | Attacker port | K_h largest | Flows held, mean 70-300 s | Flows held, largest | Packets per second | Result |
|---|---|---|---|---|---|---|---|
| NF | 4399 | 4 | 0 | 1000 | 1000 | 99.6 | pass |
| NF | 4399 | 5 | 0 | 1000 | 1000 | 99.8 | pass |
| NFX | 4399 | 4 | 0 | 630 | 630 | 62.8 | pass |
| NFX | 4399 | 5 | 0 | 630 | 630 | 63.0 | pass |
| NF | 4400 | 4 | 0 | 1000 | 1000 | 99.7 | pass |
| NF | 4400 | 5 | 0 | 1000 | 1000 | 99.7 | pass |
| NFX | 4400 | 4 | 0 | 630 | 630 | 62.8 | pass |
| NFX | 4400 | 5 | 0 | 630 | 630 | 62.9 | pass |
| NF | 4401 | 4 | 0 | 1000 | 1000 | 99.8 | pass |
| NF | 4401 | 5 | 0 | 1000 | 1000 | 99.7 | pass |
| NFX | 4401 | 4 | 0 | 630 | 630 | 62.9 | pass |
| NFX | 4401 | 5 | 0 | 630 | 630 | 62.9 | pass |
| NF | 4402 | 4 | 0 | 1000 | 1000 | 99.9 | pass |
| NF | 4402 | 5 | 0 | 1000 | 1000 | 99.7 | pass |
| NFX | 4402 | 4 | 0 | 630 | 630 | 62.8 | pass |
| NFX | 4402 | 5 | 0 | 630 | 630 | 62.9 | pass |

G0a: pass
