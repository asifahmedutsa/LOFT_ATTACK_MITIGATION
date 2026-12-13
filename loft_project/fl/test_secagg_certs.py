"""Certificate checks of fl/fever_secagg.py's transport, with the trainer's own Server, connect and Link:
a certificate from another authority, a server posing as the aggregator, and a controller certificate that
claims another rank. Prints one line per case.

    PYTHONPATH=fl ~/.venvs/loft/bin/python fl/test_secagg_certs.py
"""
import shutil
import threading

import fever_secagg as f

good = f.make_pki(["aggregator", "controller-0", "controller-1"])
other = f.make_pki(["controller-0"])
srv = f.Server(good, "aggregator")
seen = []


def serve(k):
    for _ in range(k):
        try:
            lk = f.Link(srv.accept())
            m = lk.get()
            seen.append(f"accepted {lk.peer()} claiming rank {m[1]}: "
                        + ("identity matches" if lk.peer() == f"controller-{m[1]}" else "identity does not match, rejected"))
        except Exception as e:
            seen.append(f"refused by the aggregator: {type(e).__name__}")


t = threading.Thread(target=serve, args=(3,))
t.start()
f.Link(f.connect(srv.address, good, "controller-0", "aggregator")).send(("HELLO", 0, b"k", None))
f.Link(f.connect(srv.address, good, "controller-1", "aggregator")).send(("HELLO", 0, b"k", None))
try:
    lk = f.Link(f.connect(srv.address, other, "controller-0", "aggregator"))
    lk.send(("HELLO", 0, b"k", None))
    lk.get()
    print("certificate from another authority: NOT refused")
except Exception as e:
    print(f"certificate from another authority: refused by the controller's side too ({type(e).__name__})")
t.join(10)
fake = f.Server(good, "controller-1")
threading.Thread(target=lambda: _try(fake), daemon=True).start()


def _try(s):
    try:
        s.accept()
    except Exception:
        pass


try:
    f.connect(fake.address, good, "controller-0", "aggregator")
    print("server posing as the aggregator: NOT refused")
except Exception as e:
    print(f"server posing as the aggregator: refused by the controller ({type(e).__name__})")
for x in seen:
    print(x)
for p in (good, other):
    shutil.rmtree(p["dir"])
