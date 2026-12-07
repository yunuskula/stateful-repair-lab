"""Read-only release scan of the index, worktree and all reachable Git objects."""
import bz2
import gzip
import hashlib
import io
import lzma
from pathlib import Path
import re
import subprocess
import tarfile
import zipfile
from staging import ROOT, git

CAP = 16 * 1024 * 1024
RULES = {
    "private key": rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----",
    "provider token": rb"(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{24,}|sk-(?:proj-)?[A-Za-z0-9_-]{32,}|AKIA[0-9A-Z]{16})",
    "credential assignment": rb"(?i)(?:password|secret|api[_-]?key|access[_-]?token)\s*[:=]\s*[\"'][^\s\"']{10,}",
    "home path": rb"(?:[A-Za-z]:[\\/]+(?:Users|Documents and Settings)[\\/]+[^\s/\\]+|/(?:home|Users)/[a-zA-Z0-9_.-]+/)",
    "email address": rb"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",
    "account metadata": rb"(?i)(?:account_id|session_token|organization_id|remote\.origin\.url)\s*[:=]\s*[\"'][^\s\"']+",
    "street address": rb"(?im)^\s*\d{1,5} [A-Z][a-z]+ (?:Street|Avenue|Boulevard|Road)\b",
}
ROLE = b"codex@authors.invalid"


def scan(data, name, depth=0):
    if len(data)>CAP or depth>3:
        raise ValueError("audit size or depth limit")
    findings=[]
    cleaned=data.replace(ROLE,b"[project role]")
    for rule, pattern in RULES.items():
        # Preserve the upstream copyright notice verbatim. Scope this exception to its exact bytes.
        if rule == "email address" and hashlib.sha256(data).hexdigest() == "54c29864ac2101fdcb7ca34bfa1a26773ef1a641b282fe0e9187755b92011f96":
            continue
        if re.search(pattern,cleaned) or re.search(pattern,name.encode()):
            findings.append((name,rule))
    def child(reader, entry):
        return scan(reader.read(CAP+1), name+"!"+entry,depth+1)
    if data.startswith(b"PK\x03\x04"):
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(f.file_size for f in z.infolist())>CAP:
                raise ValueError("archive limit")
            for f in z.infolist():
                with z.open(f) as src:
                    findings += child(src,f.filename)
    elif data.startswith((b"\x1f\x8b",b"BZh",b"\xfd7zXZ")):
        opener=gzip.open if data[:2]==b"\x1f\x8b" else bz2.open if data[:3]==b"BZh" else lzma.open
        with opener(io.BytesIO(data),"rb") as src:
            findings+=child(src,"payload")
    elif data[257:262]==b"ustar":
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            for member in t:
                if member.isfile():
                    with t.extractfile(member) as src:
                        findings+=child(src,member.name)
    return findings


def audit():
    findings=[]
    refs=git("rev-list","--objects","--all").decode().splitlines()
    # A persistent cat-file process avoids one spawn per object on Windows.
    with subprocess.Popen(["git","cat-file","--batch"],cwd=ROOT,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        for row in refs:
            obj,_,name=row.partition(" ")
            proc.stdin.write(obj.encode()+b"\n")
            proc.stdin.flush()
            _,kind,size=proc.stdout.readline().split()
            if int(size)>CAP:
                raise ValueError("Git object limit")
            data=proc.stdout.read(int(size))
            proc.stdout.read(1)
            if kind in (b"commit",b"blob",b"tag"):
                findings+=scan(data,obj[:12]+" "+name)
        proc.stdin.close()
    for row in git("ls-files","--stage","-z").split(b"\0"):
        if not row:
            continue
        meta,p=row.split(b"\t",1)
        name=p.decode()
        mode,obj,stage=meta.split()
        if mode not in (b"100644",b"100755") or stage!=b"0":
            findings.append((name,"unexpected index mode"))
            continue
        findings+=scan(git("cat-file","blob",obj.decode()),"index "+name)
        findings+=scan((ROOT/name).read_bytes(),"worktree "+name)
    return sorted(set(findings))


if __name__=="__main__":
    findings=audit()
    for name,rule in findings:
        print(rule,name)
    print("Reachable objects, index and tracked worktree:", "findings" if findings else "clear")
    raise SystemExit(bool(findings))
