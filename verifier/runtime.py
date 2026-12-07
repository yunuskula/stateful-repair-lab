"""Trusted process boundary. Native execution is reserved for bundled author controls."""
import contextlib
import functools
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import threading
import uuid
from staging import IMAGE, write_tree

BUILD_S, RUN_S = 120, 5
OUTPUT, DISK = 131072, 65536


class Outcome(Exception):
    def __init__(self, kind, detail):
        super().__init__(detail)
        self.kind, self.detail = kind, detail


def bounded(argv, stdin=b"", timeout=RUN_S, stdout_cap=OUTPUT, stderr_cap=16384, cwd=None, env=None):
    """Drain both pipes concurrently. Keep at most the declared bytes in host RAM."""
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            cwd=cwd, env=env)
    buffers = [bytearray(), bytearray()]
    overflow = threading.Event()

    def drain(stream, buf, cap):
        with stream:
            while chunk := stream.read(8192):
                if len(buf) + len(chunk) > cap:
                    overflow.set()
                    proc.kill()
                    return
                buf.extend(chunk)

    def feed():
        try:
            with proc.stdin:
                proc.stdin.write(stdin)
        except (BrokenPipeError, OSError):
            pass

    workers = [threading.Thread(target=drain, args=(stream, buf, cap), daemon=True)
               for stream, buf, cap in zip((proc.stdout, proc.stderr), buffers, (stdout_cap, stderr_cap))]
    workers.append(threading.Thread(target=feed, daemon=True))
    for thread in workers:
        thread.start()
    try:
        proc.wait(timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        raise Outcome("resource", "wall limit")
    finally:
        for thread in workers:
            thread.join(1)
    if overflow.is_set():
        raise Outcome("resource", "output limit")
    return proc.returncode, bytes(buffers[0]), bytes(buffers[1])


def archive(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as out:
        for name, data in files.items():
            entry = tarfile.TarInfo(name)
            entry.mode = 0o700 if name == "folio" else 0o600
            entry.size = len(data)
            out.addfile(entry, io.BytesIO(data))
    return buf.getvalue()


def app_exit(rc, building=False):
    if rc in (137, 152, 153):
        raise Outcome("resource", "process limit")
    if rc:
        raise Outcome("compile" if building else "contract", "build exit" if building else "application exit")


class Native:
    def __init__(self, directory, tree):
        self.directory = directory
        src = directory / "source"
        write_tree(tree, src)
        rc, _, _ = bounded(["cargo", "build", "--offline", "--locked"], cwd=src, timeout=BUILD_S, stderr_cap=262144)
        app_exit(rc, True)
        self.exe = src/"target"/"debug"/("folio.exe" if os.name == "nt" else "folio")

    def segment(self, frames, checkpoint):
        with tempfile.TemporaryDirectory(dir=self.directory) as d:
            file = Path(d)/"folio.json"
            if checkpoint is not None:
                file.write_bytes(checkpoint)
            rc, output, _ = bounded([str(self.exe)], frames, cwd=d)
            data = None
            if file.exists():
                with file.open("rb") as f:
                    data = f.read(DISK + 1)
                if len(data) > DISK:
                    raise Outcome("resource", "checkpoint size")
            return rc, output, data


def docker(*args, stdin=b"", timeout=30, cap=OUTPUT, errcap=16384):
    return bounded(["docker", *args], stdin, timeout, cap, errcap)


def admin(*args, **kwargs):
    try:
        rc, output, _ = docker(*args, **kwargs)
    except Outcome as exc:
        if exc.detail == "wall limit":
            raise Outcome("infrastructure", "container management timeout") from exc
        raise
    if rc:
        raise Outcome("infrastructure", "container lifecycle")
    return output


@contextlib.contextmanager
def box(cpu_seconds, ram, scratch):
    name = "folio-" + uuid.uuid4().hex
    try:
        admin("run", "--detach", "--name", name, "--pull=never", "--platform=linux/amd64",
              "--network=none", "--read-only", "--user=65534:65534", "--cap-drop=ALL",
              "--security-opt=no-new-privileges", "--pids-limit=64", "--cpus=1",
              "--memory=" + ram, "--memory-swap=" + ram, "--ulimit", f"cpu={cpu_seconds}:{cpu_seconds+1}",
              "--ulimit", "fsize=67108864:67108864", "--ulimit", "nofile=128:128", "--log-driver=none",
              "--tmpfs", f"/w:rw,exec,nosuid,nodev,size={scratch},uid=65534,gid=65534,mode=0700",
              "-w", "/w", "-e", "HOME=/w", "-e", "TMPDIR=/w", "-e", "CARGO_HOME=/w/.cargo",
              "-e", "RUSTUP_HOME=/usr/local/rustup", IMAGE, "sleep", "240")
        yield name
    finally:
        # Also remove the container when an exec client times out or its output is capped.
        rc, _, err = docker("rm", "-f", name)
        if rc and b"No such container" not in err:
            raise Outcome("infrastructure", "container cleanup")


def upload(name, files):
    admin("exec", "-i", name, "tar", "--no-same-owner", "-xf", "-", stdin=archive(files))


@functools.lru_cache(maxsize=1)
def preflight():
    """Fail closed when the daemon silently drops a requested resource limit."""
    with box(3, "96m", "24m") as name:
        info = json.loads(admin("inspect", name))[0]
        host = info["HostConfig"]
        def read(*args):
            return admin("exec", name, *args).strip()
        quota, period = read("cat", "/sys/fs/cgroup/cpu.max").split()
        meminfo = read("cat", "/proc/meminfo").splitlines()
        swap_absent = any(line.split() == [b"SwapTotal:", b"0", b"kB"] for line in meminfo)
        status = read("cat", "/proc/self/status").splitlines()
        limits = {
            "network_none": host["NetworkMode"] == "none",
            "root_readonly": host["ReadonlyRootfs"],
            "capabilities_dropped": not host["Privileged"] and host["CapDrop"] == ["ALL"]
                and any(line.startswith(b"CapEff:") and int(line.split()[1], 16) == 0 for line in status),
            "no_host_mount": not host.get("Binds") and not any(m["Type"] in ("bind", "volume") for m in info["Mounts"]),
            "ram": read("cat", "/sys/fs/cgroup/memory.max") == b"100663296",
            "swap_disabled": swap_absent or host["MemorySwap"] == host["Memory"],
            "pids": read("cat", "/sys/fs/cgroup/pids.max") == b"64",
            "cpu": quota != b"max" and int(quota) == int(period),
            "uid": read("id", "-u") == b"65534",
            "seccomp": b"Seccomp:\t2" in status,
            "no_new_privileges": b"NoNewPrivs:\t1" in status,
        }
        missing = [k for k, v in limits.items() if not v]
        if missing:
            raise Outcome("infrastructure", "runtime preflight: " + ", ".join(missing))
        return limits


def exec_app(name, args, *, expected_codes, **kwargs):
    rc, stdout, _ = docker("exec", "-i", name, *args, **kwargs)
    if rc:
        if admin("inspect", "-f", "{{.State.OOMKilled}}", name).strip() == b"true":
            raise Outcome("resource", "container memory limit")
        status, counters, _ = docker("exec", name, "cat", "/sys/fs/cgroup/memory.events")
        if status == 0 and any(line.startswith(b"oom_kill ") and int(line.split()[1]) for line in counters.splitlines()):
            raise Outcome("resource", "process memory limit")
    if rc not in expected_codes:
        raise Outcome("infrastructure", "container exec")
    return rc, stdout


class Isolated:
    def __init__(self, directory, tree):
        preflight()
        with box(100, "768m", "256m") as name:
            upload(name, tree)
            # Call the actual compiler toolchain, avoiding rustup network or home-directory writes.
            cmd = 'exec env -i HOME=/w TMPDIR=/w CARGO_HOME=/w/.cargo PATH=/usr/local/rustup/toolchains/1.85.1-x86_64-unknown-linux-gnu/bin:/usr/bin:/bin cargo build --offline --locked'
            rc, _ = exec_app(name, ["sh", "-c", cmd], expected_codes=(0, 101, 137, 152, 153), timeout=BUILD_S, errcap=262144)
            app_exit(rc, True)
            self.binary = admin("exec", name, "cat", "target/debug/folio", cap=8*1024*1024)
            if not self.binary.startswith(b"\x7fELF"):
                raise Outcome("compile", "missing executable")

    def segment(self, frames, checkpoint):
        with box(3, "96m", "24m") as name:
            files = {"folio": self.binary}
            if checkpoint is not None:
                files["folio.json"] = checkpoint
            upload(name, files)
            cmd = 'env -i HOME=/w TMPDIR=/w PATH=/usr/bin:/bin ./folio; s=$?; case $s in 0|137|152|153) exit $s;; *) exit 2;; esac'
            rc, output = exec_app(name, ["sh", "-c", cmd], expected_codes=(0, 2, 137, 152, 153), stdin=frames, timeout=RUN_S)
            # Root filesystem and inspection utilities are read-only. Do not follow links or read devices.
            probe = 'if test -L folio.json; then exit 11; elif test -f folio.json; then cat folio.json || exit 11; elif test -e folio.json; then exit 11; else exit 10; fi'
            status, data = exec_app(name, ["sh", "-c", probe], expected_codes=(0, 10, 11), cap=DISK)
            if status not in (0, 10):
                raise Outcome("contract", "checkpoint file type")
            return rc, output, data if status == 0 else None
