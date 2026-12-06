"""Defense policies executed by the controller at every stats poll."""
import numpy as np

from .sim import Defense


def dms_transform(X, numb_mode="bytes"):
    """DMS-BTT flow features (Numb, PIT, Sizep). numb_mode="packets" replaces the
    byte count with the packet count (bytes / Sizep); the paper's definition must
    be checked against its Section 4."""
    if numb_mode == "bytes":
        return X
    X = X.copy()
    X[:, 0] = X[:, 0] / np.maximum(X[:, 2], 1e-6)
    return X


def _proba(model, X):
    p = model.predict_proba(X)
    return p[:, 1] if p.ndim == 2 else p


def _elephants(byts, pct=90):
    if len(byts) == 0:
        return np.zeros(0, bool)
    return byts >= np.percentile(byts, pct)


class OVSEvict(Defense):
    """Switch-side eviction on full table (OVS overflow_policy=evict):
    evict the entries closest to idle expiry. No controller logic."""
    name = "ovs-evict"

    def __init__(self):
        self.evict_on_full = self._evict

    @staticmethod
    def _evict(n_needed, cand, last_seen, idle_to, now):
        remaining = last_seen[cand] + idle_to[cand] - now
        k = min(n_needed, len(cand))
        return cand[np.argpartition(remaining, k - 1)[:k]] if k > 0 else cand[:0]


class ThresholdLRU(Defense):
    """Occupancy-triggered heuristic: above H1 delete the lowest-rate entries
    until occupancy falls below H2. No learning."""
    name = "threshold-lru"

    def __init__(self, h1=0.90, h2=0.75):
        self.h1, self.h2 = h1, h2

    def on_poll(self, t, obs):
        occ = obs["count"] / obs["capacity"]
        if occ < self.h1:
            return None, None
        n_del = obs["count"] - int(self.h2 * obs["capacity"])
        rate = obs["pkts"] / np.maximum(t - obs["install_t"], 1.0)
        return obs["fids"][np.argsort(rate, kind="stable")[:n_del]], None


class DMSBTT(Defense):
    """Reimplementation of DMS-BTT (two-level threshold defense).

    State detection: CatBoost on (FN, APIT) -> {normal, pre-overflow attack,
    overflow attack}. Malicious-flow identification: CatBoost on
    (Numb, PIT, Sizep). Mitigation: when an attack state is detected and
    occupancy >= H2, delete entries classified malicious; if occupancy is
    still >= H1, delete further entries in decreasing malicious probability
    until occupancy < H2. Elephant flows (top 10% bytes) are protected.

    Revision knobs (defaults reproduce the original reimplementation):
    p_thresh is the flow-classifier decision threshold; numb_mode selects the
    Numb definition; blocklist_s > 0 refuses re-admission of flows deleted as
    malicious for that many seconds (their packets are dropped at the controller).
    gate_h1=False follows the paper above H1 (Algorithm 1, lines 15-17): evict without
    consulting the state classifier (amendment 3 of docs/final_campaign_prereg.md); the
    default keeps the campaign's behaviour, where the classifier gates every occupancy.
    """
    name = "dms-btt"
    needs_features = True

    def __init__(self, state_model, flow_model, h1=0.90, h2=0.75, p_thresh=0.5,
                 numb_mode="bytes", blocklist_s=0.0, gate_h1=True):
        self.state_model, self.flow_model = state_model, flow_model
        self.gate_h1 = gate_h1
        self.h1, self.h2 = h1, h2
        self.p_thresh, self.numb_mode, self.blocklist_s = p_thresh, numb_mode, blocklist_s
        if blocklist_s > 0:
            self.admit_filter = self._admit

    def reset(self, ctx):
        self.blocked_until = np.zeros(ctx["n_flows"])

    def _admit(self, fids, now):
        return self.blocked_until[fids] <= now

    def on_poll(self, t, obs):
        cap, n = obs["capacity"], obs["count"]
        if n == 0:
            return None, None
        occ = n / cap
        if occ < self.h2:
            return None, None
        if self.gate_h1 or occ < self.h1:
            st = int(np.ravel(self.state_model.predict(
                np.array([[obs["state"]["FN"], obs["state"]["APIT"]]])))[0])
            if st == 0:
                return None, None
        p = _proba(self.flow_model, dms_transform(obs["dms"], self.numb_mode))
        eleph = _elephants(obs["bytes"])
        dels = (p >= self.p_thresh) & ~eleph
        if self.blocklist_s > 0:
            self.blocked_until[obs["fids"][dels]] = t + self.blocklist_s
        n_after = n - int(dels.sum())
        if n_after / cap >= self.h1:
            extra = np.flatnonzero(~dels & ~eleph)
            extra = extra[np.argsort(-p[extra], kind="stable")]
            k = n_after - int(self.h2 * cap) + 1
            dels[extra[:k]] = True
        return obs["fids"][dels], None


class DualGuard(Defense):
    """Proposed controller policy (FL-DualGuard).

    Scores every entry with a (federated) detector and acts only under table
    pressure (occupancy >= rho):
      * soft action: entries scoring >= tau_soft are demoted: deleted now and
        re-installed with a short idle timeout on their next Packet-In. A
        benign false positive pays one extra Packet-In and stays forwardable;
        an LFTO flow refreshing every t1 > t_short loses most of its residency.
      * hard action: if occupancy is still >= h_crit, delete the highest-scoring
        non-elephant entries until occupancy <= target (overflow guard).
    tau_soft is calibrated per controller on local benign validation scores so
    that the empirical benign flag rate is <= the declared budget.

    hold_s > 0 adds a flow hold (follow-up to the testbed's E5): a flow demoted for the
    strikes-th time is refused re-admission for hold_s seconds, its packets dropped at the
    controller, as DMS-BTT's blocklist does. With sticky, every refused packet renews the hold,
    so a held flow is released only after hold_s seconds of silence (DualGuard acts only under
    table pressure, so a fixed hold lets a refreshing flow back in once the table has drained). Without it a refreshing attack flow costs the
    controller a Packet-In and a flow-mod at every refresh, which on the Ryu testbed doubled
    the flow-mods and delayed every new connection by seconds.
    """
    needs_features = True

    def __init__(self, model, tau_soft, name="dualguard", soft=True, hard=True,
                 rho=0.5, h_crit=0.90, target=0.80, t_short=1.0, feature_idx=None,
                 inputs="X", numb_mode="bytes", state_model=None, hold_s=0.0, strikes=1,
                 sticky=False):
        self.model, self.tau = model, tau_soft
        self.name = name
        self.soft, self.hard = soft, hard
        self.rho, self.h_crit, self.target, self.t_short = rho, h_crit, target, t_short
        self.feature_idx = feature_idx
        # inputs="dms" scores DMS-BTT's (Numb, PIT, Sizep) features instead of ours;
        # state_model (DMS-BTT state classifier) optionally gates all actions.
        self.inputs, self.numb_mode, self.state_model = inputs, numb_mode, state_model
        self.hold_s, self.strikes, self.sticky = hold_s, strikes, sticky
        if hold_s > 0:
            self.admit_filter = self._admit_hold

    def reset(self, ctx):
        self.demoted = np.zeros(ctx["n_flows"], bool)
        self.strike = np.zeros(ctx["n_flows"], np.int32)
        self.held_until = np.full(ctx["n_flows"], -np.inf)

    def _admit_hold(self, fids, now):
        ok = self.held_until[fids] <= now
        if self.sticky:
            self.held_until[fids[~ok]] = now + self.hold_s
        return ok

    def admit_timeouts(self, fids, now, default):
        return np.where(self.demoted[fids], self.t_short, default)

    def on_poll(self, t, obs):
        cap, n = obs["capacity"], obs["count"]
        if n == 0 or n / cap < self.rho:
            return None, None
        if self.state_model is not None and int(np.ravel(self.state_model.predict(
                np.array([[obs["state"]["FN"], obs["state"]["APIT"]]])))[0]) == 0:
            return None, None
        if self.inputs == "dms":
            s = _proba(self.model, dms_transform(obs["dms"], self.numb_mode))
        else:
            X = obs["X"] if self.feature_idx is None else obs["X"][:, self.feature_idx]
            s = self.model.predict_proba(X)
        flag = s >= self.tau
        dems = obs["fids"][flag]
        if self.soft:
            self.demoted[dems] = True
        if self.hold_s > 0 and len(dems):
            self.strike[dems] += 1
            self.held_until[dems[self.strike[dems] >= self.strikes]] = t + self.hold_s
        dels = None
        n_after = n - int(flag.sum())
        if self.hard and n_after / cap >= self.h_crit:
            eleph = _elephants(obs["bytes"])
            rest = np.flatnonzero(~flag & ~eleph)
            rest = rest[np.argsort(-s[rest], kind="stable")]
            k = n_after - int(self.target * cap)
            dels = obs["fids"][rest[:k]]
        return dels, dems


def weighted_level(demands, weights, target):
    """lam with sum(min(demands, weights * lam)) == target (inf if all fit)."""
    d, w = np.asarray(demands, float), np.asarray(weights, float)
    if np.isfinite(d).all() and d.sum() <= target:
        return np.inf
    lo, hi = 0.0, float(target) / max(w.min(), 1e-9)
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if np.minimum(d, w * mid).sum() > target:
            hi = mid
        else:
            lo = mid
    return lo


def water_level(demands, target):
    """Max-min fair level L with sum(min(demands, L)) == target (inf if all fit).

    Demands may be inf (a port that is being refused has unknown demand)."""
    d = np.asarray(demands, float)
    if np.isfinite(d).all() and d.sum() <= target:
        return np.inf
    lo, hi = 0.0, float(target)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if np.minimum(d, mid).sum() > target:
            hi = mid
        else:
            lo = mid
    return lo


class PortGuard(Defense):
    """Per-ingress-port max-min fair share under table pressure (revision step 4).

    Wraps another defense (or none). Once occupancy reaches rho_q, enforcement
    stays on for hold_s seconds after the last such poll. While it is on, the
    table is held at target = q * capacity: every port gets a quota equal to the
    max-min fair level L, ports above L are trimmed to it (highest detector
    score first, or lowest packet rate when there is no detector), and new
    entries are admitted only while the port's count (at the last poll plus
    the controller's own installs since) is below L. A port that was refused
    since the last poll has unknown demand and is treated as unbounded. An
    honest port therefore keeps min(demand, q * capacity / n_ports) entries
    whatever the attacker's refresh rate, packet sizes or source IPs.

    mode sets how the inner defense runs while PortGuard is enforcing (revision
    step 4b): "full" always runs it on the whole table (step 4), "gated" pauses
    it, "scoped" runs it only on entries of ports above the fair level. order
    picks which entries a trimmed port loses first: "auto" (detector score if
    there is one, else lowest packet rate), "score" or "rate". share="weighted"
    replaces equal shares by weighted max-min fairness, each port weighted by its
    entry count averaged (time constant tau_s) over polls without table pressure;
    those demands fit in the table by construction, and a port that only grows
    under pressure earns little weight.
    """
    MODES = ("full", "gated", "scoped")

    def __init__(self, inner=None, rho_q=0.9, q=0.8, hold_s=30.0, name="portguard", mode="full",
                 order="auto", share="equal", tau_s=60.0):
        if (mode not in self.MODES or order not in ("auto", "score", "rate")
                or share not in ("equal", "weighted")):
            raise ValueError((mode, order, share))
        self.inner, self.rho_q, self.q, self.hold_s, self.name = inner, rho_q, q, hold_s, name
        self.mode, self.order, self.share, self.tau_s = mode, order, share, tau_s
        self.needs_features = bool(inner is not None and inner.needs_features)
        self._inner_admit = getattr(inner, "admit_filter", None)
        self.admit_filter = self._admit

    def reset(self, ctx):
        if self.inner is not None:
            self.inner.reset(ctx)
        self.port = ctx["flow_port"]
        if self.port is None:
            raise ValueError("PortGuard needs traffic.flow_port (see ports.assign_ports)")
        # A controller that learns ports as traffic arrives passes a fixed n_ports.
        n_ports = int(ctx.get("n_ports") or int(self.port.max()) + 1)
        self.quota = np.full(n_ports, np.inf)
        self.used = np.zeros(n_ports)        # entries at last poll + installs since
        self.refused = np.zeros(n_ports, bool)
        self.active_until = -np.inf
        self.base = np.zeros(n_ports)        # calm-period demand per port (weighted share)
        self.base_n = 0

    def admit_timeouts(self, fids, now, default):
        if self.inner is not None:
            return self.inner.admit_timeouts(fids, now, default)
        return np.full(len(fids), default)

    def _admit(self, fids, now):
        ok = np.ones(len(fids), bool)
        if self._inner_admit is not None:
            ok &= self._inner_admit(fids, now)
        p = self.port[fids]
        if np.isfinite(self.quota).any():
            # Rank of each new flow within its port, in arrival order.
            order = np.argsort(p, kind="stable")
            ps = p[order]
            start = np.r_[0, np.flatnonzero(np.diff(ps)) + 1]
            rank = np.arange(len(ps)) - np.repeat(start, np.diff(np.r_[start, len(ps)]))
            room = self.quota[ps] - self.used[ps]
            okq = np.empty(len(fids), bool)
            okq[order] = rank < room
            # Flows refused by the inner defense do not consume quota.
            okq |= ~ok
            self.refused[np.unique(p[~okq])] = True
            ok &= okq
        np.add.at(self.used, p[ok], 1)
        return ok

    def _scores(self, obs, idx):
        m = getattr(self.inner, "model", None)
        if (self.order != "rate" and m is not None and "X" in obs
                and getattr(self.inner, "inputs", "X") == "X"):
            X = obs["X"] if self.inner.feature_idx is None else obs["X"][:, self.inner.feature_idx]
            return m.predict_proba(X[idx])
        # No detector: evict the lowest packet rate first.
        age = np.maximum(obs["t"] - obs["install_t"][idx], 1.0)
        return -obs["pkts"][idx] / age

    def _level(self, counts, refused, cap):
        """Per-port quota array, or None if every port's demand fits."""
        d = np.where(refused, np.inf, counts)
        if self.share == "equal":
            L = water_level(d, self.q * cap)
            return np.full(len(d), max(int(np.floor(L)), 1)) if np.isfinite(L) else None
        w = np.maximum(self.base, 0.01 * self.q * cap / len(d))
        lam = weighted_level(d, w, self.q * cap)
        return np.maximum(np.floor(w * lam), 1) if np.isfinite(lam) else None

    def _update_base(self, t, obs):
        if self.share != "weighted" or t <= self.active_until or obs["count"] / obs["capacity"] >= self.rho_q:
            return
        c = np.bincount(self.port[obs["fids"]], minlength=len(self.base)).astype(float)
        self.base_n += 1
        a = max(1.0 - np.exp(-1.0 / self.tau_s), 1.0 / self.base_n)
        self.base += a * (c - self.base)

    def _inner_poll(self, t, obs):
        if self.inner is None:
            return None, None
        enforcing = t <= self.active_until
        if self.mode == "full" or not enforcing:
            return self.inner.on_poll(t, obs)
        if self.mode == "gated":
            return None, None
        # scoped: the inner defense only sees entries of ports above the fair level.
        ports = self.port[obs["fids"]]
        counts = np.bincount(ports, minlength=len(self.quota)).astype(float)
        lvl = self._level(counts, self.refused, obs["capacity"])
        if lvl is None:
            return None, None
        sel = np.flatnonzero(counts[ports] > lvl[ports])
        if len(sel) == 0:
            return None, None
        sub = dict(obs)
        for k in ("fids", "pkts", "bytes", "install_t", "X", "dms"):
            if k in obs:
                sub[k] = obs[k][sel]
        return self.inner.on_poll(t, sub)

    def on_poll(self, t, obs):
        cap, fids = obs["capacity"], obs["fids"]
        self._update_base(t, obs)
        if self.mode != "full" and obs["count"] / cap >= self.rho_q:
            self.active_until = t + self.hold_s
        dels, dems = self._inner_poll(t, obs)
        gone = np.zeros(len(fids), bool)
        for arr in (dels, dems):
            if arr is not None and len(arr):
                gone |= np.isin(fids, arr)
        keep = np.flatnonzero(~gone)
        ports = self.port[fids[keep]]
        counts = np.bincount(ports, minlength=len(self.quota)).astype(float)
        if obs["count"] / cap >= self.rho_q:
            self.active_until = t + self.hold_s
        refused, self.refused = self.refused, np.zeros_like(self.refused)
        self.used = counts.copy()
        if t > self.active_until or len(keep) == 0:
            self.quota[:] = np.inf
            return dels, dems
        lvl = self._level(counts, refused, cap)
        if lvl is None:
            self.quota[:] = np.inf
            return dels, dems
        self.quota[:] = lvl
        over = np.flatnonzero(counts > lvl)
        if len(over) == 0:
            return dels, dems
        trim = []
        for p in over:
            sel = keep[ports == p]
            s = self._scores(obs, sel)
            trim.append(fids[sel[np.argsort(-s, kind="stable")[:len(sel) - int(lvl[p])]]])
        trim = np.concatenate(trim)
        self.used[over] = lvl[over]
        dels = trim if dels is None else np.concatenate([np.asarray(dels), trim])
        return dels, dems


def _grow(obj, fids, fills):
    """Extend obj's per-flow arrays (name: fill value) to cover the flow ids in fids. The testbed numbers
    flows up to 2^20; allocating every slot at reset took about 24 MB per switch for arrays that only the
    flows seen so far use."""
    need = int(fids.max()) + 1 if len(fids) else 0
    a0 = getattr(obj, next(iter(fills)))
    if need <= len(a0):
        return
    n = max(need, 2 * len(a0))
    for k, fill in fills.items():
        a = getattr(obj, k)
        b = np.full(n, fill, a.dtype)
        b[:len(a)] = a
        setattr(obj, k, b)


class EvictBlock(Defense):
    """Detect, evict, block (loftbench.evictblock, where the rule and its selection are
    documented). Every poll while the table is >= rho full, or a released host is on probation:
    evict every entry scoring >= tau; block a host whose evictions in the last window_s are
    >= n_min and >= f_min x the median host's (an outlier among the hosts on the switch) for
    block_s x 2^(k-1) at its k-th block (at most MAX_BLOCK_S), deleting its entries; after
    release, probation for 2 window_s. Run inside PortGuard (mode "full") as in the paper."""
    needs_features = True
    MAX_BLOCK_S = 240.0

    def __init__(self, model, tau, feature_idx=None, name="evictblock", rho=0.5, h_crit=0.90,
                 target=0.80, window_s=10.0, n_min=20, f_min=0.5, block_s=30.0, exempt=(),
                 m0=1.0, frac_min=0.0, score_changed_only=False, vol_x=None, vol_k=3.0,
                 vol_rho=0.9, permanent=False):
        self.model, self.tau, self.feature_idx, self.name = model, tau, feature_idx, name
        self.rho, self.h_crit, self.target = rho, h_crit, target
        self.window_s, self.n_min, self.f_min, self.block_s = window_s, n_min, f_min, block_s
        # v4-lite (docs/v4lite_plan.md): floor m0 on the median host's evictions, and a minimum
        # fraction of the host's own held entries that were evicted in the window. The defaults
        # (1, 0) are the v3 rule.
        self.m0, self.frac_min = m0, frac_min
        # v4-lite step 4: re-score only entries whose counters (or install time) changed since
        # their last scoring; the others keep their score (results/v4lite/cache.md: 99.965 % of
        # eviction decisions unchanged on the testbed recordings, 35 % less scoring time).
        self.score_changed_only = score_changed_only
        # v5 volume block (docs/v5_plan.md, section 3): at a poll with the table >= vol_rho full,
        # a host holding more than vol_x entries and >= vol_k x the median host's is blocked,
        # whatever the detector says. vol_x is calibrated per switch on its own benign traffic.
        self.vol_x, self.vol_k, self.vol_rho = vol_x, vol_k, vol_rho
        # v6 (docs/v6_plan.md): a blocked host is never released.
        self.permanent = permanent
        self.exempt = list(exempt)           # ports never blocked (the testbed's unknown sources)
        self.admit_filter = self._admit
        # model None: no detector (the FEVER-without-ML ablation); nothing is evicted by score,
        # so only the volume block acts, and an enclosing PortGuard trims by packet rate.
        self.needs_features = model is not None

    def reset(self, ctx):
        self.port = ctx["flow_port"]
        n_ports = int(ctx.get("n_ports") or int(self.port.max()) + 1)
        self.blocked_until = np.full(n_ports, -np.inf)
        self.probation_until = np.full(n_ports, -np.inf)
        self.hist = []                       # (t, evicted per port, flagged fraction per port)
        self.blocks = []                     # (t, port)
        self.n_blocks = np.zeros(n_ports, int)
        self.share_max = np.zeros(n_ports)   # diagnostics: highest windowed share per host
        self.ev_max = np.zeros(n_ports)      # diagnostics: most evictions in a window per host
        self.seen = np.zeros(n_ports, bool)  # hosts that have held an entry
        nf = min(len(self.port), 1024)       # grown by _grow as flows appear
        self._pk, self._by = np.full(nf, -1, np.int64), np.full(nf, -1, np.int64)
        self._it, self._sc = np.full(nf, np.nan), np.zeros(nf)

    def _admit(self, fids, now):
        return self.blocked_until[self.port[fids]] <= now

    def on_poll(self, t, obs):
        cap, n, fids = obs["capacity"], obs["count"], obs["fids"]
        n_ports = len(self.blocked_until)
        released = (self.blocked_until <= t) & (self.blocked_until > t - obs.get("dt", 1.0) - 1e-9)
        self.probation_until[released] = t + 2 * self.window_s
        if n == 0 or (n / cap < self.rho and not (self.probation_until > t).any()):
            self.hist.append((t, np.zeros(n_ports), np.zeros(n_ports)))
            return None, None
        if self.model is None:
            s = np.zeros(len(fids))
        elif self.score_changed_only and "pkts" in obs:
            X = obs["X"] if self.feature_idx is None else obs["X"][:, self.feature_idx]
            pk, by, it = (np.asarray(obs[k]) for k in ("pkts", "bytes", "install_t"))
            _grow(self, fids, {"_pk": -1, "_by": -1, "_it": np.nan, "_sc": 0.0})
            ch = (self._pk[fids] != pk) | (self._by[fids] != by) | ~(self._it[fids] == it)
            if ch.any():
                self._sc[fids[ch]] = self.model.predict_proba(X[ch])
                self._pk[fids[ch]], self._by[fids[ch]], self._it[fids[ch]] = pk[ch], by[ch], it[ch]
            s = self._sc[fids]
        else:
            X = obs["X"] if self.feature_idx is None else obs["X"][:, self.feature_idx]
            s = self.model.predict_proba(X)
        flag = s >= self.tau
        if n / cap < self.rho:               # below pressure: act on probation hosts only
            flag &= self.probation_until[self.port[fids]] > t
        p = self.port[fids]
        ev = np.bincount(p[flag], minlength=n_ports).astype(float)
        held = np.bincount(p, minlength=n_ports).astype(float)
        self.seen |= held > 0
        self.hist.append((t, ev, held))
        self.hist = [h for h in self.hist if h[0] > t - self.window_s]
        ev_w = np.sum([h[1] for h in self.hist], axis=0)
        held_w = np.sum([h[2] for h in self.hist], axis=0)
        med = float(np.median(ev_w[self.seen])) if self.seen.any() else 0.0
        share = ev_w / max(med, self.m0)     # evictions relative to the median host (floored)
        self.share_max = np.maximum(self.share_max, np.where(ev_w >= self.n_min, share, 0.0))
        self.ev_max = np.maximum(self.ev_max, ev_w)
        new_block = (ev_w >= self.n_min) & (share >= self.f_min) & (self.blocked_until <= t)
        if self.frac_min > 0:
            new_block &= ev_w / np.maximum(held_w, 1.0) >= self.frac_min
        ev_block = new_block.copy()
        if self.vol_x is not None and n / cap >= self.vol_rho:
            hh = held[held > 0]
            med_h = float(np.median(hh)) if len(hh) else 0.0
            new_block |= (held > self.vol_x) & (held >= self.vol_k * max(med_h, 1.0)) & (self.blocked_until <= t)
        new_block[self.exempt] = False
        new_block = self._allow_block(t, new_block, ev_block)
        for q in np.flatnonzero(new_block):
            self.n_blocks[q] += 1
            self.blocked_until[q] = np.inf if self.permanent else \
                t + min(self.block_s * 2 ** (self.n_blocks[q] - 1), self.MAX_BLOCK_S)
            self.blocks.append((t, int(q)))
        gone = flag | (self.blocked_until[p] > t)
        return fids[gone], None

    def _allow_block(self, t, new_block, ev_block):
        """Hosts that may be blocked at this poll, of those a block rule selected."""
        return new_block


class KeepAliveBlock(EvictBlock):
    """FEVER-K (docs/keepalive_prereg.md, section 4): EvictBlock, but either block rule may block
    host h only if K_h >= KA_MIN and K_h >= KA_K x max(median host's K, KA_M0), where K_h is the
    number of h's flows refreshed (a packet KA_GAP[0] to KA_GAP[1] s after the flow's previous
    packet) at least KA_REFRESHES times in the last KA_WINDOW s, with at most KA_PKTS packets per
    refresh on average. A flow is its controller id (5-tuple on this switch), so it keeps its
    history across evictions. A packet is seen as an entry installed since the last poll (the
    Packet-In, at its install time; the switch counts that packet) or a rise of the entry's
    counter (at the poll). A host a rule selects but the condition stops is in crowd mode for
    CROWD_S s, renewed while a rule keeps selecting it: at each poll its entries whose counters
    did not change for 2 polls are deleted, and these deletions are not evictions (e_h)."""
    KA_GAP = (2.0, 10.0)
    KA_WINDOW = 30.0
    KA_REFRESHES = 2
    KA_PKTS = 4
    KA_MIN = 100
    KA_K = 3.0
    KA_M0 = 10.0
    CROWD_S = 30.0
    CROWD_IDLE = 1.9          # 2 polls without a counter change (1 s polls)

    def reset(self, ctx):
        super().reset(ctx)
        nf = min(len(self.port), 1024)       # grown by _grow as flows appear
        self.ka_pk = np.full(nf, -1, np.int64)
        self.ka_it = np.full(nf, np.nan)
        self.ka_last = np.full(nf, -np.inf)       # time of the flow's last packet seen
        self.ka_ev = []                           # (t, fids, packets, refresh) per poll
        self.ka = np.zeros(len(self.blocked_until), int)
        self.crowd_until = np.full(len(self.blocked_until), -np.inf)
        self.crowd_events = []                    # (t, port, K_h, rule)

    def _keepalive(self, t, fids, pk, it):
        _grow(self, fids, {"ka_pk": -1, "ka_it": np.nan, "ka_last": -np.inf})
        new = ~(self.ka_it[fids] == it)
        d = np.where(new, pk, pk - self.ka_pk[fids])
        hit = new | (d > 0)
        tt = np.where(new, it, t)[hit]
        f = fids[hit]
        n_p = np.maximum(d[hit], 1)
        gap = tt - self.ka_last[f]
        ref = (gap >= self.KA_GAP[0]) & (gap < self.KA_GAP[1])
        self.ka_last[f] = np.maximum(self.ka_last[f], tt)
        self.ka_pk[fids], self.ka_it[fids] = pk, it
        self.ka_ev.append((t, f, n_p, ref))
        self.ka_ev = [e for e in self.ka_ev if e[0] > t - self.KA_WINDOW]
        ef = np.concatenate([e[1] for e in self.ka_ev])
        if not len(ef):
            self.ka[:] = 0
            return
        u, inv = np.unique(ef, return_inverse=True)
        nr = np.bincount(inv, np.concatenate([e[3] for e in self.ka_ev]).astype(float))
        npk = np.bincount(inv, np.concatenate([e[2] for e in self.ka_ev]).astype(float))
        alive = u[(nr >= self.KA_REFRESHES) & (npk <= self.KA_PKTS * nr)]
        self.ka = np.bincount(self.port[alive], minlength=len(self.blocked_until))

    def _allow_block(self, t, new_block, ev_block):
        hosts = self.seen.copy()
        hosts[self.exempt] = False
        med = float(np.median(self.ka[hosts])) if hosts.any() else 0.0
        ok = (self.ka >= self.KA_MIN) & (self.ka >= self.KA_K * max(med, self.KA_M0))
        for q in np.flatnonzero(new_block & ~ok):
            self.crowd_until[q] = t + self.CROWD_S
            self.crowd_events.append((t, int(q), int(self.ka[q]), "eviction" if ev_block[q] else "volume"))
        return new_block & ok

    def on_poll(self, t, obs):
        fids = obs["fids"]
        if len(fids):
            self._keepalive(t, fids, np.asarray(obs["pkts"]), np.asarray(obs["install_t"], float))
        dels, dems = super().on_poll(t, obs)
        crowd = self.crowd_until > t
        if crowd.any() and len(fids):
            m = crowd[self.port[fids]] & (t - self.ka_last[fids] >= self.CROWD_IDLE)
            m &= self.blocked_until[self.port[fids]] <= t
            if m.any():
                dels = fids[m] if dels is None else np.union1d(np.asarray(dels), fids[m])
        return dels, dems


class FloodGuard(Defense):

    """Per-port new-flow rate cap against high-rate floods (wraps another defense).

    Every ingress port's rate of new-flow requests (table misses that reach the controller)
    is averaged over polls without table pressure (time constant tau_s). Once occupancy
    reaches rho_f, enforcement stays on for hold_s seconds after the last such poll; while it
    is on, each port may install at most cap = max(r_min, mult x its calm rate) new entries
    per second (token bucket, burst of one second), and flows over the cap get no entry and
    have their packets dropped at the controller (an OpenFlow meter on the port's table-miss
    rule would do the same in the switch). With purge on, entries of ports that hit their cap
    in the last interval are deleted if they matched at most one packet and are at least
    purge_age seconds old: a flood's one-packet entries, which would otherwise hold the table
    for a full idle timeout. Low-rate attacks stay within the cap and are left to the inner
    defense.
    """

    def __init__(self, inner=None, mult=5.0, r_min=50.0, rho_f=0.7, hold_s=30.0, tau_s=60.0,
                 purge=True, purge_age=1.0, warmup=10, name="floodguard"):
        self.inner, self.mult, self.r_min, self.rho_f = inner, mult, r_min, rho_f
        self.hold_s, self.tau_s, self.purge, self.purge_age = hold_s, tau_s, purge, purge_age
        self.warmup, self.name = warmup, name
        self.needs_features = bool(inner is not None and inner.needs_features)
        self._inner_admit = getattr(inner, "admit_filter", None)
        self.admit_filter = self._admit
        self.evict_on_full = getattr(inner, "evict_on_full", None)

    def reset(self, ctx):
        if self.inner is not None:
            self.inner.reset(ctx)
        self.port = ctx["flow_port"]
        if self.port is None:
            raise ValueError("FloodGuard needs traffic.flow_port (see ports.assign_ports)")
        n = int(self.port.max()) + 1
        self.base = np.zeros(n)
        self.base_n = 0
        self.arrivals = np.zeros(n)          # new-flow requests since the last poll
        self.tokens = np.full(n, np.inf)
        self.cap = np.full(n, np.inf)
        self.hit = np.zeros(n, bool)         # port exceeded its cap since the last poll
        self.last = 0.0
        self.active_until = -np.inf

    def admit_timeouts(self, fids, now, default):
        if self.inner is not None:
            return self.inner.admit_timeouts(fids, now, default)
        return np.full(len(fids), default)

    def _admit(self, fids, now):
        ok = np.ones(len(fids), bool)
        if self._inner_admit is not None:
            ok &= self._inner_admit(fids, now)
        p = self.port[fids]
        np.add.at(self.arrivals, p, 1)
        if now > self.active_until:
            self.last = now
            return ok
        self.tokens = np.minimum(self.tokens + self.cap * (now - self.last), self.cap)
        self.last = now
        order = np.argsort(p, kind="stable")
        ps = p[order]
        start = np.r_[0, np.flatnonzero(np.diff(ps)) + 1]
        rank = np.arange(len(ps)) - np.repeat(start, np.diff(np.r_[start, len(ps)]))
        okc = np.empty(len(fids), bool)
        okc[order] = rank < np.floor(self.tokens[ps])
        okc |= ~ok                           # refused by the inner defense: no token used
        self.hit[np.unique(p[~okc])] = True
        np.add.at(self.tokens, p[okc & ok], -1)
        return ok & okc

    def on_poll(self, t, obs):
        cap = obs["capacity"]
        pressure = obs["count"] / cap >= self.rho_f
        rate = self.arrivals.copy()          # per poll interval (1 s)
        self.arrivals[:] = 0
        if not pressure and t > self.active_until:
            self.base_n += 1
            a = max(1.0 - np.exp(-1.0 / self.tau_s), 1.0 / self.base_n)
            self.base += a * (rate - self.base)
        if pressure and self.base_n >= self.warmup:
            if t > self.active_until:
                self.cap = np.maximum(self.r_min, self.mult * self.base)
                self.tokens = self.cap.copy()
            self.active_until = t + self.hold_s
        hit, self.hit = self.hit, np.zeros_like(self.hit)
        dels, dems = (self.inner.on_poll(t, obs) if self.inner is not None else (None, None))
        if self.purge and t <= self.active_until and hit.any():
            fids = obs["fids"]
            m = (hit[self.port[fids]] & (obs["pkts"] <= 1)
                 & (t - obs["install_t"] >= self.purge_age))
            if m.any():
                extra = fids[m]
                dels = extra if dels is None else np.concatenate([np.asarray(dels), extra])
        if t > self.active_until:
            self.cap[:] = np.inf
            self.tokens[:] = np.inf
        return dels, dems
