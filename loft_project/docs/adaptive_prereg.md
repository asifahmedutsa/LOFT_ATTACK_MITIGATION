# FEVER-K against attackers that open new flows instead of refreshing: preregistration

Approved by the user on 1 December 2026 and committed before any code below was written and before
any check or run. A follow-up to the keep-alive study (docs/keepalive_prereg.md, results
974f5e0). It changes none of the earlier results; FEVER and FEVER-K stay as evaluated there.

## 1. Why

FEVER-K blocks a host only if at least 100 of its flows are kept alive (refreshed at least twice in
30 s, 2 s to 10 s apart, at most 4 packets per refresh) and at least three times the median host's
count. Section 7 of the keep-alive preregistration named the attacker this condition does not stop:
one that never refreshes a flow and opens new flows instead. Its K_h stays at 0, so neither block rule
can block it under FEVER-K. What remains is crowd mode: once a rule selects the host, its entries that
stayed idle for 2 polls are deleted for 30 s, so a one-packet flow keeps its entry for about 2 s
instead of 10 s. We stated that holding the same share then costs the attacker about five times the
packets. This study measures what such an attacker holds under FEVER-K, against FEVER, which blocks it,
and against no defense.

## 2. The attacks

Two attackers on h5 and h6 (access switch s11), as in every earlier attack, from t = 50 s. Every flow
is a new 5-tuple with one 64 B packet and is never sent again. Each attacker opens r new flows per
second, evenly spaced (one flow every 1/r s). With the 10 s idle timeout and no defense, an attacker
then holds about 10 r entries.

- **NF (new flows, r = 100):** about 1,000 entries per attacker, above FEVER's volume limit on T1B
  (X = 799.5 on s11), so FEVER's volume rule can select it, and FEVER-K's crowd mode can start.
- **NFX (new flows below the volume limit, r = 63):** about 630 entries per attacker, below X, the
  same hold as EVX (628 live flows). Only the eviction rule can select it.

Both rates are fixed now from the volume limit and the idle timeout, not from any run. The attacker
that would hold the same share under crowd mode as NF holds without a defense needs about r = 500 per
attacker, about 1,000 Packet-Ins per second from the two; round 1 of the flash crowds showed that the
controller takes about 700 per second in all (docs/flash2_prereg.md), so that attacker cannot be run
on this testbed and is not tested.

A host that keeps up to 99 flows alive and opens new flows for the rest stays below the minimum of
100 and differs from NF only by those 99 entries; it is not run separately.

## 3. Gate G0 (before the study runs)

- **G0a, offline.** On the exact schedules (loftbench/crowd_signal.py, --keepalive, seeds of section 4),
  every NF and NFX attacker's K_h is 0 at every second. This checks the schedule code only.
- **G0b, testbed load.** One run, NF, no defense, seed 4399 (not used by the study), run name
  adsel_T1B_NF_none_s4399:
  - drop share of controller messages, rconn_overflow / (rconn_queued + rconn_overflow) summed over the
    three switches, at most 10 %;
  - on s11, each attacker holds at least 900 entries at some poll after 70 s, and s11 reaches 70 % of
    3,500 entries (rho) at some poll.

G0b may fail. In round 1 of the flash crowds Ryu took about 630 Packet-Ins per second from the replay
and about 700 at most, and each new attack flow can raise a Packet-In at every switch on its path, so
NF's 200 new flows per second may exceed what the controller takes.

If G0a fails, the schedule code is fixed and G0a is repeated. If G0b fails, the study stops and the
result is reported; the rates are not changed. The selection run is not a result.

## 4. Runs

- T1B, tree3, capacity 3,500, benign scale 0.5, idle timeout 10 s, 1 s polls, new-connection probe on,
  300 s runs, as in the campaign and the keep-alive study's attack runs.
- Methods: no defense, FEVER (fever-fl-ll), FEVER-K (fever-fl-ll-ka), unchanged from the keep-alive
  study.
- Seeds 4400, 4401, 4402, used by no earlier run or check.
- 2 attacks x 3 methods x 3 seeds = 18 runs, named ad_T1B_<NF|NFX>_<method>_s<seed>, about 1.6 h.
  Order: by seed, then attack, then method.
- Invalid runs: the campaign's rule with amendment 1; one rerun pass; a run invalid twice is reported
  as missing.

## 5. Measures

As in the keep-alive study: attack occupancy (mean share of s11 held by the attackers after the attack
starts), benign harm, new-connection success, first block per attacker, K_h at each block, crowd_host
events (time, host, rule, K_h), benign entries deleted per minute, plus:
- the drop share of controller messages per run;
- the attackers' packets sent per entry-second held (from the truth files and the entry log), the
  cost the attacker pays for its share.

## 6. Pass rules (no significance tests; three seeds)

Expected now: FEVER blocks NF by the volume rule soon after the table reaches rho, and FEVER-K does not
block it, so FEVER-K's occupancy under NF will be higher than FEVER's. The rules ask whether crowd mode
bounds it and whether benign traffic pays.

- **D1 (NF, crowd mode bounds the share).** FEVER-K's mean attack occupancy under NF is at most half of
  no defense's. (From section 1, a crowd-mode entry lives about 2 to 3 s against 10 s, and crowd mode
  lapses 30 s after the last selection, so we expect about a third; one half leaves room for the
  cycle.)
- **D2 (benign harm).** Under NF and under NFX, each on its own, FEVER-K's mean benign harm is at most
  1.0 point above FEVER's (the K1 margin).
- **D3 (NFX, not worse than FEVER).** FEVER-K's mean attack occupancy under NFX is at most 2 points above
  FEVER's (the K2 margin).
- Reported beside them, not tested: FEVER-K's occupancy under NF minus FEVER's (the price of the
  condition against this attacker); first-block times; crowd_host events and their rules; benign
  entries deleted per minute; packets per entry-second for NF under no defense and under FEVER-K;
  new-connection success.

Stated now: D3 can pass without telling FEVER and FEVER-K apart, because at about 630 entries per
attacker the table may not reach rho and neither rule may act. If no rule selects an NFX attacker in
any FEVER or FEVER-K run, this is reported as such. A FEVER-K that fails D1 is reported as not
defending against this attacker; no setting is changed after the runs.

## 7. Files

- loftbench/config.py: attacks NF and NFX (refresh off, step r, gap 1 s, burst rate r, two attackers,
  source mode host). Existing variants unchanged.
- loftbench/crowd_signal.py: G0a for NF and NFX; report in results/adaptive_gate/report.md.
- testbed/root/loft-testbed: accept NF and NFX (needs install.sh, run by the user, before any run).
- testbed/campaign_adaptive.sh (G0b, then the 18 runs and one rerun pass),
  testbed/analyze_adaptive.py: results/testbed_adaptive/runs.csv and report.md.
