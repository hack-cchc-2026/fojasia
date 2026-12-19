"""Discover FIA-080 participant signing tests from the Platform suite."""

from pathlib import Path
import sys

PLATFORM = Path(__file__).resolve().parents[1]
if str(PLATFORM) not in sys.path:
    sys.path.insert(0, str(PLATFORM))

from runtime.test_participant_ops import ParticipantOpsTests  # noqa: E402
from runtime.test_participant_ops_anvil import AnvilParticipantOpsTests  # noqa: E402
from runtime.test_participant_ops_r43 import ParticipantOpsR43Tests  # noqa: E402
from runtime.test_participant_ops_r431 import ParticipantOpsR431Tests  # noqa: E402


def load_tests(loader, tests, pattern):
    suite = loader.loadTestsFromTestCase(ParticipantOpsTests)
    suite.addTests(loader.loadTestsFromTestCase(ParticipantOpsR43Tests))
    suite.addTests(loader.loadTestsFromTestCase(ParticipantOpsR431Tests))
    suite.addTests(loader.loadTestsFromTestCase(AnvilParticipantOpsTests))
    return suite
