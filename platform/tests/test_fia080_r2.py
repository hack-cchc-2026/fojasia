"""Discover FIA-080-R2 adapter tests from the existing Platform suite."""

from pathlib import Path
import sys

PLATFORM = Path(__file__).resolve().parents[1]
if str(PLATFORM) not in sys.path:
    sys.path.insert(0, str(PLATFORM))

from runtime.test_institutional_read import InstitutionalReadTests  # noqa: E402


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(InstitutionalReadTests)
