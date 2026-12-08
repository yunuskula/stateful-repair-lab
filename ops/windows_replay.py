"""Offline Windows replay from cached public inputs using a disposable WHPX VM."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import threading
import time

OPS = Path(__file__).resolve().parent
ROOT = OPS.parent
MANIFEST = "bf7d87666c4da6eace19e06d21bc4859c6e2a5c97a21ac273b0e082112753cf0"


def verify_file(path, expected):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != expected:
            raise ValueError("cache checksum: " + path.name)


def add_bytes(archive, name, raw):
    entry = tarfile.TarInfo(name)
    entry.size = len(raw)
    archive.addfile(entry, io.BytesIO(raw))


def prepare(cache, work, mode, task=None, patch=None, extra_files=None):
    locked = json.loads((OPS / "windows-inputs.json").read_bytes())
    for name, value in locked.items():
        verify_file(cache / name, value)
    registry = cache / "registry"
    verify_file(registry / MANIFEST, MANIFEST)
    manifest = json.loads((registry / MANIFEST).read_bytes())
    with tarfile.open(work / "image.tar", "w") as tar:
        for item in [manifest["config"], *manifest["layers"]]:
            key = item["digest"].removeprefix("sha256:")
            verify_file(registry / key, key)
            tar.add(registry / key, arcname="registry/" + key)
        tar.add(registry / MANIFEST, arcname="registry/" + MANIFEST)
    subprocess.run(["git", "bundle", "create", str(work / "source.bundle"), "main"], cwd=ROOT, check=True)
    (work / "mode").write_text(mode, encoding="ascii")
    with tarfile.open(work / "input.tar", "w") as tar:
        for name in ("source.bundle", "mode"):
            tar.add(work / name, arcname=name)
        files = {name:(OPS/name).read_bytes() for name in ("guest.sh", "mirror.py", "drive.sh")}
        files.update(extra_files or {})
        for name, raw in files.items():
            add_bytes(tar, name, raw)
        if mode == "grade":
            from stat import S_ISREG
            metadata = patch.lstat()
            if not S_ISREG(metadata.st_mode) or metadata.st_nlink != 1 or getattr(metadata, "st_file_attributes", 0) & 1024:
                raise ValueError("regular reviewed patch required")
            submitted = patch.read_bytes() if metadata.st_size <= 1048576 else b"{}"
            for name, raw in (("task", task.encode("ascii")), ("reviewed.json", submitted)):
                add_bytes(tar, name, raw)
        for name in locked:
            if name.startswith("apk/"):
                tar.add(cache / name, arcname=name)
    with (work / "output.raw").open("xb") as f:
        f.truncate(4 * 1024 * 1024)
    subprocess.run([str(cache / "qemu/qemu-img.exe"), "create", "-f", "qcow2", str(work/"data.qcow2"), "10G"], check=True)


def relay(line, destination):
    prefix = b"FOLIO_GRADE "
    if line.startswith(prefix):
        raw = line[len(prefix):].rstrip(b"\r")
        record = json.loads(raw)
        with (destination/"grades.partial.jsonl").open("ab") as output:
            output.write(raw+b"\n")
            output.flush()
            os.fsync(output.fileno())
        print(record["task"], record["control"], record["repetition"], record["failure_class"], flush=True)
    else:
        sys.stdout.buffer.write(line+b"\n")
        sys.stdout.buffer.flush()


def launch(cache, work, destination, on_line=relay):
    qemu = cache / "qemu"
    command = [str(qemu/"qemu-system-x86_64.exe"), "-accel","whpx","-machine","q35","-smp","1","-m","4096",
               "-display","none","-monitor","none","-serial","stdio","-no-reboot","-nic","none","-L",str(qemu/"share"),
               "-kernel",str(cache/"alpine/boot/vmlinuz-virt"),"-initrd",str(cache/"alpine/boot/initramfs-virt"),
               "-append","console=ttyS0 cgroup_enable=memory swapaccount=1 modules=loop,squashfs,sd-mod,usb-storage quiet",
               "-cdrom",str(cache/"alpine.iso")]
    for name, fmt, readonly in (("data.qcow2","qcow2",False),("input.tar","raw",True),
                                ("output.raw","raw",False),("image.tar","raw",True)):
        drive = "file=" + str(work/name).replace(",", ",,") + ",if=virtio,format=" + fmt
        command.extend(["-drive", drive + (",readonly=on" if readonly else "")])
    with subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT) as proc:
        def send(line):
            time.sleep(.25)
            for byte in (line+"\n").encode():
                proc.stdin.write(bytes([byte]))
                proc.stdin.flush()
                time.sleep(.12)
        timer = threading.Timer(3600, proc.kill)
        boot_timeout = threading.Timer(80, proc.kill)
        timer.start()
        boot_timeout.start()
        try:
            steps = [(b"login:", "root"), (b"# ", "cd /tmp"), (b":/tmp# ", "tar xf /dev/vdb"),
                     (b":/tmp# ", "ls drive.sh"), (b"\ndrive.sh\r", "sh drive.sh")]
            tail = b""
            stage = 0
            success = False
            pending = b""
            while chunk := os.read(proc.stdout.fileno(),8192):
                tail = (tail + chunk)[-4096:]
                if stage < len(steps):
                    marker, line = steps[stage]
                    if marker in re.sub(rb"\x1b\[[0-9;]*[A-Za-z]", b"", tail):
                        send(line)
                        stage, tail = stage+1, b""
                        if stage == len(steps):
                            boot_timeout.cancel()
                    continue
                lines = (pending + chunk).split(b"\n")
                pending = lines.pop()
                if len(pending) > 65536:
                    raise ValueError("guest console frame too large")
                for line in lines:
                    on_line(line, destination)
                success |= b"DONE-0" in tail
            return success and proc.wait() == 0
        finally:
            timer.cancel()
            boot_timeout.cancel()
            if proc.poll() is None:
                proc.kill()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--mode", choices=["probe","full","grade"], default="probe")
    p.add_argument("--task", choices=["atomic","branch","reopen","replay"])
    p.add_argument("--patch", type=Path)
    a = p.parse_args()
    if (a.mode == "grade") != bool(a.patch and a.task) or bool(a.patch) != bool(a.task):
        p.error("grade mode takes both --task and --patch")
    if a.out.exists():
        p.error("choose a fresh output directory")
    cache = a.cache.resolve()
    a.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="folio-vm-") as tmp:
        work = Path(tmp)
        prepare(cache,work,a.mode,a.task,a.patch)
        ok = launch(cache,work,a.out)
        with tarfile.open(work/"output.raw","r:") as tar:
            for entry in tar:
                name = entry.name.removeprefix("./")
                if name in ("runtime.json","sample.json","grades.jsonl","summary.json") and entry.isfile() and entry.size <= 2**20:
                    with (a.out/name).open("xb") as f:
                        f.write(tar.extractfile(entry).read())
        if not ok:
            raise SystemExit("guest did not complete; inspect partial records")
        if a.mode == "full":
            partial = a.out/"grades.partial.jsonl"
            if partial.read_bytes() != (a.out/"grades.jsonl").read_bytes():
                raise ValueError("console checkpoints differ from guest records")
            partial.unlink()
        print("Offline guest completed.")


if __name__ == "__main__":
    main()
