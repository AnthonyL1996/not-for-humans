"""The ledger: what every paid call may cost is written to disk before the call, and settled after it."""
import contextlib
import json
import os
import pathlib

from sandbox import Trouble


class Ledger:
    """An append-only file. A reservation that was never settled counts in full."""

    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.entries = []
        if not self.path.exists():
            return
        text = self.path.read_text()
        whole, _, torn = text.rpartition("\n")
        try:
            self.entries = [json.loads(line) for line in whole.splitlines()]
            for e in self.entries:
                if e["event"] not in ("reserve", "settle") or not e["call"] or not 0 <= float(e["usd"]) < float("inf"):
                    raise ValueError(e)
        except (ValueError, KeyError, TypeError):
            raise Trouble(f"{self.path} is damaged, so the money spent is unknown. Repair it before you go on.") from None
        if torn:  # written while the power went; a call only starts after its line is safe
            with open(self.path, "r+") as f:
                f.truncate(len(whole.encode()) + (1 if whole else 0))

    def add(self, event, call, usd):
        entry = {"event": event, "call": call, "usd": round(usd, 6)}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a") as f:
            f.write(json.dumps(entry) + "\n")
            f.flush()
            os.fsync(f.fileno())
        folder = os.open(self.path.parent, os.O_RDONLY)
        try:
            os.fsync(folder)
        finally:
            os.close(folder)
        self.entries.append(entry)

    def _last(self):
        out = {}
        for e in self.entries:
            out[e["call"]] = e
        return out

    def open(self):
        return sum(e["usd"] for e in self._last().values() if e["event"] == "reserve")

    def spent(self, prefix=""):
        """Settled and reserved money, for all calls or those whose name begins with `prefix`."""
        return sum(e["usd"] for name, e in self._last().items() if name.startswith(prefix))

    @contextlib.contextmanager
    def call(self, name, usd):
        n = sum(e["event"] == "reserve" for e in self.entries)
        call = Call(self, f"{name}#{n}")
        self.add("reserve", call.name, usd)
        yield call  # an exception leaves the reservation open: it counts in full


class Call:
    def __init__(self, ledger, name):
        self.ledger, self.name = ledger, name

    def charge(self, usd):
        self.ledger.add("settle", self.name, usd)
