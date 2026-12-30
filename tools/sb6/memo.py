"""Disk cache of slow pure functions (build/cache/memo): the key is the arguments and the source of the function's module, so
an edit of either one computes the result again. The build's output never depends on it (delete the folder at will)."""
import functools
import hashlib
import os
import pickle
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FOLDER = os.path.join(ROOT, "build", "cache", "memo")


def _feed(h, x):
    """Feeds x to hash h by value (pickle's bytes also depend on which objects are shared)."""
    if hasattr(x, "tobytes") and hasattr(x, "dtype"):
        h.update(f"A{x.dtype}{x.shape}".encode() + x.tobytes())
    elif isinstance(x, (list, tuple)):
        h.update(b"L%d" % len(x))
        for v in x:
            _feed(h, v)
    elif isinstance(x, dict):
        h.update(b"D%d" % len(x))
        for k, v in x.items():
            _feed(h, k)
            _feed(h, v)
    elif isinstance(x, (set, frozenset)):
        h.update(b"S%d" % len(x))
        for v in sorted(x):
            _feed(h, v)
    elif x is None or isinstance(x, (int, float, str, bytes, bool)):
        h.update(repr(x).encode())
    else:
        raise TypeError(f"memo: {type(x)} in the arguments")
    h.update(b";")


def disk(*modules):
    """Decorator: `modules` = names of the other modules whose code the result depends on."""
    def wrap(fn):
        source = hashlib.sha1()
        for m in (fn.__module__, *modules):
            with open(sys.modules[m].__file__, "rb") as fh:
                source.update(fh.read())

        @functools.wraps(fn)
        def run(*args):
            h = source.copy()
            _feed(h, [fn.__name__, list(args)])
            path = os.path.join(FOLDER, h.hexdigest() + ".pkl")
            if os.path.exists(path):
                with open(path, "rb") as fh:
                    return pickle.load(fh)
            out = fn(*args)
            os.makedirs(FOLDER, exist_ok=True)
            tmp = f"{path}.{os.getpid()}"
            with open(tmp, "wb") as fh:
                pickle.dump(out, fh)
            os.replace(tmp, path)
            return out
        return run
    return wrap
