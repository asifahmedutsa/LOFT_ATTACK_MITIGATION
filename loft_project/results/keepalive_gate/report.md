# Gate G0 of the keep-alive study (offline)

docs/keepalive_prereg.md, section 5. Schedules as sent on the testbed (T1B, benign scale 0.5), seeds 4300-4302. K_h(t): flows of host h refreshed (gap 2-10 s) at least twice in (t - 30 s, t], with at most 4 packets per refresh on average; counted at every 1 s poll.

| Check | Host | Seed | Seconds | K_h smallest | K_h largest | Reached 100 at (s) | Rule | Result |
|---|---|---|---|---|---|---|---|---|
| G0a | benign host 1 | 4300 | 301 | 0 | 36 | - | largest < 50 | pass |
| G0a | benign host 2 | 4300 | 301 | 0 | 38 | - | largest < 50 | pass |
| G0a | benign host 3 | 4300 | 301 | 0 | 15 | - | largest < 50 | pass |
| G0a | benign host 4 | 4300 | 301 | 0 | 35 | - | largest < 50 | pass |
| G0b | crowd host d1h3, F2H, crowds and 10 s after | 4300 | 71 | 4 | 11 | - | largest < 50 | pass |
| G0b | crowd host d1h3, RH, crowds and 10 s after | 4300 | 71 | 5 | 22 | - | largest < 50 | pass |
| G0c | G2 attacker port 4, from first reach to 300 s | 4300 | 228 | 100 | 1700 | 73 | by 110 s, then >= 100 | pass |
| G0c | G2 attacker port 5, from first reach to 300 s | 4300 | 234 | 100 | 1700 | 67 | by 110 s, then >= 100 | pass |
| G0c | Spoof attacker port 4, from first reach to 300 s | 4300 | 232 | 100 | 1700 | 69 | by 110 s, then >= 100 | pass |
| G0c | Spoof attacker port 5, from first reach to 300 s | 4300 | 227 | 100 | 1700 | 74 | by 110 s, then >= 100 | pass |
| G0c | Pulse attacker port 4, on period from 53 s | 4300 | 21 | 0 | 600 | 65 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 4, on period from 148 s | 4300 | 21 | 0 | 451 | 162 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 4, on period from 239 s | 4300 | 21 | 0 | 300 | 254 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 5, on period from 53 s | 4300 | 21 | 0 | 600 | 67 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 5, on period from 147 s | 4300 | 21 | 0 | 600 | 159 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 5, on period from 241 s | 4300 | 21 | 0 | 300 | 254 | reaches 100 within 20 s | pass |
| G0c | Mimic attacker port 4, from first reach to 300 s | 4300 | 227 | 194 | 1700 | 74 | by 110 s, then >= 100 | pass |
| G0c | Mimic attacker port 5, from first reach to 300 s | 4300 | 224 | 170 | 1700 | 77 | by 110 s, then >= 100 | pass |
| G0c | Aware attacker port 4, from first reach to 300 s | 4300 | 240 | 192 | 955 | 61 | by 110 s, then >= 100 | pass |
| G0c | Aware attacker port 5, from first reach to 300 s | 4300 | 242 | 186 | 912 | 59 | by 110 s, then >= 100 | pass |
| G0c | Slow attacker port 4, from first reach to 300 s | 4300 | 213 | 135 | 1165 | 88 | by 110 s, then >= 100 | pass |
| G0c | Slow attacker port 5, from first reach to 300 s | 4300 | 208 | 135 | 1169 | 93 | by 110 s, then >= 100 | pass |
| G0c | EVX attacker port 4, from first reach to 300 s | 4300 | 228 | 100 | 628 | 73 | by 110 s, then >= 100 | pass |
| G0c | EVX attacker port 5, from first reach to 300 s | 4300 | 235 | 100 | 628 | 66 | by 110 s, then >= 100 | pass |
| G0c | DIL attacker port 4, from first reach to 300 s | 4300 | 234 | 100 | 1700 | 67 | by 110 s, then >= 100 | pass |
| G0c | DIL attacker port 5, from first reach to 300 s | 4300 | 229 | 100 | 1700 | 72 | by 110 s, then >= 100 | pass |
| G0a | benign host 1 | 4301 | 301 | 0 | 36 | - | largest < 50 | pass |
| G0a | benign host 2 | 4301 | 301 | 0 | 36 | - | largest < 50 | pass |
| G0a | benign host 3 | 4301 | 301 | 0 | 19 | - | largest < 50 | pass |
| G0a | benign host 4 | 4301 | 301 | 0 | 35 | - | largest < 50 | pass |
| G0b | crowd host d1h3, F2H, crowds and 10 s after | 4301 | 71 | 2 | 15 | - | largest < 50 | pass |
| G0b | crowd host d1h3, RH, crowds and 10 s after | 4301 | 71 | 3 | 49 | - | largest < 50 | pass |
| G0c | G2 attacker port 4, from first reach to 300 s | 4301 | 230 | 100 | 1700 | 71 | by 110 s, then >= 100 | pass |
| G0c | G2 attacker port 5, from first reach to 300 s | 4301 | 228 | 100 | 1700 | 73 | by 110 s, then >= 100 | pass |
| G0c | Spoof attacker port 4, from first reach to 300 s | 4301 | 230 | 100 | 1700 | 71 | by 110 s, then >= 100 | pass |
| G0c | Spoof attacker port 5, from first reach to 300 s | 4301 | 238 | 100 | 1700 | 63 | by 110 s, then >= 100 | pass |
| G0c | Pulse attacker port 4, on period from 55 s | 4301 | 21 | 0 | 600 | 66 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 4, on period from 148 s | 4301 | 21 | 0 | 600 | 161 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 4, on period from 241 s | 4301 | 21 | 0 | 600 | 255 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 5, on period from 58 s | 4301 | 21 | 0 | 600 | 70 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 5, on period from 149 s | 4301 | 21 | 0 | 600 | 161 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 5, on period from 246 s | 4301 | 21 | 0 | 600 | 257 | reaches 100 within 20 s | pass |
| G0c | Mimic attacker port 4, from first reach to 300 s | 4301 | 217 | 133 | 1700 | 84 | by 110 s, then >= 100 | pass |
| G0c | Mimic attacker port 5, from first reach to 300 s | 4301 | 222 | 196 | 1700 | 79 | by 110 s, then >= 100 | pass |
| G0c | Aware attacker port 4, from first reach to 300 s | 4301 | 241 | 118 | 1023 | 60 | by 110 s, then >= 100 | pass |
| G0c | Aware attacker port 5, from first reach to 300 s | 4301 | 241 | 132 | 886 | 60 | by 110 s, then >= 100 | pass |
| G0c | Slow attacker port 4, from first reach to 300 s | 4301 | 209 | 135 | 1170 | 92 | by 110 s, then >= 100 | pass |
| G0c | Slow attacker port 5, from first reach to 300 s | 4301 | 208 | 135 | 1158 | 93 | by 110 s, then >= 100 | pass |
| G0c | EVX attacker port 4, from first reach to 300 s | 4301 | 232 | 100 | 628 | 69 | by 110 s, then >= 100 | pass |
| G0c | EVX attacker port 5, from first reach to 300 s | 4301 | 228 | 100 | 628 | 73 | by 110 s, then >= 100 | pass |
| G0c | DIL attacker port 4, from first reach to 300 s | 4301 | 227 | 100 | 1700 | 74 | by 110 s, then >= 100 | pass |
| G0c | DIL attacker port 5, from first reach to 300 s | 4301 | 237 | 100 | 1700 | 64 | by 110 s, then >= 100 | pass |
| G0a | benign host 1 | 4302 | 301 | 0 | 36 | - | largest < 50 | pass |
| G0a | benign host 2 | 4302 | 301 | 0 | 38 | - | largest < 50 | pass |
| G0a | benign host 3 | 4302 | 301 | 0 | 18 | - | largest < 50 | pass |
| G0a | benign host 4 | 4302 | 301 | 0 | 35 | - | largest < 50 | pass |
| G0b | crowd host d1h3, F2H, crowds and 10 s after | 4302 | 72 | 2 | 15 | - | largest < 50 | pass |
| G0b | crowd host d1h3, RH, crowds and 10 s after | 4302 | 72 | 4 | 39 | - | largest < 50 | pass |
| G0c | G2 attacker port 4, from first reach to 300 s | 4302 | 231 | 100 | 1700 | 70 | by 110 s, then >= 100 | pass |
| G0c | G2 attacker port 5, from first reach to 300 s | 4302 | 234 | 100 | 1700 | 67 | by 110 s, then >= 100 | pass |
| G0c | Spoof attacker port 4, from first reach to 300 s | 4302 | 231 | 100 | 1700 | 70 | by 110 s, then >= 100 | pass |
| G0c | Spoof attacker port 5, from first reach to 300 s | 4302 | 235 | 100 | 1700 | 66 | by 110 s, then >= 100 | pass |
| G0c | Pulse attacker port 4, on period from 55 s | 4302 | 21 | 0 | 600 | 69 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 4, on period from 148 s | 4302 | 21 | 0 | 300 | 162 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 4, on period from 244 s | 4302 | 21 | 0 | 600 | 256 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 5, on period from 52 s | 4302 | 21 | 0 | 300 | 66 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 5, on period from 145 s | 4302 | 21 | 0 | 434 | 160 | reaches 100 within 20 s | pass |
| G0c | Pulse attacker port 5, on period from 235 s | 4302 | 21 | 0 | 600 | 247 | reaches 100 within 20 s | pass |
| G0c | Mimic attacker port 4, from first reach to 300 s | 4302 | 225 | 173 | 1700 | 76 | by 110 s, then >= 100 | pass |
| G0c | Mimic attacker port 5, from first reach to 300 s | 4302 | 223 | 170 | 1700 | 78 | by 110 s, then >= 100 | pass |
| G0c | Aware attacker port 4, from first reach to 300 s | 4302 | 243 | 176 | 1054 | 58 | by 110 s, then >= 100 | pass |
| G0c | Aware attacker port 5, from first reach to 300 s | 4302 | 243 | 117 | 808 | 58 | by 110 s, then >= 100 | pass |
| G0c | Slow attacker port 4, from first reach to 300 s | 4302 | 206 | 135 | 1168 | 95 | by 110 s, then >= 100 | pass |
| G0c | Slow attacker port 5, from first reach to 300 s | 4302 | 216 | 135 | 1215 | 85 | by 110 s, then >= 100 | pass |
| G0c | EVX attacker port 4, from first reach to 300 s | 4302 | 232 | 100 | 628 | 69 | by 110 s, then >= 100 | pass |
| G0c | EVX attacker port 5, from first reach to 300 s | 4302 | 233 | 100 | 628 | 68 | by 110 s, then >= 100 | pass |
| G0c | DIL attacker port 4, from first reach to 300 s | 4302 | 235 | 100 | 1700 | 66 | by 110 s, then >= 100 | pass |
| G0c | DIL attacker port 5, from first reach to 300 s | 4302 | 234 | 100 | 1700 | 67 | by 110 s, then >= 100 | pass |

Crowd host d1h3, whole run (not tested):

| Crowd | Seed | K_h largest | Crowd flows |
|---|---|---|---|
| F2H | 4300 | 15 | 4,541 |
| RH | 4300 | 30 | 4,541 |
| F2H | 4301 | 19 | 4,203 |
| RH | 4301 | 49 | 4,203 |
| F2H | 4302 | 18 | 4,487 |
| RH | 4302 | 42 | 4,487 |

| Part | Result |
|---|---|
| G0a | pass |
| G0b | pass |
| G0c | pass |

G0: pass

## Notes (written after the check, not part of the rule)

- The margins are uneven. In RH, seed 4301, the crowd host reached K_h = 49 against the gate's 50. The
  block condition itself needs 100, so the host stays well short of a block, but RH on the testbed
  may come closer than this offline count, which ignores evictions and timing jitter.
- Normal hosts reached at most 38, which is 38 % of the block minimum.
- Attackers that fill fast (G2, Spoof, EVX, DIL) cross 100 about 15-25 s after their attack starts.
  Slow crosses at 85-95 s, which is 35-45 s after the attack starts. FEVER-K may therefore block Slow
  later than FEVER does, as section 7 of the preregistration expected.
- DIL's one-shot flows never count, so its K_h matches G2's, as intended.
