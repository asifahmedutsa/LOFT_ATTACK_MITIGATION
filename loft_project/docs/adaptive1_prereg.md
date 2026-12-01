# FEVER-K against one attacker that opens new flows instead of refreshing: preregistration

Approved by the user on 1 December 2026 and committed before any code below was written and before
any check or run. It replaces the stopped study of docs/adaptive_prereg.md (gate G0b failed,
1a86775) and changes none of the earlier results; FEVER and FEVER-K stay as evaluated in the
keep-alive study (docs/keepalive_prereg.md).

## 1. Why, and what changed from the stopped study

The question is the same as in docs/adaptive_prereg.md, section 1: what an attacker that never
refreshes a flow, and therefore always has K_h = 0, holds under FEVER-K, where only crowd mode acts
against it.

The stopped study failed its load gate. With two attackers opening 100 new flows per second each,
Open vSwitch dropped 21.1 % of the controller messages (limit 10 %) and new-connection success fell to
8.3 % with no defense (results/testbed_adaptive/gate.txt). That design also had an error: it treated
70 % as the occupancy at which the volume rule acts. The volume rule acts at 90 % (vol_rho in
loftbench/defenses.py); 70 % (rho) is where eviction, and so the eviction rule, starts. In the gate run
s11 peaked at 80 % of 3,500 entries, so the volume rule might never have acted.

This study halves the added load and makes the table small enough for both rules:
- **one attacker** (h5, on access switch s12; every flow crosses the core switch s11) instead of two;
- **tables of 2,000 entries** instead of 3,500, the setting of the flash-crowd studies (docs/flash2_prereg.md)
  and the one FTMaster and rDefender evaluate at. FEVER's volume limit X stays as calibrated
  (799.5 entries on s11).

With about 850 to 960 benign entries on s11 (keep-alive study, attack and crowd runs) and about 1,000
from the attacker, s11 can reach 90 % (1,800 entries). The added new-flow rate, 100 per second, is close
to what the flash crowds at F2 added with no messages dropped.

## 2. The attacks

As in docs/adaptive_prereg.md, section 2, but with one attacker (testbed option --attackers 1). The
attacker opens r new 5-tuples per second, evenly spaced, each with one 64 B packet that is never sent
again, from t = 50 s.
- **NF (r = 100):** about 1,000 entries at the 10 s idle timeout, above X and above three times any
  benign host's, so the volume rule can select it when s11 is at least 90 % full.
- **NFX (r = 63):** about 630 entries, below X. Only the eviction rule can select it, once s11 is at least
  70 % full.

The attack definitions (loftbench/config.py, NF and NFX) are unchanged; gate G0a of the stopped study
(results/adaptive_gate/report.md, K_h = 0 for every attacker) covers the schedules. It is repeated
for this study's seeds.

## 3. Gate G0

- **G0a, offline.** As in the stopped study (loftbench/crowd_signal.py --adaptive), for seeds 4409-4412
  and one attacker: the attacker's K_h is 0 at every second.
- **G0b, testbed load.** One run, NF, no defense, one attacker, tables of 2,000, seed 4409 (not used by
  the study), run name ad1sel_T1B_NF_none_s4409:
  - drop share of controller messages, rconn_overflow / (rconn_queued + rconn_overflow) summed over the
    three switches, at most 10 %;
  - on s11, the attacker holds at least 900 entries at some poll after 70 s;
  - s11 reaches 90 % of 2,000 entries (1,800) at some poll.

If G0b fails, the study stops and the result is reported; the rate, the table size and the number of
attackers are not changed. The gate run is not a result.

## 4. Runs

- T1B, tree3, capacity 2,000 on all three switches, benign scale 0.5, idle timeout 10 s, 1 s polls,
  new-connection probe on, 300 s runs, one attacker.
- Methods: no defense, FEVER (fever-fl-ll), FEVER-K (fever-fl-ll-ka), unchanged.
- Seeds 4410, 4411, 4412, used by no earlier run or check.
- 2 attacks x 3 methods x 3 seeds = 18 runs, named ad1_T1B_<NF|NFX>_<method>_s<seed>, about 1.6 h.
  Order: by seed, then attack, then method.
- Invalid runs: the campaign's rule with amendment 1; one rerun pass; a run invalid twice is reported
  as missing.

## 5. Measures

As in docs/adaptive_prereg.md, section 5, with one attacker: attack occupancy, benign harm,
new-connection success, first block, K_h at each block, crowd_host events (time, host, rule, K_h),
benign entries deleted per minute, the drop share of controller messages per run, and the attacker's
packets per entry-second held on s11.

## 6. Pass rules (no significance tests; three seeds)

Expected now: FEVER blocks NF, by either rule, and FEVER-K does not, so FEVER-K's occupancy under NF
will be higher than FEVER's.

- **D1 (NF, crowd mode bounds the share).** FEVER-K's mean attack occupancy under NF is at most half of
  no defense's.
- **D2 (benign harm).** Under NF and under NFX, each on its own, FEVER-K's mean benign harm is at most
  1.0 point above FEVER's.
- **D3 (NFX, not worse than FEVER).** FEVER-K's mean attack occupancy under NFX is at most 2 points above
  FEVER's.
- Reported beside them, not tested: FEVER-K's occupancy under NF minus FEVER's; first-block times; which
  rule selected the attacker (from the crowd_host events under FEVER-K, and from the table at the block
  under FEVER); benign entries deleted per minute; packets per entry-second for NF under no defense and
  under FEVER-K; new-connection success; drop share.

Stated now: D3 may not tell FEVER and FEVER-K apart if no rule selects the NFX attacker; this is
reported as such. A FEVER-K that fails D1 is reported as not defending against this attacker; no
setting is changed after the runs. Results with one attacker in tables of 2,000 do not say what two or
more such attackers would hold, which this testbed's controller cannot carry.

## 7. Files

- loftbench/crowd_signal.py: G0a with one attacker and seeds 4409-4412; report in
  results/adaptive1_gate/report.md.
- testbed/root/loft-testbed: accept --attackers 1 (needs install.sh, run by the user, before any run).
  testbed/run_testbed.py already builds the tree with any number of attackers.
- testbed/campaign_adaptive1.sh (G0b, then the 18 runs and one rerun pass), testbed/analyze_adaptive1.py:
  results/testbed_adaptive1/runs.csv and report.md.
