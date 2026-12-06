# Controller memory fix: testbed check

Two changes, neither of which changes a decision (checked offline: identical scores on 52 model files;
identical evictions and blocks over 242 polls of real A4 rows):

- loftbench/treejson.py: rows are scored in chunks of at most 150,000 (row, tree) pairs. Scoring 3,500
  rows with 300 trees at once took 67 MB; in chunks it takes 9-10 MB.
- loftbench/defenses.py: EvictBlock and KeepAliveBlock no longer allocate per-flow arrays for all 2^20
  flow ids at reset; the arrays grow as flow ids appear (_grow).

Testbed: fever-fl-ll, T1B, tree3, benign scale 0.5, 300 s, seeds 4160-4162 (the final campaign's
settings and seeds), runs mem_T1B_*. One run (A4, seed 4161) was invalid (Chrome opened during it;
554 s wall) and was rerun once. Peak controller RSS and occupancy as in testbed/analyze_final.py.

| Run | Seed | RSS before (MB, campaign) | RSS after (MB) | Occupancy before (%) | Occupancy after (%) | Harm after (%) |
|---|---|---|---|---|---|---|
| A4 (Mimic) | 4160 | 244.3 | 172.9 | 4.95 | 5.76 | 0.00 |
| A4 (Mimic) | 4161 | 281.7 | 168.6 | 5.45 | 4.95 | 0.00 |
| A4 (Mimic) | 4162 | 242.4 | 168.6 | 4.28 | 6.39 | 0.00 |
| benign | 4160 | 236.7 | 165.2 | 0 | 0 | 0.00 |
| benign | 4161 | 236.1 | 162.1 | 0 | 0 | 0.00 |
| benign | 4162 | 234.3 | 164.0 | 0 | 0 | 0.00 |

No defense used about 159 MB (benign) and 220 MB (A4) in the campaign. Every A4 run blocked both
attackers and no benign host. Mean A4 occupancy 5.70 % against 4.89 % in the campaign; the decisions
are the same code path, so this is read as run-to-run variation (not tested).
