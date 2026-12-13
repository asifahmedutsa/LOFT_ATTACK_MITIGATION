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

Hardened protocol (FSA_HARDEN=1, 11 December 2026), for an aggregator that may deviate from the protocol:

- Signed keys: every controller holds a long-term Ed25519 key whose public half all controllers know
  (installed at setup, not sent by the aggregator) and signs its X25519 public key; a controller stops if a
  neighbour's key does not verify. Each controller computes the neighbour graph itself from the public seed.
- No mask material is ever revealed: when a controller drops out, the message is discarded and the
  current phase (bin counts, base score or tree) is repeated by the others, masking with fresh message
  numbers. The aggregator therefore never rebuilds a key and cannot unmask any earlier message of the
  dropped controller (in the default protocol it can). Bonawitz's self masks only guard the revealed
  pair keys, so they are not needed here. There are no Shamir shares.
- Consistency check: every reply carries the list of live controllers; each controller signs a hash chain
  of all replies it received and goes on only when every live controller signed the same chain (Bonawitz
  et al.'s consistency round, applied to every reply). This stops an aggregator that sends different split
  decisions or live lists to different controllers (Pasquini et al., CCS 2022). A controller also stops
  when fewer than a majority of controllers stay live or the live controllers' graph is not connected,
  since a sum over a small group would be revealed. Any failure stops training (fail closed).
- FSA_ATTACK isolate@M, inconsistent@M or keyswap makes the aggregator deviate (tests); with FSA_HARDEN=0
  the same attacks show what the default protocol gives away.

Simple protocol (FSA_SIMPLE=1, 13 December 2026), for trusted controllers and an aggregator that follows
the protocol but may look at what it receives: no key shares and no signatures. When a controller drops out,
the aggregator closes its connection (a late message is never read) and the others send the current message
again without it, removing their masks with it; the aggregator stops if the live controllers' graph is no
longer connected, since each part's sum would then be revealed. FSA_GRAPH=ring masks each controller with
its two neighbours on the circle (the same as all pairs for 3 controllers). With 8-bit gradients the sums
are 32 bits unless the total row count could overflow them (more than 2^31 / 255 rows), then 64 bits
(FSA_WIDE=1 forces 64 bits).

Transport (12 December 2026): every link runs over TLS 1.3 with certificates on both sides, issued by one
certificate authority for the training (here created by main in a private temporary directory; in a
deployment each party creates its own key and the operators certify it). The receiving side checks that
the certificate names the party the message claims to come from (controller-i, region-r, aggregator).
Messages use a fixed format, a JSON header with raw byte blocks, so a received message is only ever
data; Python's pickle is not used. Key shares (default protocol) are encrypted with the sender's rank as
the nonce, so the two directions of a pair never reuse a nonce under the same key.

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
import secrets
import shutil
import socket
import ssl
import sys
import tempfile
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
HARDEN = os.environ.get("FSA_HARDEN", "0") == "1"
SIMPLE = os.environ.get("FSA_SIMPLE", "0") == "1" and not HARDEN
WIDE = os.environ.get("FSA_WIDE", "0") == "1"
NOMASK = os.environ.get("FSA_NOMASK", "0") == "1"          # test control only: masks off
AUDIT = os.environ.get("FSA_AUDIT", "")                     # test only: save what the aggregator receives
AUDIT_MSGS = 4                                               # data messages saved (counts, base, first levels)
ATTACK = os.environ.get("FSA_ATTACK", "")
ATTACK_KIND, ATTACK_AT = (ATTACK.split("@") + ["2"])[:2] if ATTACK else ("", "-1")
ATTACK_AT = int(ATTACK_AT)
T_MIN = N // 2 + 1                                       # fewest live controllers a sum may cover
PARAMS = dict(eta=0.1, max_depth=6, reg_lambda=1.0, min_child_weight=1.0, max_bin=256)
SCALE = 2.0 ** 40
PRIME = 2 ** 521 - 1
D = len(GRID)
# quantization scales: gradients in [-1, 1], hessians in [0, 0.25] for the logistic loss
SG = float(2 ** (QBITS - 1) - 1) if QBITS else 0.0
SH = float(2 ** QBITS - 1) / 0.25 if QBITS else 0.0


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
    k = 2 if GRAPH == "ring" else 2 * math.ceil(math.log2(n)) if n > 1 else 0
    if GRAPH == "full" or k >= n - 1:
        return [sorted(set(range(n)) - {i}) for i in range(n)]
    perm = np.random.default_rng(12345).permutation(n)
    where = np.argsort(perm)
    nb = []
    for i in range(n):
        p = where[i]
        nb.append(sorted({int(perm[(p + s) % n]) for s in range(-k // 2, k // 2 + 1) if s}))
    return nb


def safe(live, nbrs):
    """A sum over the live controllers reveals nothing smaller: a majority is live and the graph of live
    neighbours is connected (otherwise each part's masks cancel on their own)."""
    live = set(live)
    if len(live) < T_MIN:
        return False
    seen, todo = set(), [min(live)]
    while todo:
        i = todo.pop()
        if i not in seen:
            seen.add(i)
            todo += [j for j in nbrs[i] if j in live]
    return seen == live


class Abort(Exception):
    pass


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


# ---- messages: a JSON header and raw byte blocks, never code; bytes counted on both ends ----

def pack(obj):
    """None, bool, int, float, str, bytes, tuple, list and dict (any of these keys) to bytes."""
    blobs = []

    def enc(o):
        if o is None or isinstance(o, (bool, int, float, str)):
            return o
        if isinstance(o, np.generic):
            return enc(o.item())
        if isinstance(o, (bytes, bytearray)):
            blobs.append(bytes(o))
            return {"$b": len(blobs) - 1}
        if isinstance(o, tuple):
            return {"$t": [enc(x) for x in o]}
        if isinstance(o, list):
            return [enc(x) for x in o]
        if isinstance(o, dict):
            if all(isinstance(k, str) and not k.startswith("$") for k in o):
                return {k: enc(v) for k, v in o.items()}
            return {"$d": [[enc(k), enc(v)] for k, v in o.items()]}
        raise TypeError(f"cannot send {type(o).__name__}")

    head = json.dumps({"m": enc(obj), "n": [len(b) for b in blobs]}, separators=(",", ":")).encode()
    return len(head).to_bytes(4, "big") + head + b"".join(blobs)


def unpack(b):
    hl = int.from_bytes(b[:4], "big")
    head = json.loads(b[4:4 + hl])
    lens = head["n"]
    if not all(isinstance(x, int) and x >= 0 for x in lens) or 4 + hl + sum(lens) != len(b):
        raise ValueError("block lengths do not match the message")
    blobs, p = [], 4 + hl
    for x in lens:
        blobs.append(b[p:p + x])
        p += x

    def dec(o):
        if isinstance(o, list):
            return [dec(x) for x in o]
        if isinstance(o, dict):
            if len(o) == 1 and next(iter(o)).startswith("$"):
                k, v = next(iter(o.items()))
                if k == "$b" and isinstance(v, int) and not isinstance(v, bool) and 0 <= v < len(blobs):
                    return blobs[v]
                if k == "$t" and isinstance(v, list):
                    return tuple(dec(x) for x in v)
                if k == "$d" and isinstance(v, list):
                    return {dec(a): dec(c) for a, c in v}
                raise ValueError(f"unknown tag {k}")
            if any(k.startswith("$") for k in o):
                raise ValueError("tag in a plain dict")
            return {k: dec(v) for k, v in o.items()}
        return o

    return dec(head["m"])


class Link:
    def __init__(self, conn):
        self.c, self.sent, self.recv = conn, 0, 0

    def send(self, obj):
        b = pack(obj)
        self.c.send_bytes(b)
        self.sent += len(b)

    def get(self):
        b = self.c.recv_bytes()
        self.recv += len(b)
        self.last = b
        try:
            return unpack(b)
        except (ValueError, TypeError, KeyError, IndexError) as e:
            raise Abort(f"malformed message ({e})")

    def peer(self):
        return self.c.peer()


# ---- transport: TLS 1.3, certificates on both sides ----

def make_pki(parties):
    """A certificate authority and a certificate for each party, in a private temporary directory."""
    import datetime
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import NameOID
    d = tempfile.mkdtemp(prefix="fevsa-pki-")
    now = datetime.datetime.now(datetime.timezone.utc)
    ca_key = ec.generate_private_key(ec.SECP256R1())
    ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "fever-training-ca")])
    ca = (x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name).public_key(ca_key.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now)
          .not_valid_after(now + datetime.timedelta(days=1))
          .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True).sign(ca_key, hashes.SHA256()))
    pki = {"ca": f"{d}/ca.pem", "dir": d}
    open(pki["ca"], "wb").write(ca.public_bytes(serialization.Encoding.PEM))
    for p in parties:
        key = ec.generate_private_key(ec.SECP256R1())
        cert = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, p)]))
                .issuer_name(ca_name).public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now).not_valid_after(now + datetime.timedelta(days=1))
                .add_extension(x509.SubjectAlternativeName([x509.DNSName(p)]), critical=False)
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .sign(ca_key, hashes.SHA256()))
        open(f"{d}/{p}.pem", "wb").write(cert.public_bytes(serialization.Encoding.PEM))
        fd = os.open(f"{d}/{p}.key", os.O_WRONLY | os.O_CREAT, 0o600)
        os.write(fd, key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                       serialization.NoEncryption()))
        os.close(fd)
        pki[p] = (f"{d}/{p}.pem", f"{d}/{p}.key")
    return pki


def tls_context(pki, me, server):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER if server else ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.load_verify_locations(pki["ca"])
    ctx.load_cert_chain(*pki[me])
    return ctx


class Conn:
    """One TLS connection carrying length-prefixed messages."""

    def __init__(self, sock):
        self.s = sock
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)   # replies are small; no Nagle wait

    def send_bytes(self, b):
        if len(b) < 1 << 20:                            # one TLS record for a small message
            self.s.sendall(len(b).to_bytes(8, "big") + b)
        else:
            self.s.sendall(len(b).to_bytes(8, "big"))
            self.s.sendall(b)

    def _read(self, n):
        buf = bytearray(n)
        view, got = memoryview(buf), 0
        while got < n:
            k = self.s.recv_into(view[got:], n - got)
            if not k:
                raise EOFError("connection closed")
            got += k
        return bytes(buf)

    def recv_bytes(self):
        return self._read(int.from_bytes(self._read(8), "big"))

    def peer(self):
        """The common name in the other side's certificate (verified against the training's authority)."""
        subject = self.s.getpeercert()["subject"]
        return next(v for rdn in subject for k, v in rdn if k == "commonName")


class Server:
    def __init__(self, pki, me, backlog=128):
        self.sock = socket.create_server(("127.0.0.1", 0), backlog=backlog)
        self.address, self.pki, self.me, self.ctx = self.sock.getsockname(), pki, me, None

    def accept(self):
        if self.ctx is None:                            # created in the process that accepts
            self.ctx = tls_context(self.pki, self.me, True)
        s, _ = self.sock.accept()
        return Conn(self.ctx.wrap_socket(s, server_side=True))


def connect(address, pki, me, server_name):
    s = socket.create_connection(address)
    return Conn(tls_context(pki, me, False).wrap_socket(s, server_hostname=server_name))


# ---- controller ----

def controller(name, rank, path, address, q, sign_sk=None, roster=None, pki=None, server_name="aggregator"):
    """roster: every controller's Ed25519 public key, installed at setup (used when HARDEN)."""
    try:
        _controller(name, rank, path, address, q, sign_sk, roster, pki, server_name)
    except Abort as e:
        q.put(dict(client=name, rank=rank, detected=str(e)))
        q.close()
        q.join_thread()
        os._exit(3)
    except (EOFError, OSError):
        q.put(dict(client=name, rank=rank, stopped="aggregator closed the connection"))
        q.close()
        q.join_thread()
        os._exit(4)


def _controller(name, rank, path, address, q, sign_sk, roster, pki, server_name):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    z = np.load(path)
    X, y = z["X"], z["y"].astype(np.float64)
    n = len(y)
    up = Link(connect(address, pki, f"controller-{rank}", server_name))
    sk = X25519PrivateKey.generate()
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    pub = sk.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)

    def verify(j, sig, data):
        try:
            Ed25519PublicKey.from_public_bytes(roster[j]).verify(sig, data)
            return True
        except (InvalidSignature, TypeError, ValueError):
            return False

    hello = b"fever-hello" + rank.to_bytes(4, "big") + pub
    up.send(("HELLO", rank, pub, sign_sk.sign(hello) if HARDEN else None))
    setup = up.get()                                    # publics, neighbours, threshold
    pubs = setup["publics"]
    if HARDEN:
        nbr_all = graph(N)                              # from the public seed, not from the aggregator
        nbrs = nbr_all[rank]
        for j in nbrs:
            if not verify(j, setup["sigs"][j], b"fever-hello" + j.to_bytes(4, "big") + pubs[j]):
                raise Abort(f"public key of controller {j} not signed by it")
    else:
        nbrs, t = setup["nbrs"][rank], setup["t"]
    keys, skeys = {}, {}
    for j in nbrs:
        keys[j], skeys[j] = pair_keys(sk, pubs[j])
    if not HARDEN and not SIMPLE:
        secret = int.from_bytes(raw(sk), "big")
        shares = shamir_split(secret, [j + 1 for j in nbrs], t)
        ct = {j: ChaCha20Poly1305(skeys[j]).encrypt(rank.to_bytes(12, "big"), shares[j + 1].to_bytes(66, "big"),
                                                    bytes([rank % 256])) for j in nbrs}
        up.send(("SHARES", rank, ct))
        got = up.get()["shares"]                        # owner -> ciphertext of my share of its key
        held = {o: int.from_bytes(ChaCha20Poly1305(skeys[o]).decrypt(o.to_bytes(12, "big"), c, bytes([o % 256])),
                                  "big")
                for o, c in got.items()}
    drop_at = int(DROP.split("@")[1]) if DROP and DROP.split("@")[0] == name else None
    rng = np.random.default_rng([SEED, rank])
    st = dict(msg=0, mask_s=0.0, rounds=0, replies=0, chain=hashlib.sha256(up.last).digest(), live=set(range(N)))

    def agg(v):
        """Send one masked vector; answer recovery requests (default protocol) or check that every live
        controller got the same reply (hardened); return the aggregator's reply."""
        if drop_at is not None and st["msg"] >= drop_at:
            os._exit(0)                                 # this controller leaves before sending
        t0 = time.time()
        u = v.copy() if NOMASK else mask_vec(v, keys, rank, st["msg"])
        st["mask_s"] += time.time() - t0
        up.send(("V", u.dtype.str, u.tobytes()))
        st["msg"] += 1
        st["rounds"] += 1
        while True:
            r = up.get()
            st.setdefault("reply_keys", set()).update(r)       # what a controller is ever told
            if HARDEN:
                st["chain"] = hashlib.sha256(st["chain"] + up.last).digest()
                st["replies"] += 1
                signed = st["replies"].to_bytes(8, "big") + st["chain"]
                up.send(("SIG", rank, sign_sk.sign(signed)))
                sigs = up.get()["sigs"]
                st["rounds"] += 1
                live = set(r["live"])
                if not live <= st["live"] or rank not in live:
                    raise Abort(f"reply {st['replies']}: live list adds controllers or leaves this one out")
                bad = [j for j in sorted(live) if j not in sigs or not verify(j, sigs[j], signed)]
                if bad:
                    raise Abort(f"reply {st['replies']}: controllers {bad} did not sign the same replies")
                if not safe(live, nbr_all):
                    raise Abort(f"reply {st['replies']}: {len(live)} live controllers, a sum would reveal too much")
                st["live"] = live
                for d in list(keys):
                    if d not in live:
                        keys.pop(d)
                return r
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
    while r.get("restart"):                             # hardened: a controller dropped, send again
        r = agg(encode(counts.ravel()))
    bounds = [np.asarray(b, np.int16) for b in r["bounds"]]
    nbin = [len(b) + 1 for b in bounds] if USED else [PARAMS["max_bin"]] * D
    off = np.concatenate([[0], np.cumsum(nbin)[:-1]]).astype(np.int64)
    L = int(sum(nbin))
    bins = np.stack([np.searchsorted(bounds[j], C[:, j], side="right") for j in range(D)], 1)
    base_idx = off[None, :] + bins
    r = agg(encode(np.array([y.sum(), float(n)])))
    while r.get("restart"):
        r = agg(encode(np.array([y.sum(), float(n)])))
    wide = bool(r.get("wide"))
    margin =(predict_margin(json.load(open(INIT)), X) if INIT else np.full(n, r["base_margin"]))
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
                u = np.rint(vec).astype(np.int64).astype(np.uint64 if wide else np.uint32)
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
               sent=up.sent, received=up.recv, neighbours=len(nbrs), checked_replies=st["replies"],
               reply_keys=sorted(st.get("reply_keys", ()))))


# ---- regional aggregator: sums its controllers' masked vectors, relays everything else ----

def region(rid, listener, members, top_address, q, pki):
    try:
        _region(rid, listener, members, top_address, q, pki)
    except (Abort, EOFError, OSError) as e:
        q.put(dict(client=f"region{rid}", aborted=str(e) or type(e).__name__))


def _region(rid, listener, members, top_address, q, pki):
    up = Link(connect(top_address, pki, f"region-{rid}", "aggregator"))
    up.send(("REGION", rid))
    kids, live = [], {}
    for _ in members:
        lk = Link(listener.accept())
        kids.append(lk)
        m = lk.get()                                    # HELLO, forwarded one by one
        if lk.peer() != f"controller-{m[1]}" or m[1] not in members:
            raise Abort(f"HELLO for controller {m[1]} from {lk.peer()}")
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
                rid = lk.get()[1]                       # REGION id
                if lk.peer() != f"region-{rid}":
                    raise Abort(f"REGION {rid} from {lk.peer()}")
                by[rid] = lk
            self.links = [by[r] for r in range(regions)]
            for lk, mem in zip(self.links, members):
                for _ in mem:
                    self.hello.update(lk.get()[1])
        else:
            self.ctrl = {}
            for _ in range(n):
                lk = Link(listener.accept())
                m = lk.get()
                if lk.peer() != f"controller-{m[1]}":
                    raise Abort(f"HELLO for controller {m[1]} from {lk.peer()}")
                self.ctrl[m[1]] = lk
                self.hello[m[1]] = m
        self.live = set(range(n))
        self.indiv = {}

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
            self.indiv = {}
            msgs, missing = {}, []
            for i in sorted(self.live):
                try:
                    msgs[i] = self.ctrl[i].get()
                except (EOFError, OSError):
                    missing.append(i)
                    try:
                        self.ctrl[i].c.s.close()       # a late message from it is never read
                    except OSError:
                        pass
            vs = [m for m in msgs.values() if m[0] == "V"]
            if vs:
                dt = np.dtype(vs[0][1])
                tot = np.zeros(len(vs[0][2]) // dt.itemsize, dt)
                for m in vs:
                    tot = tot + np.frombuffer(m[2], dt)
                # kept for the attack tests: what an aggregator holds besides the sum
                self.indiv = {i: np.frombuffer(m[2], dt) for i, m in msgs.items() if m[0] == "V"}
                out = ("V", tot, missing)
            else:
                out = ("C", msgs, missing)
        self.live -= set(out[2])
        return out

    def bytes(self):
        ls = self.links if self.regions else list(self.ctrl.values())
        return sum(lk.recv for lk in ls), sum(lk.sent for lk in ls)


def aggregator(listener, n, members, out, q):
    st = dict(msg=0, rounds=2, recover_s=0.0, drops=[], checks=[], attack={})
    try:
        _aggregator(listener, n, members, out, q, st)
    except (Abort, EOFError, OSError) as e:
        q.put(dict(client="aggregator", aborted=str(e) or type(e).__name__, data_messages=st["msg"],
                   rounds=st["rounds"], drops=st["drops"], attack=st["attack"]))


def _aggregator(listener, n, members, out, q, st):
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
    from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    ch = Children(listener, n, REGIONS, members)
    hello = ch.hello
    pubs = [hello[i][2] for i in range(n)]
    sigs = [hello[i][3] for i in range(n)]
    nbrs = graph(n)
    k = max(len(x) for x in nbrs)
    t = k // 2 + 1
    setup = dict(publics=pubs, sigs=sigs, nbrs=nbrs, t=t)
    if ATTACK_KIND == "keyswap":
        # man in the middle: controller 0 gets the attacker's key in place of every neighbour's, and its
        # neighbours get the attacker's key in place of controller 0's (the signatures stay the real ones)
        ska = X25519PrivateKey.generate()
        puba = ska.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
        per = {}
        for i in range(n):
            p = list(pubs)
            if i == 0:
                p = [puba if j in nbrs[0] else p[j] for j in range(n)]
            elif 0 in nbrs[i]:
                p[0] = puba
            per[i] = dict(setup, publics=p)
        ch.reply(None, per)
    else:
        ch.reply(setup)
    if not HARDEN and not SIMPLE:
        _, sh, _ = ch.gather()                         # every controller's encrypted shares, routed
        per = {i: {"shares": {}} for i in range(n)}
        for o, m in sh.items():
            for j, c in m[2].items():
                if ATTACK_KIND == "keyswap" and 0 in (o, j):
                    # re-encrypt under the key the receiver expects, so the swap goes unnoticed
                    a, b = (o, j)
                    k_in = pair_keys(ska, pubs[a])[1]
                    k_out = pair_keys(ska, pubs[b])[1]
                    nonce = o.to_bytes(12, "big")
                    c = ChaCha20Poly1305(k_out).encrypt(
                        nonce, ChaCha20Poly1305(k_in).decrypt(nonce, c, bytes([o % 256])), bytes([o % 256]))
                per[j]["shares"][o] = c
        ch.reply(None, per)
    dropped = set()

    def answer(obj):
        """Reply to every live controller; hardened: with the live list, then forward everyone's signature
        of the reply chain. FSA_ATTACK changes controller 0's reply after data message ATTACK_AT."""
        obj = dict(obj, live=sorted(ch.live)) if HARDEN else obj
        per = None
        if ATTACK_KIND in ("isolate", "inconsistent") and st["msg"] - 1 == ATTACK_AT:
            per = {i: obj for i in ch.live}
            others = sorted(ch.live - {0})
            if ATTACK_KIND == "isolate":
                # controller 0 is told that everyone else dropped and must send this level again
                per[0] = dict(obj, restart=True, live=[0]) if HARDEN else dict(obj, restart=True, drop=others)
                for i in others:
                    per[i] = dict(obj, restart=True) if HARDEN else dict(obj, restart=True, drop=[])
            else:
                # Pasquini et al.: at the first split node every controller but 0 is told to send all its rows
                # right, so the left child's summed histogram is controller 0's alone
                lv = list(obj["level"])
                a = next(i for i, d in enumerate(lv) if d[0] == "S")
                _, f, cb, small_left, wl, wr = lv[a]
                lv[a] = ("S", f, 0 if small_left else CELLS, small_left, wl, wr)
                for i in others:
                    per[i] = dict(obj, level=lv)
                st["attack"]["node"] = dict(index=a, feature=f, cell=cb, small_left=small_left)
            st["attack"]["sent_at_message"] = st["msg"] - 1
        ch.reply(obj, per)
        if HARDEN:
            _, sg, missing = ch.gather()
            st["rounds"] += 1
            if missing:
                raise Abort(f"controllers {missing} stopped during the consistency check")
            ch.reply({"sigs": {i: m[2] for i, m in sg.items()}})

    def truth_small_child(node):
        """Test only: controller 0's own histogram of the attacked node's smaller child, from its data file
        (tree 0, root), to compare with what the aggregator received."""
        z = np.load(split_data(N)[names(N)[0]])
        X0, y0 = z["X"], z["y"].astype(np.float64)
        C0 = cells(X0)
        bins = np.stack([np.searchsorted(bounds_box[0][j], C0[:, j], side="right") for j in range(D)], 1)
        p = 1.0 / (1.0 + np.exp(-np.full(len(y0), base_box[0])))
        g, h = p - y0, np.maximum(p * (1 - p), 1e-16)
        if QBITS:
            rng = np.random.default_rng([SEED, 0])
            g = np.floor(g * SG + rng.random(len(y0)))
            h = np.floor(h * SH + rng.random(len(y0)))
        rows = C0[:, node["feature"]] < node["cell"]
        rows = rows if node["small_left"] else ~rows
        idx = (off_box[0][None, :] + bins[rows]).ravel()
        L = L_box[0]
        return np.concatenate([np.bincount(idx, np.repeat(g[rows], D), minlength=L),
                               np.bincount(idx, np.repeat(h[rows], D), minlength=L)])

    def leak_check(tot):
        """After an attack: is controller 0's vector, alone or with the masks the attacker knows removed, its
        real data? Message 0 (bin counts): every feature's counts add up to the same row count. Later
        messages (histograms): equal G and H totals over every feature."""
        v = ch.indiv.get(0)
        st["attack"]["checked_message"] = st["msg"] - 1
        if ATTACK_KIND == "inconsistent":
            if v is None:
                st["attack"]["sum_received"] = False
                return
            got = to_float(tot[:2 * L_box[0]])
            want = truth_small_child(st["attack"]["node"])
            st["attack"].update(sum_received=True, max_difference=float(np.abs(got - want).max()),
                                recovered=bool(np.abs(got - want).max() < 1e-6 * max(np.abs(want).max(), 1.0)),
                                h_total_in_block=float(want[L_box[0]:L_box[0] + int(np.diff(off_box[0])[0])].sum()))
            return
        if v is None:
            st["attack"]["controller0_vector"] = "not received"
            return
        if ATTACK_KIND == "keyswap":
            km = pair_keys(ska, pubs[0])[0]
            for j in nbrs[0]:
                m = prg(km, st["msg"] - 1, len(v), v.dtype)
                v = v - m if 0 < j else v + m
        if st["msg"] - 1 == 0:
            tt = decode(v).reshape(D, CELLS).sum(1)[None, None, :]
        else:
            V = to_float(v).reshape(-1, 2, L_box[0])
            tt = np.add.reduceat(V, off_box[0], axis=2)
        spread = float(np.abs(tt - tt[:, :, :1]).max() / max(np.abs(tt).max(), 1.0))
        st["attack"].update(controller0_vector="received", relative_spread=spread, recovered=spread < 1e-9,
                            first_total=float(tt.ravel()[0]))

    L_box, off_box, bounds_box, base_box = [0], [None], [None], [0.0]

    def gather_vec():
        """One masked sum. Default protocol: rebuilds the keys of controllers that dropped and removes their
        masks. Hardened: returns the newly missing controllers; the caller discards the message."""
        _, tot, missing = ch.gather()
        st["rounds"] += 1
        msg = st["msg"]
        if AUDIT and st.get("audit_n", 0) < AUDIT_MSGS + 2:
            # everything the aggregator holds for this message: each controller's vector and the sum
            st["audit_n"] = st.get("audit_n", 0) + 1
            np.savez(f"{AUDIT}/msg{st['audit_n'] - 1:02d}.npz", message=msg, total=tot,
                     missing=np.array(missing, np.int64), ranks=np.array(sorted(ch.indiv), np.int64),
                     **{f"c{i}": v for i, v in ch.indiv.items()})
        st["msg"] += 1
        if ATTACK and "checked_message" not in st["attack"] and (
                st["attack"].get("sent_at_message") is not None or (ATTACK_KIND == "keyswap" and msg == ATTACK_AT)):
            leak_check(tot)
            if HARDEN or ATTACK_KIND != "inconsistent":
                raise Abort("attack test finished")
        new = [d for d in missing if d not in dropped]
        if SIMPLE:
            if new:
                dropped.update(new)
                st["drops"].append(dict(controllers=new, message=msg))
                if not safe(ch.live, nbrs) or len(ch.live) < 2:
                    raise Abort(f"live controllers {sorted(ch.live)} no longer connected")
            return tot, new
        if HARDEN:
            if new:
                if ATTACK:
                    raise Abort(f"controllers {new} stopped")
                dropped.update(new)
                st["drops"].append(dict(controllers=new, message=msg))
                if not safe(ch.live, nbrs):
                    raise Abort(f"only {len(ch.live)} controllers left")
            return tot, new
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
    while (HARDEN or SIMPLE) and drop:                 # the message is discarded and sent again
        answer({"restart": True, "drop": drop})
        counts, drop = gather_vec()
    total = np.rint(decode(counts)).astype(np.int64).reshape(D, CELLS)
    bounds = cuts_from_counts(total, PARAMS["max_bin"])
    answer({"bounds": [b.tolist() for b in bounds], "drop": drop})
    nbin = [len(b) + 1 for b in bounds] if USED else [PARAMS["max_bin"]] * D
    off = np.concatenate([[0], np.cumsum(nbin)[:-1]]).astype(np.int64)
    L = int(sum(nbin))
    L_box[0], off_box[0], bounds_box[0] = L, off, bounds
    fpos = np.repeat(np.arange(D), nbin)               # compact position -> feature, bin
    bpos = np.concatenate([np.arange(b) for b in nbin])
    nb = np.array([len(b) for b in bounds])
    sb, drop = gather_vec()
    while (HARDEN or SIMPLE) and drop:
        answer({"restart": True, "drop": drop})
        sb, drop = gather_vec()
    sy, sn = decode(sb)
    p0 = sy / sn
    base = float(np.log(p0 / (1 - p0)))
    base_box[0] = base
    wide = bool(QBITS) and (WIDE or sn * (2 ** QBITS - 1) >= 2 ** 31)   # 32-bit sums could overflow
    answer({"base_margin": base, "drop": drop, "wide": wide})
    init = json.load(open(INIT)) if INIT else None
    lam, mcw, eta, B = PARAMS["reg_lambda"], PARAMS["min_child_weight"], PARAMS["eta"], PARAMS["max_bin"]

    def leaf(G, H):
        return 0.0 if H < mcw else float(-G / (H + lam) * eta)

    def to_float(u):
        if QBITS:
            return u.view(np.int64 if u.dtype == np.uint64 else np.int32).astype(np.float64)
        return decode(u)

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
            if drop and (HARDEN or SIMPLE):             # discard this message and build the tree again
                answer({"restart": True, "drop": drop})
                restart = True
                break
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
            answer({"level": dec})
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
               graph_degree=k, threshold=t, vector_values=L, attack=st["attack"]))


def main(name):
    os.makedirs(OUT, exist_ok=True)
    paths = split_data(N)
    nm = names(N)
    ctx = mp.get_context("fork")
    q = ctx.Queue()
    pki = make_pki(["aggregator"] + [f"region-{r}" for r in range(REGIONS)] + [f"controller-{i}" for i in range(N)])
    top = Server(pki, "aggregator")
    out = f"{OUT}/{name}.json"
    if os.path.exists(out):
        os.remove(out)
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    signers = [Ed25519PrivateKey.generate() for _ in range(N)]    # each controller's long-term key
    roster = [s.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw) for s in signers]
    t0 = time.time()
    members = [list(range(N))] if not REGIONS else [list(range(r, N, REGIONS)) for r in range(REGIONS)]
    procs = [ctx.Process(target=aggregator, args=(top, N, members, out, q))]
    addr = {}
    if REGIONS:
        for r, mem in enumerate(members):
            ls = Server(pki, f"region-{r}")
            procs.append(ctx.Process(target=region, args=(r, ls, mem, top.address, q, pki)))
            for i in mem:
                addr[i] = (ls.address, f"region-{r}")
    else:
        addr = {i: (top.address, "aggregator") for i in range(N)}
    procs[0].start()
    for p in procs[1:]:
        p.start()
        time.sleep(0.2)
    cs = [ctx.Process(target=controller, args=(nm[i], i, paths[nm[i]], addr[i][0], q, signers[i], roster, pki,
                                               addr[i][1])) for i in range(N)]
    for p in cs:
        p.start()
    for p in cs + procs:
        p.join()
    secs = time.time() - t0
    shutil.rmtree(pki["dir"], ignore_errors=True)
    info = []
    while not q.empty():
        info.append(q.get())
    m = json.load(open(out)) if os.path.exists(out) else None
    ctrl = [r for r in info if r["client"].startswith("C") and "sent" in r]
    log = dict(name=name, controllers=N, regions=REGIONS, qbits=QBITS, subtraction=SUB, used_bins=USED,
               graph=GRAPH, drop=DROP, init=INIT, hardened=HARDEN, simple=SIMPLE, attack=ATTACK, transport="TLS 1.3, mutual",
               trees=len(m["trees"]) if m else 0, seconds=round(secs, 1),
               model_sha256=hashlib.sha256(json.dumps(m["trees"]).encode()).hexdigest() if m else None,
               max_controller_sent=max((r["sent"] for r in ctrl), default=None),
               max_controller_received=max((r["received"] for r in ctrl), default=None),
               max_mask_seconds=max((r["mask_seconds"] for r in ctrl), default=None),
               detections=sorted((r for r in info if "detected" in r), key=lambda r: r["rank"]),
               parties=sorted(info, key=lambda r: (r["client"][0] != "a", r["client"])),
               exit_codes=[p.exitcode for p in cs + procs])
    json.dump(log, open(f"{OUT}/{name}_log.json", "w"), indent=1)
    print(json.dumps({k: v for k, v in log.items() if k != "parties"}, indent=1))
    return bool(ATTACK) or all(c == 0 for c in log["exit_codes"])


if __name__ == "__main__":
    sys.exit(0 if main(sys.argv[1] if len(sys.argv) > 1 else "fevsa") else 1)
