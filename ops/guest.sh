#!/bin/sh
# Trusted one-use guest. The launcher attaches a fresh empty data disk as vda.
set -eu
cd /tmp
apk add --no-progress --no-network --force-non-repository apk/*.apk
modprobe ext4
mkfs.ext4 -q /dev/vda
mkdir -p /lab
mount -t ext4 /dev/vda /lab
if ! grep -q ' /sys/fs/cgroup cgroup2 ' /proc/mounts; then
    mount -t cgroup2 none /sys/fs/cgroup
fi
echo '+cpu +memory +pids' > /sys/fs/cgroup/cgroup.subtree_control
mkdir -p /lab/docker /lab/containerd /var/lib/containerd /tmp/results
mount --bind /lab/containerd /var/lib/containerd
modprobe overlay
ip link set lo up
tar xf /dev/vdd -C /lab
python3 mirror.py >/tmp/registry.log 2>&1 &
dockerd --registry-mirror=http://127.0.0.1:5000 --data-root=/lab/docker \
    --iptables=false --bridge=none --ip-forward=false --ip-masq=false >/tmp/daemon.log 2>&1 &
n=0
until docker info >/dev/null 2>&1; do
    n=$((n + 1))
    if test "$n" -gt 30; then tail /tmp/daemon.log; exit 1; fi
    sleep 1
done
image=rust@sha256:bf7d87666c4da6eace19e06d21bc4859c6e2a5c97a21ac273b0e082112753cf0
docker pull --quiet --platform linux/amd64 "$image"
git clone -q -b main /tmp/source.bundle /tmp/review
cd /tmp/review
python3 verifier/test_isolation.py > /tmp/results/runtime.json
cat /tmp/results/runtime.json
if test "$(cat /tmp/mode)" = full; then
    grades=/tmp/results/grades.jsonl
    python3 verifier/lab.py calibrate --out "$grades" >/tmp/calibration.log 2>&1 &
    job=$!
    sent=0
    publish() {
        test -f "$grades" || return 0
        count=$(wc -l < "$grades")
        if test "$count" -gt "$sent"; then
            sed -n "$((sent+1)),${count}p" "$grades" | sed 's/^/FOLIO_GRADE /'
            sent=$count
        fi
    }
    while kill -0 "$job" 2>/dev/null; do publish; sleep 2; done
    publish
    wait "$job" || { tail /tmp/calibration.log; exit 1; }
    python3 verifier/report.py /tmp/results/grades.jsonl > /tmp/results/summary.json
elif test "$(cat /tmp/mode)" = grade; then
    python3 verifier/lab.py grade "$(cat /tmp/task)" /tmp/reviewed.json --out /tmp/results/sample.json || test -s /tmp/results/sample.json
else
    python3 verifier/lab.py grade replay author/controls/replay/reference.json --out /tmp/results/sample.json
fi
