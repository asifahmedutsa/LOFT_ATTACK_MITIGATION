# Blocking only hosts that keep flows alive (keep-alive condition): preregistration

Approved by the user on 30 November 2026 and committed before any code below was written and
before any check or run. A follow-up to the one-host flash-crowd results
(docs/flash2_prereg.md, docs/crowdseeds_prereg.md) and to the stopped crowd-guard study
(docs/crowdguard_prereg.md). It changes none of the earlier results; FEVER as evaluated in the
campaign stays FEVER.

## 1. Why

When one host sends a whole flash crowd, FEVER blocks that benign host: 11 of 13 runs (round 2 and
the ten extra seeds, exact 95 % interval 55 % to 98 %). Over the ten extra seeds its mean benign harm
was 20.8 % against 0.06 % without a defense. Every setting of the sensitivity study blocked it as well. Both block rules
are involved: in the ten extra seeds, 5 blocks came from the volume rule and 4 from the eviction rule.

The crowd-guard study tried to stop these blocks with a per-host *share* of refreshed flows and
stopped at its gate: attackers' shares fell to 0.50-0.67 while they were still opening flows, and
Pulse's fell to 0 at each on period. A share has a second weakness found after that study: an
attacker can lower it at no cost by adding one-shot flows, which also fill the table.

This study uses an absolute count instead. A low-rate attacker holds the table only by sending on
many flows again and again before the idle timeout, with few packets each time. A crowd flow, or most
benign flows, sends and stops. The count of such kept-alive flows per host grows as the attacker
holds more of the table, and adding one-shot flows does not lower it.

## 2. Related work checked before drafting (30 November 2026)

- Among the LOFT defenses, only FTOP [Tang et al., IEEE TNSE 2023, 10.1109/TNSE.2023.3297650]
  handles flash crowds. It decides at table level whether the table fills because of an attack or
  of legitimate users, and in the second case evicts the entries with the lowest significance score
  (packet and byte counts). It never blocks a host. Its crowd is one host (h2) replaying univ2 at
  2,000 packets per second.
- SwoRD [preprint, 2025, 10.21203/rs.3.rs-7576419/v1] analyses rule durations and blocks the attack
  source; no flash crowd is evaluated. POAGuard [IEEE Access 2023, 10.1109/ACCESS.2023.3330224] and
  LIDISA [Int. J. Inf. Secur. 2024, 10.1007/s10207-024-00897-x] evict or delete rules and do not
  block hosts.
- Work on telling DDoS from flash crowds assumes a crowd comes from many sources (Jung et al., WWW
  2002, 10.1145/511446.511485) or uses flow similarity (Yu et al., IEEE TPDS 2012,
  10.1109/TPDS.2011.262) or arrival regularity (Thapngam et al., INFOCOM Workshops 2011,
  10.1109/INFCOMW.2011.5928950).
- We found no LOFT defense that decides whether to block a host by the number of flows it keeps
  alive. The search was targeted (OpenAlex and Crossref, the papers in "Other Paper/"), not a full
  survey. The refresh signal itself is not new (FEVER's own features include idle polls; FloRa uses
  packet arrival frequency), and deleting a host's idle entries is close to a shorter idle timeout.
  The claim is limited to the block condition.

## 3. The keep-alive count

Measured per flow (5-tuple and source MAC), not per entry, because FEVER evicts flagged entries and
an evicted attack flow returns at its next packet as a new Packet-In.
- A flow is **refreshed** when the controller sees a packet of it (a counter rise at a poll, or a
  Packet-In) at least 2 s and less than 10 s after its previous packet.
- A flow is **kept alive** at time t when it was refreshed at least twice in (t - 30 s, t] and sent
  at most 4 packets per refresh on average in that window.
- **K_h(t)** is the number of kept-alive flows of host h at time t, counted at every poll whether or
  not the table is above rho.

Values fixed now, from the attacks' definitions and not from any testbed run: 2 s and 10 s as in the
crowd-guard study (the idle timeout), 30 s window, at least two refreshes, 4 packets (Mimic sends 1
to 3 per refresh, Slow 1 to 2).

## 4. The variant: FEVER-K (fever-fl-ll-ka)

FEVER unchanged (detector, tau, rho = 70 %, eviction, both block rules, ingress blocking), plus:
- **Keep-alive condition.** Either block rule may block host h only if also
  K_h(t) >= 100 and K_h(t) >= 3 max(median over the switch's hosts of K, 10).
  The minimum of 100 and the factor of 3 follow the eviction rule (E_h >= 50 in 10 s, factor 3),
  scaled to the 30 s window; they are not tuned on any run.
- **Crowd mode.** A host that a block rule selects but the condition stops is not blocked. For 30 s
  (renewed while a rule keeps selecting it), at each poll FEVER deletes that host's entries whose
  counters did not change for 2 polls. These deletions are not counted as evictions (e_h), so crowd
  mode cannot feed the eviction rule. The controller logs a crowd_host event (time, host, switch,
  K_h, rule).

## 5. Gate G0: an offline check before any testbed run

On the exact schedules the testbed would send (loftbench/crowd_signal.py extended; T1B, benign
scale 0.5), with seeds 4300, 4301 and 4302, used by no earlier run or check:
- **G0a, benign hosts.** In the T1B replay with no crowd and no attack, every benign host's K_h stays
  below 50 at every second.
- **G0b, crowd host.** In both one-host crowds of section 6 (synthetic F2H and replay RH), the crowd
  host's K_h stays below 50 during each crowd and the 10 s after it.
- **G0c, attackers.** For each of the eight attacks of section 6, every attacker host reaches
  K_h >= 100 within 60 s of its attack's start and stays at or above 100 to the end, except Pulse,
  which must reach 100 within 20 s of the start of each on period.

The offline check counts refreshes from the schedules, without evictions, which is what the
controller sees per flow. If any part fails, the study stops, the result is reported, and no FEVER
variant is built.

## 6. Testbed runs (only if G0 passes)

Seeds 4300-4302. Invalid runs: the campaign's rule with amendment 1; one rerun pass; a run invalid
twice is reported as missing.

**Crowds** (round 2 settings: tree3, capacity 2,000, crowd rate F2 from round 2's selection, three
12 s crowds per run):
- F2: the crowd spread over the four benign hosts (round 2).
- F2H: the synthetic crowd (about 5 packets, 50 ms apart) from one host, d1h3 (round 2).
- **RH (new):** the same crowd times and new-flow rate as F2H from d1h3, but each crowd flow copies
  the packet times and sizes of a benign flow drawn at random from the T1B replay. About 6.5 % of
  replayed flows refresh within the idle timeout (results/crowd_signal/report.md), so this crowd
  contains periodic flows, which is the case most likely to break the condition.
- Methods: no defense, FEVER, FEVER-K, FTOP. 3 placements x 3 seeds x 4 methods = 36 runs.

**Attacks** (campaign settings: T1B, capacity 3,500):
- G2, Spoof, Pulse, Mimic, Aware, Slow, EVX, and **DIL (new)**: G2's refreshed flows plus, at every
  burst, three one-shot flows (one packet, never refreshed) for each new refreshed flow.
- Methods: FEVER, FEVER-K. 8 attacks x 3 seeds x 2 methods = 48 runs.

84 runs, about 7.5 h, plus one rerun pass.

## 7. Pass rules (no significance tests; three seeds)

- **K1 (crowds).** FEVER-K blocks no benign host in any of its 9 crowd runs, and its mean benign harm
  in each placement is at most 1.0 point above no defense's.
- **K2 (attacks, not worse than FEVER).** For each of the eight attacks, FEVER-K's mean attack
  occupancy is at most 2 points above FEVER's and its mean benign harm at most 0.1 point above
  FEVER's. Each attack passes or fails on its own.
- Reported beside them, not tested: first-block time per attack against FEVER's; crowd_host events
  in attack runs (an attacker the condition stops shows up here); K_h at each block; FTOP's results
  on the three crowds; benign entries deleted in crowd mode per minute.

Stated now: Pulse and Slow are the attacks most likely to fail K2 through later blocks. RH is the
crowd most likely to fail K1. The condition does not address attackers that stay below the volume
limit (EVX, Slow); K2 only asks that FEVER-K is not worse there. An attacker that stops refreshing
and opens new flows instead is not stopped by the condition; crowd mode then deletes its entries
after about 2 s instead of 10 s, so holding the same share costs it about five times the packets.
This study does not test that attacker.

## 8. Files

- loftbench/crowd_signal.py: G0 extended (per-host K_h, crowds F2H and RH, DIL); report in
  results/keepalive_gate/report.md.
- loftbench/config.py: attack DIL. loftbench/traffic.py and testbed/traffic_driver.py: crowd RH.
- testbed/loft_ryu_app.py: method fever-fl-ll-ka (per-flow refresh tracking, K_h, the condition,
  crowd mode, crowd_host log); testbed/root/loft-testbed: accept it. Needs install.sh (run by the
  user) before any run.
- testbed/campaign_keepalive.sh, testbed/analyze_keepalive.py: results/testbed_keepalive.
