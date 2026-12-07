"""Materialize the immutable subject and apply a restricted exact-context patch."""
import hashlib
import json
import os
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "845693104d9332febe2ea498e269991446dcab90"
TASKS = ("atomic", "branch", "reopen", "replay")
ALLOW = frozenset("src/" + n + ".rs" for n in ("main", "interface", "text", "history", "codec"))
IMAGE = "rust@sha256:bf7d87666c4da6eace19e06d21bc4859c6e2a5c97a21ac273b0e082112753cf0"


class PolicyError(ValueError):
    pass


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pairs(entries):
    result = {}
    for key, value in entries:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def regular(path):
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or getattr(s, "st_file_attributes", 0) & 1024:
        raise PolicyError("regular private file required")


def patch_bytes(tree, patch):
    if type(patch) != dict or set(patch) != {"version", "edits"} or type(patch["version"]) != int or patch["version"] != 1:
        raise PolicyError("patch format")
    edits = patch["edits"]
    if type(edits) != list or len(edits) > 32:
        raise PolicyError("edit count")
    result = dict(tree)
    for edit in edits:
        if type(edit) != dict or set(edit) != {"file", "before", "after"} or not all(type(x) == str for x in edit.values()):
            raise PolicyError("edit fields")
        name, before, after = (edit[k] for k in ("file", "before", "after"))
        if name not in ALLOW or not before or "\x00" in after:
            raise PolicyError("disallowed edit")
        src = result[name].decode("utf-8")
        if src.count(before) != 1:
            raise PolicyError("ambiguous or absent context")
        try:
            data = src.replace(before, after, 1).encode("utf-8")
        except UnicodeError as exc:
            raise PolicyError("invalid Unicode source") from exc
        if len(data) > 65536:
            raise PolicyError("source size")
        result[name] = data
    return result


def load_patch(path):
    regular(path)
    if path.stat().st_size > 1024 * 1024:
        raise PolicyError("patch size")
    try:
        return json.loads(path.read_bytes(), object_pairs_hook=pairs)
    except (ValueError, UnicodeError) as exc:
        raise PolicyError("invalid patch JSON") from exc


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def trusted_checkout():
    protected = ("author", "tasks", "subject", "verifier", "experiment", "ops")
    diff = git("status", "--porcelain", "--untracked-files=all", "--", *protected)
    if diff:
        raise RuntimeError("grading requires a clean trusted checkout")


def baseline():
    listing = git("ls-tree", "-r", "-z", BASE, "subject").split(b"\0")
    result = {}
    for row in filter(None, listing):
        header, name = row.split(b"\t", 1)
        mode, kind, obj = header.split()
        if (mode, kind) != (b"100644", b"blob"):
            raise RuntimeError("baseline file type")
        result[name.decode()[8:]] = git("cat-file", "blob", obj.decode())
    return result


def fingerprint(tree):
    return digest(json.dumps({k: digest(v) for k, v in tree.items()}, sort_keys=True).encode())


def control(task, kind):
    return ROOT / "author" / "controls" / task / (kind + ".json")


def starter(task, base):
    tree = patch_bytes(base, load_patch(control(task, "plant")))
    manifest = json.loads((ROOT / "tasks" / task / "manifest.json").read_text())
    if (manifest["baseline"], manifest["starter_sha256"], manifest["allow"]) != (BASE, fingerprint(tree), sorted(ALLOW)):
        raise RuntimeError("starter identity")
    return tree


def write_tree(tree, folder):
    folder.mkdir(parents=True, exist_ok=False)
    for name, data in tree.items():
        dest = folder / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)


def snapshot(folder, pristine):
    """Collect only known regular sources from a reviewed blind export."""
    data = {}
    for root, dirs, files in os.walk(folder, followlinks=False):
        for d in dirs[:]:
            item = Path(root) / d
            if item.is_symlink() or getattr(item.lstat(), "st_file_attributes", 0) & 1024:
                raise PolicyError("linked directory")
            if item.parent == folder and d in {".git", "target"}:
                dirs.remove(d)
        for f in files:
            item = Path(root) / f
            name = item.relative_to(folder).as_posix()
            regular(item)
            if name not in pristine or item.stat().st_size > max(len(pristine[name]), 65536):
                raise PolicyError("unexpected file or size")
            raw = item.read_bytes().replace(b"\r\n", b"\n")
            if name not in ALLOW and raw != pristine[name]:
                raise PolicyError("protected file changed")
            data[name] = raw
    if data.keys() != pristine.keys():
        raise PolicyError("missing file")
    return {"version": 1, "edits": [
        {"file": n, "before": pristine[n].decode(), "after": data[n].decode()}
        for n in sorted(ALLOW) if data[n] != pristine[n]
    ]}
