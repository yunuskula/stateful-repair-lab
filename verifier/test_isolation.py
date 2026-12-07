"""Inspect the effective Linux runtime, then grade benign diagnostic controls."""
import json
from pathlib import Path
import tempfile
from grade import grade
from runtime import admin, box
from staging import BASE, IMAGE, baseline


def main():
    with box(3,"96m","24m") as name:
        info=json.loads(admin("inspect",name))[0]
        host=info["HostConfig"]
        assert host["NetworkMode"]=="none" and host["ReadonlyRootfs"]
        assert not host["Privileged"] and host["CapDrop"]==["ALL"]
        assert not host.get("Binds") and not any(m["Type"] in ("bind","volume") for m in info["Mounts"])
        assert host["Memory"]==96*1024**2 and host["MemorySwap"]==host["Memory"]
        assert host["NanoCpus"]==10**9 and host["PidsLimit"]==64
        assert admin("exec",name,"id","-u").strip()==b"65534"
        assert admin("exec",name,"cat","/sys/fs/cgroup/memory.max").strip()==b"100663296"
        assert admin("exec",name,"cat","/sys/fs/cgroup/pids.max").strip()==b"64"
        quota, period = admin("exec",name,"cat","/sys/fs/cgroup/cpu.max").split()
        assert int(quota)==int(period)
        status=admin("exec",name,"cat","/proc/self/status").splitlines()
        assert b"NoNewPrivs:\t1" in status and b"Seccomp:\t2" in status
        assert any(line.startswith(b"CapEff:") and int(line.split()[1],16)==0 for line in status)
    base=baseline()
    for replacement,expected in (("fn invalid main()", "compile"),
                                 ("fn main() { loop { std::hint::spin_loop(); } } fn unused()", "resource")):
        candidate={"version":1,"edits":[{"file":"src/main.rs","before":"fn main()","after":replacement}]}
        outcome=grade("atomic",base,candidate,"docker",{"smoke"})
        if outcome["failure_class"]!=expected:
            raise ValueError((expected,outcome["failure_class"],outcome["first_failure"]))
    print("Effective sandbox limits and diagnostic outcome classes verified.")

if __name__=="__main__":
    main()
