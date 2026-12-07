# Offline Linux replay on a Windows host

The primary reproduction target is a Linux Docker daemon. The optional Windows path uses a disposable Alpine guest when Docker Desktop and WSL are unavailable. It requires an already enabled Windows Hypervisor Platform, x86-64 hardware, Python 3.12, Git and enough temporary space for the image, VM disk and public tool cache. QEMU uses one virtual CPU and 4 GiB of guest RAM. The VM has no network adapter or host directory shares. The launcher feeds it a full bundle of the local main branch, verified public assets and a fresh empty disk. It returns only allowlisted result files. The author checkout stays out of the candidate containers.

A pre-populated cache was prepared beside the local checkout in `../.lab-tools`. From the repository root, the following commands replay the Linux checks. Choose fresh output paths. The probe exercises kernel-enforced settings, diagnostic controls and a real submitted reference patch. Full mode runs the calibration matrix.

During a full run the launcher synchronizes each finished grade into `grades.partial.jsonl` on the host. On success it compares those checkpoint bytes to the guest's exported `grades.jsonl`. An interrupted console or guest therefore leaves the completed observations available.

```powershell
python ops/windows_replay.py --cache ../.lab-tools --mode probe --out runs/windows-probe
python ops/windows_replay.py --cache ../.lab-tools --mode full --out runs/windows-calibration
python verifier/report.py runs/windows-calibration/grades.jsonl
```

To grade a reviewed return without recording a model attempt, run `python ops/windows_replay.py --cache ../.lab-tools --mode grade --task replay --patch reviewed.json --out runs/reviewed-grade`. Read the actual verdict from `sample.json`. The wrapper completing successfully means it transported a grade. That grade can contain a failing score.

For a new machine, use a separate cache directory and provide the path to a full 7-Zip executable. The following setup command requires network access. It verifies the QEMU distribution before extraction, checks the ISO and signed-package bytes, and authenticates each OCI blob by digest. Alpine verifies package signatures again inside the guest. Subsequent replay is offline. A retired Alpine mirror package requires an archived copy with the exact locked checksum. The existing cache can be copied between trusted machines.

```powershell
python ops/fetch_windows.py --cache ../folio-cache --sevenzip 7z
python ops/windows_replay.py --cache ../folio-cache --mode probe --out runs/new-host-probe
```

QEMU and 7-Zip are operating tools and are not redistributed as project code. Use a trusted complete QEMU installation, including its support DLLs. The cache records selected binary and boot-file hashes for drift detection. Guest packages and image layers are separate from repository history. [Pinned inputs](../ops/windows-inputs.json) · [QEMU Windows distribution](https://qemu.weilnetz.de/w64/2025/) · [Alpine releases](https://dl-cdn.alpinelinux.org/alpine/v3.22/releases/x86_64/) · [7-Zip](https://www.7-zip.org/)
