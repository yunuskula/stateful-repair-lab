"""Trusted v1 histories. A segment is a fresh process inheriting only the checkpoint."""
import json
import random
from dataclasses import dataclass
from oracle import Journal
from staging import ROOT

@dataclass
class Case:
    name: str
    suite: str
    segments: list
    initial: bytes | None = None

def add(rev, value):
    return ["edit", rev, [[0, 0, value]]]

READ = ["read"]
SAVE = ["checkpoint"]


def generated(seed):
    rng = random.Random(seed)
    model = Journal()
    result = []
    for _ in range(3):
        part = []
        for _ in range(18):
            base = model.clock
            offsets = [0]
            for char in model.now.decode():
                offsets.append(offsets[-1] + len(char.encode()))
            a, b = sorted(rng.choices(offsets, k=2))
            value = rng.choice(["", "a", "ç", "🪶", "\n", "loam", "\0"])
            op = rng.choice(["edit", "group", "undo", "redo", "stale", "invalid", "branch"])
            if op in {"edit", "branch"}:
                cmd = ["edit", base, [[a, b, value]]]
            elif op == "group":
                cmd = ["edit", base, [[a, b, value], [a, a, "芽"]]]
            elif op == "invalid":
                cmd = ["edit", base, [[a, b, value], [333, 333, "x"]]]
            elif op == "stale":
                cmd = add(base + 1, value)
            else:
                cmd = [op, base]
            part.append(cmd)
            model, _ = model.step(cmd)
        part.append(SAVE)
        result.append(part)
        model = Journal.recover(model.disk())
    result.append([READ, ["undo", model.clock], READ])
    return result


def cases(task):
    smoke = json.loads((ROOT/"tasks"/task/"smoke.json").read_text())
    result = [Case("public-smoke", "smoke", smoke)]
    # Each starter must pass the guards. Challenge histories can exercise several contracts.
    result.extend([
        Case("basic-round-trip", "p2p", [[add(0, "moss"), SAVE], [READ, ["undo", 1], ["redo", 2]]]),
        Case("syntax-and-range", "p2p", [[["edit", 0, []], ["redo", 0], ["undo", 0],
             add(9, "late"), ["edit", 0, [[1, 0, ""]]], ["unknown"], READ]]),
        Case("unsaved-session", "p2p", [[add(0, "ephemeral")], [READ]]),
        Case("revision-ceiling", "challenge", [[READ, add(65535, "x"), ["undo", 65535], SAVE], [READ]],
             b'{"format":1,"text":"","undo":[],"redo":[],"rev":65535}'),
        Case("partial-batches", "challenge", [[add(0, "é"),
             ["edit", 1, [[2, 2, "t"], [1, 1, "x"]]], SAVE], [READ, ["undo", 1]]]),
        Case("group-boundary", "challenge", [[["edit", 0, [[0, 0, "é"], [2, 2, "芽"]]],
             ["undo", 1], ["redo", 2], SAVE], [READ]]),
        Case("stale-revision-replay", "challenge", [[add(0, "a"), ["undo", 1], ["redo", 2],
             SAVE, add(3, "unsaved")], [add(1, "old"), ["undo", 1], add(3, "new"), READ]]),
        Case("snapshot-round-trip", "challenge", [[add(0, "a"), add(1, "b"), add(2, "c"),
             ["undo", 3], ["undo", 4], SAVE], [READ, ["redo", 5], SAVE], [["redo", 6], READ]]),
        Case("redo-history-suppression", "challenge", [[add(0, "a"), add(1, "b"), ["undo", 2],
             ["undo", 3], add(4, "fork"), ["redo", 5], SAVE], [READ]]),
        Case("rejected-fork", "challenge", [[add(0, "a"), ["undo", 1], ["edit", 2, [[3, 3, "x"]]],
             ["redo", 2], SAVE], [READ]]),
        Case("size-and-unicode", "challenge", [[add(0, "🌱" * 64),
             ["edit", 1, [[0, 0, "k"], [0, 1, ""]]], ["edit", 1, [[1, 4, ""]]], ["read", 4], SAVE], [READ]]),
        Case("duplicate-snapshots", "challenge", [[add(0, "x"), add(1, ""), ["undo", 2],
             SAVE], [["redo", 3], ["undo", 4], ["undo", 5], READ]]),
        Case("full-history", "challenge", [[*[add(n, "") for n in range(32)], add(32, "x"),
             ["undo", 32], add(33, "f"), SAVE], [READ]]),
    ])
    manifest = json.loads((ROOT/"tasks"/task/"manifest.json").read_text())
    return result + [Case("generated-" + str(s), "challenge", generated(s)) for s in manifest["seeds"]]
