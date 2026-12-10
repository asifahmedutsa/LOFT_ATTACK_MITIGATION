"""FEVER's secure aggregation trainer with lower communication and many controllers (10 December 2026).

The same histogram gradient-boosting trainer as fl/secagg_xgb.py (FEVER's settings: binary logistic
loss, 300 trees, depth 6, eta 0.1, lambda 1, min_child_weight 1, 256 bins), changed in five ways:

- Masking (Bonawitz et al., CCS 2017): pairwise masks from X25519 pair keys, agreed once per training.
  Each controller masks only with its neighbours: all others when n is small, otherwise k = 2 ceil(log2 n)
  neighbours on a circulant graph over a random permutation drawn from a public seed (the sparse graph
  idea of Bell et al., CCS 2020).
- Dropouts: at the start, each controller splits its X25519 secret key into Shamir shares (threshold
  floor(k/2) + 1, over the prime 2^521 - 1) and gives one share to each neighbour, encrypted with
  ChaCha20-Poly1305 under their pair key. When a controller drops out, the survivors send the aggregator
  their shares of its key; the aggregator rebuilds the key, removes its pair masks from the sum, and
  everyone leaves it out from then on. The tree being built restarts without its rows. Honest-but-curious
  aggregator: there is no self mask (Bonawitz's double masking), so an aggregator that lied about a
  dropout could unmask that controller.
- Histogram subtraction: below the root only the child with the smaller hessian sum of each split sends
  its histograms; the aggregator gets the sibling as parent minus child in the ring.
- Used bins only: every feature sends its own number of bins (fixed by the shared cuts), not 256.
- Split-only replies: the aggregator chooses the splits and leaf values and returns only those.

Options (environment): FSA_N controllers (3 or a multiple of 3: each of C1-C3 split into equal random
parts), FSA_REGIONS regional aggregators between the controllers and the top aggregator (masks span all
controllers, so regional sums stay masked), FSA_QBITS b (gradients and hessians rounded stochastically to
b bits, sums sent modulo 2^32; 0 = fixed point 2^40 modulo 2^64), FSA_DROP name@message (that controller
leaves before sending the given message), FSA_INIT model (add FSA_TREES trees to an existing model),
FSA_SUB and FSA_USED (0 turns subtraction or used bins off), FSA_GRAPH full (all pairs at any n).

    PYTHONPATH=. ~/.venvs/loft/bin/python fl/fever_secagg.py NAME    # <FSA_OUT>/NAME.json, NAME_log.json
"""
import hashlib
import json
import math
import multiprocessing as mp
import os
import pickle
import secrets
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from secagg_xgb import CELLS, GRID, RT_EPS, cells, cuts_from_counts, predict_margin  # noqa: E402

DATA = os.environ.get("FSA_DATA", "results/tbfl/fl_data")
OUT = os.environ.get("FSA_OUT", "results/fevsa")
N = int(os.environ.get("FSA_N", "3"))
REGIONS = int(os.environ.get("FSA_REGIONS", "0"))
QBITS = int(os.environ.get("FSA_QBITS", "0"))
TREES = int(os.environ.get("FSA_TREES", "300"))
DROP = os.environ.get("FSA_DROP", "")
INIT = os.environ.get("FSA_INIT", "")
SUB = os.environ.get("FSA_SUB", "1") == "1"
USED = os.environ.get("FSA_USED", "1") == "1"
GRAPH = os.environ.get("FSA_GRAPH", "auto")
SEED = int(os.environ.get("FSA_SEED", "0"))
PARAMS = dict(eta=0.1, max_depth=6, reg_lambda=1.0, min_child_weight=1.0, max_bin=256)
AUTH = b"fever-secagg"
SCALE = 2.0 ** 40
PRIME = 2 ** 521 - 1
D = len(GRID)
# quantization scales: gradients in [-1, 1], hessians in [0, 0.25] for the logistic loss
SG = float(2 ** (QBITS - 1) - 1) if QBITS else 0.0
SH = float(2 ** QBITS - 1) / 0.25 if QBITS else 0.0
TREE_DT = np.uint32 if QBITS else np.uint64


def names(n):
    if n == 3:
        return ["C1", "C2", "C3"]
    return [f"C{c}.{j + 1}" for c in (1, 2, 3) for j in range(n // 3)]


def split_data(n):
    """Each of C1-C3 split into n/3 equal parts by a random permutation of its rows (seed 0)."""
    if n == 3:
        return {c: f"{DATA}/{c}.npz" for c in names(3)}
    d = f"{OUT}/data_n{n}"
    os.makedirs(d, exist_ok=True)
    k = n // 3
    paths = {}
    for c in (1, 2, 3):
        parts = [f"{d}/C{c}.{j + 1}.npz" for j in range(k)]
        if not all(os.path.exists(p) for p in parts):
            z = np.load(f"{DATA}/C{c}.npz")
            idx = np.random.default_rng(0).permutation(len(z["y"]))
            for p, ix in zip(parts, np.array_split(idx, k)):
                np.savez(p, X=z["X"][np.sort(ix)], y=z["y"][np.sort(ix)])
        paths.update({f"C{c}.{j + 1}": p for j, p in enumerate(parts)})
    return paths


def graph(n):
    """Neighbours of each controller: all others, or a circulant graph of even degree k over a random
    permutation (public seed)."""
    k = 2 * math.ceil(math.log2(n)) if n > 1 else 0
    if GRAPH == "full" or k >= n - 1:
        return [sorted(set(range(n)) - {i}) for i in range(n)]
    perm = np.random.default_rng(12345).permutation(n)
    where = np.argsort(perm)
    nb = []
    for i in range(n):
        p = where[i]
        nb.append(sorted({int(perm[(p + s) % n]) for s in range(-k // 2, k // 2 + 1) if s}))
    return nb


# ---- fixed point, keys and masks ----

def encode(a):
    return np.round(np.asarray(a, np.float64) * SCALE).astype(np.int64).view(np.uint64)


def decode(u):
    return np.asarray(u, np.uint64).view(np.int64).astype(np.float64) / SCALE


def prg(key, msg, n, dt):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms
    nonce = (0).to_bytes(4, "little") + int(msg).to_bytes(12, "little")
    enc = Cipher(algorithms.ChaCha20(key, nonce), mode=None).encryptor()
    return np.frombuffer(enc.update(bytes(np.dtype(dt).itemsize * n)), dt)


def kdf(shared, info):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF
    return HKDF(hashes.SHA256(), 32, salt=None, info=info).derive(shared)


def pair_keys(sk, pub):
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PublicKey
    shared = sk.exchange(X25519PublicKey.from_public_bytes(pub))
    return kdf(shared, b"fever-secagg pair"), kdf(shared, b"fever-secagg share")


def raw(sk):
    from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat
    return sk.private_bytes(Encoding.Raw, PrivateFormat.Raw, NoEncryption())


def shamir_split(secret, xs, t):
    coef = [secret] + [secrets.randbelow(PRIME) for _ in range(t - 1)]
    return {x: sum(c * pow(x, e, PRIME) for e, c in enumerate(coef)) % PRIME for x in xs}


def shamir_join(points):
    s = 0
    for xi, yi in points:
        num = den = 1
        for xj, _ in points:
            if xj != xi:
                num = num * (-xj) % PRIME
                den = den * (xi - xj) % PRIME
        s = (s + yi * num * pow(den, -1, PRIME)) % PRIME
    return s


def mask_vec(u, keys, rank, msg):
    out = u.copy()
    for j, k in keys.items():
        m = prg(k, msg, len(u), u.dtype)
        out = out + m if rank < j else out - m
    return out


# ---- messages (every message is a pickled object; bytes counted on both ends) ----

class Link:
    def __init__(self, conn):
        self.c, self.sent, self.recv = conn, 0, 0

    def send(self, obj):
        b = pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL)
        self.c.send_bytes(b)
        self.sent += len(b)

    def get(self):
        b = self.c.recv_bytes()
        self.recv += len(b)
        return pickle.loads(b)


# ---- controller ----

def controller(name, rank, path, address, q):
    from multiprocessing.connection import Client
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    z = np.load(path)
    X, y = z["X"], z["y"].astype(np.float64)
    n = len(y)
    up = Link(Client(address, authkey=AUTH))
    sk = X25519PrivateKey.generate()
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    pub = sk.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    up.send(("HELLO", rank, pub))
    setup = up.get()                                    # publics, neighbours, threshold
    pubs, nbrs, t = setup["publics"], setup["nbrs"][rank], setup["t"]
    keys, skeys = {}, {}
    for j in nbrs:
        keys[j], skeys[j] = pair_keys(sk, pubs[j])
    secret = int.from_bytes(raw(sk), "big")
    shares = shamir_split(secret, [j + 1 for j in nbrs], t)
    ct = {j: ChaCha20Poly1305(skeys[j]).encrypt(bytes(12), shares[j + 1].to_bytes(66, "big"), bytes([rank % 256]))
          for j in nbrs}
    up.send(("SHARES", rank, ct))
    got = up.get()["shares"]                            # owner -> ciphertext of my share of its key
    held = {o: int.from_bytes(ChaCha20Poly1305(skeys[o]).decrypt(bytes(12), c, bytes([o % 256])), "big")
            for o, c in got.items()}
    drop_at = int(DROP.split("@")[1]) if DROP and DROP.split("@")[0] == name else None
    rng = np.random.default_rng([SEED, rank])
    st = dict(msg=0, mask_s=0.0, rounds=0)

    def agg(v):
        """Send one masked vector; answer recovery requests; return the aggregator's reply."""
        if drop_at is not None and st["msg"] >= drop_at:
            os._exit(0)                                 # this controller leaves before sending
        t0 = time.time()
        u = mask_vec(v, keys, rank, st["msg"])
        st["mask_s"] += time.time() - t0
        up.send(("V", u.dtype.str, u.tobytes()))
        st["msg"] += 1
        st["rounds"] += 1
        while True:
            r = up.get()
            if "recover" in r:                          # shares of the dropped controllers' keys
                up.send(("REC", rank, {d: held[d] for d in r["recover"] if d in held}))
                st["rounds"] += 1
                continue
            for d in r.get("drop", []):
                keys.pop(d, None)
            return r

    t0 = time.time()
    C = cells(X)
    counts = np.stack([np.bincount(C[:, j], minlength=CELLS) for j in range(D)])
    r = agg(encode(counts.ravel()))
    bounds = [np.asarray(b, np.int16) for b in r["bounds"]]
    nbin = [len(b) + 1 for b in bounds] if USED else [PARAMS["max_bin"]] * D
    off = np.concatenate([[0], np.cumsum(nbin)[:-1]]).astype(np.int64)
    L = int(sum(nbin))
    bins = np.stack([np.searchsorted(bounds[j], C[:, j], side="right") for j in range(D)], 1)
    base_idx = off[None, :] + bins
    r = agg(encode(np.array([y.sum(), float(n)])))
    margin = (predict_margin(json.load(open(INIT)), X) if INIT else np.full(n, r["base_margin"]))
    trees = 0
    while trees < TREES:
        p = 1.0 / (1.0 + np.exp(-margin))
        g, h = p - y, np.maximum(p * (1 - p), 1e-16)
        if QBITS:
            g = np.floor(g * SG + rng.random(n))
            h = np.floor(h * SH + rng.random(n))
        add = np.zeros(n)
        pos = np.zeros(n, np.int64)                     # each row's index among the active nodes, -1 when done
        send = np.array([0])                            # active nodes that send histograms
        A, restart = 1, False
        for depth in range(PARAMS["max_depth"]):
            sidx = np.full(A, -1, np.int64)
            sidx[send] = np.arange(len(send))
            rr = pos >= 0
            rr[rr] = sidx[pos[rr]] >= 0
            S = len(send)
            idx = (base_idx[rr] + (sidx[pos[rr]] * 2 * L)[:, None]).ravel()
            vec = np.bincount(idx, np.repeat(g[rr], D), minlength=S * 2 * L)
            vec += np.bincount(idx + L, np.repeat(h[rr], D), minlength=S * 2 * L)
            if QBITS:
                u = np.rint(vec).astype(np.int64).astype(np.uint32)
            else:
                u = encode(vec)
            r = agg(u)
            if r.get("restart"):
                restart = True
                break
            new_pos = np.full(n, -1, np.int64)
            nxt, small = 0, []
            for a, dec in enumerate(r["level"]):
                rows = pos == a
                if dec[0] == "L":
                    add[rows] = dec[1]
                    continue
                _, f, cb, small_left, wl, wr = dec
                go_left = rows & (C[:, f] < cb)
                go_right = rows & ~go_left
                if wl is not None:                      # children are leaves at the last depth
                    add[go_left], add[go_right] = wl, wr
                    continue
                new_pos[go_left], new_pos[go_right] = nxt, nxt + 1
                small.append(nxt if small_left else nxt + 1)
                nxt += 2
            if not nxt:
                break
            A, pos = nxt, new_pos
            send = np.array(small) if SUB else np.arange(nxt)
        if restart:                                     # a controller dropped: rebuild this tree
            continue
        margin += add
        trees += 1
    up.send(("END", rank))
    up.get()
    q.put(dict(client=name, rank=rank, rows=int(n), seconds=round(time.time() - t0, 1),
               mask_seconds=round(st["mask_s"], 2), data_messages=st["msg"], rounds=st["rounds"],
               sent=up.sent, received=up.recv, neighbours=len(nbrs)))


# ---- regional aggregator: sums its controllers' masked vectors, relays everything else ----

def region(rid, listener, members, top_address, q):
    from multiprocessing.connection import Client
    up = Link(Client(top_address, authkey=AUTH))
    up.send(("REGION", rid))
    kids, live = [], {}
    for _ in members:
        lk = Link(listener.accept())
        kids.append(lk)
        m = lk.get()                                    # HELLO, forwarded one by one
        live[m[1]] = lk
        up.send(("C", {m[1]: m}, []))
    while True:
        r = up.get()
        if "bye" in r:
            for lk in live.values():
                lk.send(r)
            break
        for i, lk in list(live.items()):
            if "to" in r:
                if i in r["to"]:
                    lk.send(r["to"][i])
            else:
                lk.send(r)
        msgs, missing = {}, []
        for i, lk in list(live.items()):
            try:
                msgs[i] = lk.get()
            except (EOFError, OSError):
                missing.append(i)
                del live[i]
        vs = [m for m in msgs.values() if m[0] == "V"]
        if vs:
            dt = np.dtype(vs[0][1])
            tot = np.zeros(len(vs[0][2]) // dt.itemsize, dt)
            for m in vs:
                tot = tot + np.frombuffer(m[2], dt)
            up.send(("V", dt.str, tot.tobytes(), missing))
        else:
            up.send(("C", msgs, missing))
    q.put(dict(client=f"region{rid}", received_from_controllers=sum(lk.recv for lk in kids),
               sent_to_controllers=sum(lk.sent for lk in kids), sent_up=up.sent, received_from_top=up.recv))


# ---- top aggregator ----

class Children:
    """The top aggregator's view: controllers directly, or regional aggregators that pre-sum."""

    def __init__(self, listener, n, regions, members):
        self.links, self.n, self.regions, self.hello = [], n, regions, {}
        if regions:
            by = {}
            for _ in range(regions):
                lk = Link(listener.accept())
                by[lk.get()[1]] = lk                    # REGION id
            self.links = [by[r] for r in range(regions)]
            for lk, mem in zip(self.links, members):
                for _ in mem:
                    self.hello.update(lk.get()[1])
        else:
            self.ctrl = {}
            for _ in range(n):
                lk = Link(listener.accept())
                m = lk.get()
                self.ctrl[m[1]] = lk
                self.hello[m[1]] = m
        self.live = set(range(n))

    def reply(self, obj, per=None):
        """Send obj to every live controller, or per[i] to controller i."""
        if self.regions:
            for lk in self.links:
                lk.send({"to": per} if per is not None else obj)
        else:
            for i in sorted(self.live):
                self.ctrl[i].send(per[i] if per is not None else obj)

    def gather(self):
        """One message from every live controller: ('V', summed vector, newly missing) or ('C', dict, missing)."""
        if self.regions:
            parts = [lk.get() for lk in self.links]
            missing = sorted(i for p in parts for i in p[-1])
            if parts[0][0] == "V":
                dt = np.dtype(parts[0][1])
                tot = np.zeros(len(parts[0][2]) // dt.itemsize, dt)
                for p in parts:
                    tot = tot + np.frombuffer(p[2], dt)
                out = ("V", tot, missing)
            else:
                d = {}
                for p in parts:
                    d.update(p[1])
                out = ("C", d, missing)
        else:
            msgs, missing = {}, []
            for i in sorted(self.live):
                try:
                    msgs[i] = self.ctrl[i].get()
                except (EOFError, OSError):
                    missing.append(i)
            vs = [m for m in msgs.values() if m[0] == "V"]
            if vs:
                dt = np.dtype(vs[0][1])
                tot = np.zeros(len(vs[0][2]) // dt.itemsize, dt)
                for m in vs:
                    tot = tot + np.frombuffer(m[2], dt)
                out = ("V", tot, missing)
            else:
                out = ("C", msgs, missing)
        self.live -= set(out[2])
        return out

    def bytes(self):
        ls = self.links if self.regions else list(self.ctrl.values())
        return sum(lk.recv for lk in ls), sum(lk.sent for lk in ls)


def aggregator(listener, n, members, out, q):
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    ch = Children(listener, n, REGIONS, members)
    hello = ch.hello
    pubs = [hello[i][2] for i in range(n)]
    nbrs = graph(n)
    k = max(len(x) for x in nbrs)
    t = k // 2 + 1
    ch.reply(dict(publics=pubs, nbrs=nbrs, t=t))
    _, sh, _ = ch.gather()                             # every controller's encrypted shares, routed
    per = {i: {"shares": {}} for i in range(n)}
    for o, m in sh.items():
        for j, c in m[2].items():
            per[j]["shares"][o] = c
    ch.reply(None, per)

    st = dict(msg=0, rounds=2, recover_s=0.0, drops=[], checks=[])
    dropped = set()

    def gather_vec():
        """One masked sum; rebuilds the keys of controllers that dropped and removes their masks."""
        _, tot, missing = ch.gather()
        st["rounds"] += 1
        msg = st["msg"]
        st["msg"] += 1
        new = [d for d in missing if d not in dropped]
        if not new:
            return tot, []
        t0 = time.time()
        ch.reply({"recover": new})
        _, rec, _ = ch.gather()
        st["rounds"] += 1
        for d in new:
            pts = [(i + 1, m[2][d]) for i, m in rec.items() if d in m[2]]
            if len(pts) < t:
                raise RuntimeError(f"controller {d}: {len(pts)} shares, threshold {t}")
            skd = X25519PrivateKey.from_private_bytes(shamir_join(pts[:t]).to_bytes(32, "big"))
            for s in nbrs[d]:
                if s in dropped or s in new:
                    continue
                m = prg(pair_keys(skd, pubs[s])[0], msg, len(tot), tot.dtype)
                tot = tot - m if s < d else tot + m     # remove the mask s added for the pair (s, d)
        dropped.update(new)
        for d in new:
            for s in nbrs[d]:
                if d in nbrs[s]:
                    nbrs[s].remove(d)
        st["recover_s"] += time.time() - t0
        st["drops"].append(dict(controllers=new, message=msg))
        return tot, new

    counts, drop = gather_vec()
    total = np.rint(decode(counts)).astype(np.int64).reshape(D, CELLS)
    bounds = cuts_from_counts(total, PARAMS["max_bin"])
    ch.reply({"bounds": [b.tolist() for b in bounds], "drop": drop})
    nbin = [len(b) + 1 for b in bounds] if USED else [PARAMS["max_bin"]] * D
    off = np.concatenate([[0], np.cumsum(nbin)[:-1]]).astype(np.int64)
    L = int(sum(nbin))
    fpos = np.repeat(np.arange(D), nbin)               # compact position -> feature, bin
    bpos = np.concatenate([np.arange(b) for b in nbin])
    nb = np.array([len(b) for b in bounds])
    sb, drop = gather_vec()
    sy, sn = decode(sb)
    p0 = sy / sn
    base = float(np.log(p0 / (1 - p0)))
    ch.reply({"base_margin": base, "drop": drop})
    init = json.load(open(INIT)) if INIT else None
    lam, mcw, eta, B = PARAMS["reg_lambda"], PARAMS["min_child_weight"], PARAMS["eta"], PARAMS["max_bin"]

    def leaf(G, H):
        return 0.0 if H < mcw else float(-G / (H + lam) * eta)

    def to_float(u):
        return u.view(np.int32).astype(np.float64) if QBITS else decode(u)

    trees = []
    while len(trees) < TREES:
        T = dict(feature=[-1], cell=[0], threshold=[0.0], left=[-1], right=[-1], value=[0.0])
        level = [0]                                     # tree node ids
        send = [0]                                      # ids that send histograms
        sib = {}                                        # id that does not send -> (parent id, sibling id)
        hist = {}                                       # id -> ring vector of length 2L
        restart = False
        for depth in range(PARAMS["max_depth"]):
            S, drop = gather_vec()
            if drop:
                # the unmasked sum must be a real histogram: equal G and H totals over every feature's bins
                V = to_float(S).reshape(len(send), 2, L)
                tot = np.add.reduceat(V, off, axis=2)
                spread = np.abs(tot - tot[:, :, :1]).max() / max(np.abs(tot).max(), 1.0)
                st["checks"].append(dict(message=st["msg"] - 1, relative_spread=float(spread)))
                ch.reply({"restart": True, "drop": drop})
                restart = True
                break
            prev = hist
            hist = {}
            for a, node in enumerate(send):
                hist[node] = S[a * 2 * L:(a + 1) * 2 * L]
            for node in level:
                if node not in hist:
                    par, s = sib[node]
                    hist[node] = prev[par] - hist[s]
            A = len(level)
            Hm = np.stack([to_float(hist[nd]) for nd in level])        # (A, 2L)
            Gs = np.zeros((A, D, B))
            Hs = np.zeros((A, D, B))
            Gs[:, fpos, bpos] = Hm[:, :L]
            Hs[:, fpos, bpos] = Hm[:, L:]
            if QBITS:
                Gs, Hs = Gs / SG, Hs / SH
            G_t, H_t = Gs[:, 0].sum(1), Hs[:, 0].sum(1)
            GL, HL = np.cumsum(Gs, 2)[:, :, :-1], np.cumsum(Hs, 2)[:, :, :-1]
            GR, HR = G_t[:, None, None] - GL, H_t[:, None, None] - HL
            gain = GL ** 2 / (HL + lam) + GR ** 2 / (HR + lam) - (G_t ** 2 / (H_t + lam))[:, None, None]
            ok = (HL >= mcw) & (HR >= mcw) & (np.arange(B - 1)[None, None, :] < nb[None, :, None])
            gain = np.where(ok, gain, -np.inf).reshape(A, -1)
            best = gain.argmax(1)
            split = gain[np.arange(A), best] > RT_EPS
            dec, nxt, nsend, nsib = [], [], [], {}
            last = depth + 1 == PARAMS["max_depth"]
            for a, node in enumerate(level):
                if not split[a]:
                    w = leaf(G_t[a], H_t[a])
                    T["value"][node] = w
                    dec.append(("L", w))
                    continue
                f, bi = divmod(int(best[a]), B - 1)
                cb = int(bounds[f][bi])
                lo, wd = GRID[f][0], (GRID[f][1] - GRID[f][0]) / CELLS
                kids = []
                for _ in (0, 1):
                    kids.append(len(T["feature"]))
                    for kk, v in (("feature", -1), ("cell", 0), ("threshold", 0.0), ("left", -1), ("right", -1),
                                  ("value", 0.0)):
                        T[kk].append(v)
                T["feature"][node], T["cell"][node], T["threshold"][node] = f, cb, lo + cb * wd
                T["left"][node], T["right"][node] = kids
                gl, hl = GL[a, f, bi], HL[a, f, bi]
                gr, hr = G_t[a] - gl, H_t[a] - hl
                small_left = bool(hl <= hr)
                if last:
                    wl, wr = leaf(gl, hl), leaf(gr, hr)
                    T["value"][kids[0]], T["value"][kids[1]] = wl, wr
                    dec.append(("S", f, cb, small_left, wl, wr))
                    continue
                dec.append(("S", f, cb, small_left, None, None))
                nxt += kids
                sm, bg = (kids[0], kids[1]) if small_left else (kids[1], kids[0])
                if SUB:
                    nsend.append(sm)
                    nsib[bg] = (node, sm)
                else:
                    nsend += kids
            ch.reply({"level": dec})
            if not nxt:
                break
            level, send, sib = nxt, nsend, nsib
        if not restart:
            trees.append(T)
    _, ends, _ = ch.gather()
    ch.reply({"bye": True})
    bm = init["base_margin"] if init else base
    model = dict(params=PARAMS, grid=GRID, cells=CELLS, base_score=float(1 / (1 + np.exp(-bm))), base_margin=bm,
                 trees=(init["trees"] if init else []) + trees)
    json.dump(model, open(out, "w"))
    rin, rout = ch.bytes()
    q.put(dict(client="aggregator", received=rin, sent=rout, data_messages=st["msg"], rounds=st["rounds"],
               recover_seconds=round(st["recover_s"], 3), drops=st["drops"], recovery_checks=st["checks"], dropped=sorted(dropped),
               graph_degree=k, threshold=t, vector_values=L))


def main(name):
    from multiprocessing.connection import Listener
    os.makedirs(OUT, exist_ok=True)
    paths = split_data(N)
    nm = names(N)
    ctx = mp.get_context("fork")
    q = ctx.Queue()
    top = Listener(("127.0.0.1", 0), authkey=AUTH, backlog=128)
    out = f"{OUT}/{name}.json"
    t0 = time.time()
    members = [list(range(N))] if not REGIONS else [list(range(r, N, REGIONS)) for r in range(REGIONS)]
    procs = [ctx.Process(target=aggregator, args=(top, N, members, out, q))]
    addr = {}
    if REGIONS:
        for r, mem in enumerate(members):
            ls = Listener(("127.0.0.1", 0), authkey=AUTH, backlog=128)
            procs.append(ctx.Process(target=region, args=(r, ls, mem, top.address, q)))
            for i in mem:
                addr[i] = ls.address
    else:
        addr = {i: top.address for i in range(N)}
    procs[0].start()
    for p in procs[1:]:
        p.start()
        time.sleep(0.2)
    cs = [ctx.Process(target=controller, args=(nm[i], i, paths[nm[i]], addr[i], q)) for i in range(N)]
    for p in cs:
        p.start()
    for p in cs + procs:
        p.join()
    secs = time.time() - t0
    info = []
    while not q.empty():
        info.append(q.get())
    m = json.load(open(out))
    ctrl = [r for r in info if r["client"].startswith("C")]
    log = dict(name=name, controllers=N, regions=REGIONS, qbits=QBITS, subtraction=SUB, used_bins=USED,
               graph=GRAPH, drop=DROP, init=INIT, trees=len(m["trees"]), seconds=round(secs, 1),
               model_sha256=hashlib.sha256(json.dumps(m["trees"]).encode()).hexdigest(),
               max_controller_sent=max(r["sent"] for r in ctrl),
               max_controller_received=max(r["received"] for r in ctrl),
               max_mask_seconds=max(r["mask_seconds"] for r in ctrl),
               parties=sorted(info, key=lambda r: (r["client"][0] != "a", r["client"])),
               exit_codes=[p.exitcode for p in cs + procs])
    json.dump(log, open(f"{OUT}/{name}_log.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in log.items() if k != "parties"}, indent=1))
    return all(c == 0 for c in log["exit_codes"])


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1] if len(sys.argv) > 1 else "fevsa") else 1)
