"""Connected, one-time provisioning for the optional offline Windows replay."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from windows_replay import MANIFEST, OPS, verify_file

ALPINE = "https://dl-cdn.alpinelinux.org/alpine/v3.22"
QEMU = "https://qemu.weilnetz.de/w64/2025/qemu-w64-setup-20251224.exe"
QEMU_SHA512 = "f37d9ee8f498879b7ca92a9959d30ce7971f9894f584de574f2ac6f5ba925a7265e9d8556d0f56bc75e4e384fc7cac6baed78a89c2e42cdbef109724f01ec16c"


def fetch(url, dest, expected, algo="sha256", headers=None):
    if dest.exists():
        with dest.open("rb") as f:
            if hashlib.file_digest(f,algo).hexdigest()==expected:
                return
        raise ValueError("existing cache entry differs: "+dest.name)
    dest.parent.mkdir(parents=True,exist_ok=True)
    temp=dest.with_suffix(dest.suffix+".part")
    # curl removes authorization on cross-host registry blob redirects.
    args=["curl.exe","-fsSL","--retry","2","--max-time","300"]
    for key,value in (headers or {}).items():
        args.extend(["-H",key+": "+value])
    result=subprocess.run([*args,"--output",str(temp),url],capture_output=True)
    if result.returncode:
        raise OSError("download failed: "+dest.name)
    with temp.open("rb") as f:
        if hashlib.file_digest(f,algo).hexdigest()!=expected:
            raise ValueError("download checksum: "+dest.name)
    temp.replace(dest)


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--cache",type=Path,required=True)
    p.add_argument("--sevenzip",required=True)
    a=p.parse_args()
    cache=a.cache.resolve()
    lock=json.loads((OPS/"windows-inputs.json").read_bytes())
    fetch(QEMU,cache/"qemu.exe",QEMU_SHA512,"sha512")
    if not (cache/"qemu/qemu-system-x86_64.exe").exists():
        subprocess.run([a.sevenzip,"x","-y","-o"+str(cache/"qemu"),str(cache/"qemu.exe")],check=True)
    iso=cache/"alpine.iso"
    fetch(ALPINE+"/releases/x86_64/alpine-virt-3.22.8-x86_64.iso",iso,lock["alpine.iso"])
    if not (cache/"alpine/boot/vmlinuz-virt").exists():
        subprocess.run([a.sevenzip,"x","-y","-o"+str(cache/"alpine"),str(iso),
                        "boot/vmlinuz-virt","boot/initramfs-virt"],check=True)
    for name,expected in lock.items():
        if name.startswith("apk/"):
            filename=Path(name).name
            try:
                fetch(ALPINE+"/main/x86_64/"+filename,cache/name,expected)
            except OSError:
                fetch(ALPINE+"/community/x86_64/"+filename,cache/name,expected)
        verify_file(cache/name,expected)
    api="https://auth.docker.io/token?service=registry.docker.io&scope=repository:library/rust:pull"
    with urlopen(api,timeout=30) as reply:
        token=json.load(reply)["token"]
    headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.oci.image.manifest.v1+json,application/vnd.docker.distribution.manifest.v2+json"}
    base="https://registry-1.docker.io/v2/library/rust/"
    store=cache/"registry"
    fetch(base+"manifests/sha256:"+MANIFEST,store/MANIFEST,MANIFEST,headers=headers)
    manifest=json.loads((store/MANIFEST).read_bytes())
    for obj in [manifest["config"],*manifest["layers"]]:
        key=obj["digest"].split(":")[1]
        fetch(base+"blobs/"+obj["digest"],store/key,key,headers=headers)
    print("Pinned offline cache verified.")


if __name__=="__main__":
    main()
