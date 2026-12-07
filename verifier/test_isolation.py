"""Inspect the effective Linux runtime, then grade benign diagnostic controls."""
import json
from pathlib import Path
import tempfile
from grade import grade
from runtime import preflight
from staging import BASE, IMAGE, baseline


def main():
    limits = preflight()
    base=baseline()
    for replacement,expected in (("fn invalid main()", "compile"),
                                 ("fn main() { loop { std::hint::spin_loop(); } } fn unused()", "resource")):
        candidate={"version":1,"edits":[{"file":"src/main.rs","before":"fn main()","after":replacement}]}
        outcome=grade("atomic",base,candidate,"docker",{"smoke"})
        if outcome["failure_class"]!=expected:
            raise ValueError((expected,outcome["failure_class"],outcome["first_failure"]))
    print(json.dumps({"checks": limits, "diagnostics": ["compile", "resource"]}, sort_keys=True))

if __name__=="__main__":
    main()
