"""A byte-oriented transition oracle. Each history edge carries two endpoints."""
from dataclasses import dataclass


def uint(n):
    return type(n) == int and 0 <= n <= 4294967295


@dataclass(frozen=True)
class Journal:
    now: bytes = b""
    clock: int = 0
    applied: tuple = ()
    pending: tuple = ()

    def disk(self):
        return dict(format=1, rev=self.clock, text=self.now.decode(),
                    undo=[old.decode() for old, _ in self.applied],
                    redo=[new.decode() for _, new in self.pending])

    @classmethod
    def recover(cls, disk):
        if disk is None:
            return cls()
        past = [s.encode() for s in disk["undo"]]
        now = disk["text"].encode()
        ahead = [s.encode() for s in disk["redo"]]
        return cls(now, disk["rev"], tuple(zip(past, past[1:] + [now])),
                   tuple(zip([now] + ahead, ahead)))

    def response(self, status):
        return dict(status=status, text=self.now.decode(), rev=self.clock,
                    undo=len(self.applied), redo=len(self.pending))

    def step(self, cmd):
        if type(cmd) != list or not cmd or type(cmd[0]) != str:
            return self, "COMMAND"
        op = cmd[0]
        if op in ("read", "checkpoint"):
            return self, "OK" if len(cmd) == 1 else "COMMAND"
        if op not in ("edit", "undo", "redo") or len(cmd) != (3 if op == "edit" else 2) or not uint(cmd[1]):
            return self, "COMMAND"
        if op == "edit":
            group = cmd[2]
            if type(group) != list or not 1 <= len(group) <= 8:
                return self, "COMMAND"
            for e in group:
                if type(e) != list or len(e) != 3 or not uint(e[0]) or not uint(e[1]) or type(e[2]) != str:
                    return self, "COMMAND"
        if cmd[1] != self.clock:
            return self, "STALE"
        rev = self.clock + 1
        if rev > 65535:
            return self, "LIMIT"
        if op == "undo":
            if not self.applied:
                return self, "NO_UNDO"
            edge = self.applied[-1]
            return Journal(edge[0], rev, self.applied[:-1], (edge,) + self.pending), "OK"
        if op == "redo":
            if not self.pending:
                return self, "NO_REDO"
            edge = self.pending[0]
            return Journal(edge[1], rev, self.applied + (edge,), self.pending[1:]), "OK"
        draft = self.now
        for left, right, value in group:
            if left > right or right > len(draft):
                return self, "RANGE"
            try:
                draft[:left].decode()
                draft[:right].decode()
            except UnicodeDecodeError:
                return self, "BOUNDARY"
            draft = draft[:left] + value.encode() + draft[right:]
            if len(draft) > 256:
                return self, "SIZE"
        if len(self.applied) == 32:
            return self, "LIMIT"
        return Journal(draft, rev, self.applied + ((self.now, draft),), ()), "OK"
