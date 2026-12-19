"""Load FIA-080 catalog tests through the existing Platform discovery path."""

from pathlib import Path
import sys
import unittest

PLATFORM = Path(__file__).resolve().parents[1]
if str(PLATFORM) not in sys.path:
    sys.path.insert(0, str(PLATFORM))

from runtime.test_deployments import DeploymentCatalogTests  # noqa: E402


def load_tests(loader, tests, pattern):
    return loader.loadTestsFromTestCase(DeploymentCatalogTests)
