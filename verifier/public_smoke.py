"""Standalone public test. Run from a starter with python smoke.py PATH_TO_FOLIO."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent
fixture = json.loads((root/"public.json").read_text())
exe = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory() as work:
    for segment in fixture:
        wire = "".join(json.dumps(q) + "\n" for q, _ in segment)
        result = subprocess.run([str(exe)], input=wire.encode(), cwd=work, capture_output=True, timeout=5)
        got = [json.loads(line) for line in result.stdout.splitlines()]
        if result.returncode or got != [expected for _, expected in segment]:
            raise SystemExit("public smoke failed")
print("public smoke passed")
