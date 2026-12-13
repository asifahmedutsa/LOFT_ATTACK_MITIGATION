"""Experiment configuration: switch parameters, domain traffic profiles and
LFTO attack variants. Everything an experiment depends on is declared here so
that a run is fully described by (domain, variant, seed, defense, SimConfig)."""
from dataclasses import dataclass, field, asdict
from typing import Dict, Tuple


@dataclass(frozen=True)
class SimConfig:
    capacity: int = 3500          # total flow-table entries (DMS-BTT setting)
    infra_rules: int = 1          # table-miss rule occupies one entry
    idle_timeout: float = 10.0    # seconds (DMS-BTT setting)
    dt: float = 0.1               # simulation tick (s)
    poll_interval: float = 1.0    # flow-stats polling period (s)
    duration: float = 300.0       # episode length (s)
    attack_start: float = 50.0    # DMS-BTT offline onset

    def to_dict(self):
        return asdict(self)


# Benign flow kinds. Each kind is a family of flows with its own packet-count,
# inter-arrival and size distribution. "periodic" flows (keepalives, IoT
# telemetry, heartbeats) send one small packet every few seconds and are the
# realistic hard negatives for LFTO detection.
FLOW_KINDS = ("dns", "mice", "elephant", "periodic", "interactive", "flash")


@dataclass(frozen=True)
class DomainProfile:
    name: str
    new_flow_rate: float                       # benign flow arrivals per second
    mix: Dict[str, float]                      # probability of each flow kind
    n_clients: int = 400                       # benign source-IP pool
    zipf_a: float = 1.15                       # source popularity skew
    periodic_period: Tuple[float, float] = (1.0, 9.5)
    periodic_duration: Tuple[float, float] = (20.0, 120.0)
    elephant_pareto: Tuple[float, float] = (1.5, 50.0)  # (alpha, x_m)
    flash_events: int = 0                      # flash crowds per 300 s
    flash_rate: float = 0.0                    # extra flows/s during a crowd
    flash_len: float = 10.0


DOMAINS: Dict[str, DomainProfile] = {
    # Enterprise/campus: bigFlows-like mixture.
    "D1": DomainProfile(
        name="D1-enterprise", new_flow_rate=85.0,
        mix={"dns": .35, "mice": .43, "elephant": .03, "periodic": .07, "interactive": .12},
    ),
    # IoT edge: many low-rate periodic telemetry flows (hard negatives).
    "D2": DomainProfile(
        name="D2-iot", new_flow_rate=60.0,
        mix={"dns": .25, "mice": .30, "elephant": .01, "periodic": .35, "interactive": .09},
        n_clients=1200, zipf_a=1.05, periodic_period=(2.0, 9.8),
    ),
    # Cloud front-end: more elephants and benign flash crowds from many sources.
    "D3": DomainProfile(
        name="D3-cloud", new_flow_rate=65.0,
        mix={"dns": .25, "mice": .45, "elephant": .07, "periodic": .08, "interactive": .15},
        flash_events=2, flash_rate=120.0, flash_len=12.0,
    ),
}


@dataclass(frozen=True)
class AttackVariant:
    """LFTO attack following the DMS-BTT recurrence N_i = N_{i-1} + S.

    Every burst re-sends packets on all live attack flows (refreshing them
    before the idle timeout) and opens S new flows, until each attacker holds
    M flows. Inter-burst gap t1 ~ U(t1_range).
    """
    name: str
    step: int                                  # S
    t1_range: Tuple[float, float]
    max_flows: int = 1700                      # M per attacker
    pkts_per_refresh: Tuple[int, int] = (1, 1)
    size_mode: str = "fixed"                   # "fixed" (64 B) | "benign"
    src_mode: str = "host"                     # "host" | "pool" | "spoof"
    burst_pps: float = 1500.0                  # send rate within a burst
    pulse_on: float = 0.0                      # >0 enables on/off pulsing
    pulse_off: float = 0.0
    n_attackers: int = 2
    refresh: bool = True                       # False: one-packet flows, never refreshed (flood)
    oneshot_per_new: int = 0                   # >0: also this many one-packet flows per new flow
    alfo_groups: int = 0                       # >0: ALFO (loftbench.traffic.generate_alfo), sends per cycle


VARIANTS: Dict[str, AttackVariant] = {
    # DMS-BTT reference parameter sets.
    "A1": AttackVariant("A1-dms-s75", 75, (5.0, 8.5), src_mode="pool"),
    "A2": AttackVariant("A2-dms-s100", 100, (5.5, 9.0), src_mode="host"),
    "A3": AttackVariant("A3-dms-s125", 125, (6.0, 9.5), src_mode="pool"),
    # Stronger adversaries.
    "A4": AttackVariant("A4-mimic", 100, (6.0, 9.5), pkts_per_refresh=(1, 3),
                        size_mode="benign", src_mode="pool"),
    "A5": AttackVariant("A5-spoof", 100, (5.5, 9.0), src_mode="spoof"),
    "A6": AttackVariant("A6-slowfill", 45, (8.0, 9.8), pkts_per_refresh=(1, 2),
                        size_mode="benign", src_mode="spoof"),
    "A7": AttackVariant("A7-pulse", 300, (5.0, 8.0), src_mode="host",
                        pulse_on=60.0, pulse_off=30.0),
}

# Heterogeneous attack exposure used for training. A6 is never seen in
# training by any controller (zero-day variant).
EXPOSURE: Dict[str, Tuple[str, ...]] = {
    "D1": ("A1", "A4"),
    "D2": ("A2", "A5"),
    "D3": ("A3", "A7"),
}
UNSEEN_VARIANTS = ("A6",)
# Names used in documents and figures (run names and code keep A1-A7 and E9P): G1-G3 are the
# DMS-BTT parameter groups; E9P is "defense-aware", tuned against our earlier defenses.
ATTACK_NAMES = {"A1": "G1", "A2": "G2", "A3": "G3", "A4": "Mimic", "A5": "Spoof", "A6": "Slow",
                "A7": "Pulse", "E9P": "Aware"}


def gap_variant(g):
    """Adaptive fast-refresh attacker (revision step 4): spoofing, size-mimicking LFTO
    refreshing every 0.9g-g seconds; the burst rate refreshes all 1,700 flows of an
    attacker well within a gap."""
    return AttackVariant(f"X-gap{g:g}", 100, (0.9 * g, g), size_mode="benign", src_mode="spoof",
                         burst_pps=max(1500.0, 1.25 * 1700 / (0.9 * g)))


def attack_variant(key):
    """A1-A7, X<gap> for the fast-refresh sweep (for example X0.25, X1, X9), E9P: E9's best
    response to six of seven defenses (t2-3_p1-3_benign_pool_M1700 in loftbench.e9_adaptive), or
    EVX (volume-evading), DIL (dilution) or NF and NFX (new flows only)."""
    if key in VARIANTS:
        return VARIANTS[key]
    if key == "E9P":
        return AttackVariant("t2-3_p1-3_benign_pool_M1700", 100, (2.0, 3.0), max_flows=1700,
                             pkts_per_refresh=(1, 3), size_mode="benign", src_mode="pool")
    if key == "EVX":
        # Volume-evading (docs/final_campaign_prereg.md, held out): A2, but each attacker keeps at
        # most 628 live flows, 0.8 x FEVER's lowest per-switch volume limit on T1B (s12, 784.5),
        # refreshed before the idle timeout as A2 does (t1 <= 9 s against 10 s).
        return AttackVariant("EVX-volume-evading-M628", 100, (5.5, 9.0), max_flows=628, src_mode="host")
    if key == "DIL":
        # Dilution (docs/keepalive_prereg.md): A2, plus at every burst three one-shot flows (one
        # packet, never refreshed) for each new refreshed flow.
        return AttackVariant("DIL-dilution-x3", 100, (5.5, 9.0), src_mode="host", oneshot_per_new=3)
    if key in ("NF", "NFX"):
        # New-flow attackers (docs/adaptive_prereg.md): each of the two attackers opens r new one-packet
        # flows per second, evenly spaced, and never sends on a flow again; NF r = 100 (about 1,000
        # entries each at the 10 s idle timeout, above X), NFX r = 63 (about 630, the hold of EVX).
        r = 100 if key == "NF" else 63
        return AttackVariant(f"{key}-newflow-r{r}", r, (1.0, 1.0), max_flows=10**9, src_mode="host",
                             burst_pps=float(r), refresh=False)
    if key.startswith("X"):
        return gap_variant(float(key[1:]))
    # rDefender's attacks (loftbench.e2_repro.ATTACKS, repeated here so the testbed driver need
    # not import the simulator's experiment code): floods at 300 and 2,000 new flows/s, and the
    # advanced low-rate attack ALA, 306 new flows/s with benign-like 1,400 B packets.
    if key == "LA":
        return AttackVariant("LA-flood300", 300, (1.0, 1.0), max_flows=10**9, src_mode="pool",
                             burst_pps=300.0, n_attackers=1, refresh=False)
    if key == "HA":
        return AttackVariant("HA-flood2000", 2000, (1.0, 1.0), max_flows=10**9, src_mode="pool",
                             burst_pps=2000.0, n_attackers=1, refresh=False)
    if key == "ALA":
        return AttackVariant("ALA-306", 306, (1.0, 1.0), max_flows=10**9, src_mode="pool",
                             burst_pps=306.0, n_attackers=1, refresh=False, size_mode="benign")
    # ALFO (docs/alfo_plan.md, Zeng et al. 2024, their ALFOAttack.py): one attacker; cycle T in
    # t1_range, n new flows per step in step, at most 15 n held; n scaled by 3,500 / 1,500.
    if key == "AF":
        return AttackVariant("ALFO-FIFO", 233, (8.0, 8.0), max_flows=15 * 233, src_mode="pool",
                             burst_pps=5000.0, n_attackers=1, alfo_groups=20)
    if key == "AL":
        return AttackVariant("ALFO-LRU", 233, (1.0, 1.0), max_flows=15 * 233, src_mode="pool",
                             burst_pps=5000.0, n_attackers=1, alfo_groups=1)
    if key == "AR":
        return AttackVariant("ALFO-Random", 350, (8.0, 8.0), max_flows=15 * 350, src_mode="pool",
                             burst_pps=5000.0, n_attackers=1, alfo_groups=1)
    raise KeyError(key)
