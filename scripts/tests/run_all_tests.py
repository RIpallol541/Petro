"""
Run all Python test scripts and generate summary reports.
"""

from __future__ import annotations

import importlib
import inspect
import sys
from pathlib import Path
from typing import Dict, List, Tuple

from scripts.tests.common import get_log_path, log_line
from scripts.tests.config import TESTS_OUTPUT_DIR

THIS_DIR = Path(__file__).parent


def _discover_tests() -> List[Tuple[str, str]]:
    """Return list of (module_name, nice_name)."""
    result: List[Tuple[str, str]] = []
    for path in sorted(THIS_DIR.glob("test_*.py")):
        module_name = f"scripts.tests.{path.stem}"
        nice_name = path.stem.replace("test_", "")
        result.append((module_name, nice_name))
    # Also include e2e_happy_path as a 'test'
    result.append(("scripts.tests.e2e_happy_path", "e2e_happy_path"))
    return result


def _run_single(module_name: str, nice_name: str) -> Tuple[bool, str]:
    try:
        module = importlib.import_module(module_name)
        fn = getattr(module, "main", None)
        if fn is None or not callable(fn):
            return False, "no main()"
        fn()
        return True, "OK"
    except SystemExit as exc:
        return exc.code == 0, f"SystemExit {exc.code}"
    except Exception as exc:  # noqa: BLE001
        return False, f"{type(exc).__name__}: {exc}"


def main() -> None:
    TESTS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    overall_log = get_log_path("run_all_tests.log")

    tests = _discover_tests()
    results: Dict[str, Tuple[bool, str]] = {}

    log_line("run_all_tests", "START", "INFO", f"Discovered {len(tests)} tests", overall_log)

    for module_name, nice in tests:
        log_line("run_all_tests", "TEST", "INFO", f"Running {nice} ({module_name})", overall_log)
        ok, msg = _run_single(module_name, nice)
        status = "PASS" if ok else "FAIL"
        log_line("run_all_tests", "RESULT", status, f"{nice}: {msg}", overall_log)
        results[nice] = (ok, msg)

    # Write summary.txt
    txt_path = TESTS_OUTPUT_DIR / "summary.txt"
    with txt_path.open("w", encoding="utf-8") as f:
        f.write("TEST_NAME\tSTATUS\tDETAILS\n")
        for name, (ok, msg) in results.items():
            f.write(f"{name}\t{'PASS' if ok else 'FAIL'}\t{msg}\n")

    # Write summary.md
    md_path = TESTS_OUTPUT_DIR / "summary.md"
    with md_path.open("w", encoding="utf-8") as f:
        f.write("| Test | Status | Details |\n")
        f.write("|------|--------|---------|\n")
        for name, (ok, msg) in results.items():
            status = "PASS" if ok else "FAIL"
            f.write(f"| `{name}` | {status} | {msg} |\n")

    # Also print short console summary
    print("=== TEST SUMMARY ===")
    for name, (ok, msg) in results.items():
        print(f"{name}: {'PASS' if ok else 'FAIL'} - {msg}")


if __name__ == "__main__":
    # Ensure project root in sys.path when running directly
    root = Path(__file__).resolve().parents[2]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    main()

