import runpy
import unittest
from pathlib import Path

sampler = runpy.run_path(
    Path(__file__).resolve().parents[1] / "mac-health/scripts/sample.py"
)


class MacHealthTests(unittest.TestCase):
    def test_workers_are_combined_before_counting_high_readings(self):
        first = sampler["snapshot"]("  6.1 mdworker_shared\n  5.9 mdworker_shared\n")
        second = sampler["snapshot"]("  0.0 Some Other App\n")
        rows = list(sampler["summarize"]([first, second]))
        self.assertIn(("mdworker_shared", 6, 12, 1), rows)
        self.assertIn(("Some Other App", 0, 0, 0), rows)

    def test_sync_and_search_services_stay_separate(self):
        sample = sampler["snapshot"](
            "140 mds_stores\n1 mds\n2 corespotlightd\n3 spotlightknowledged.updater\n"
            "4 bird\n5 cloudd\n6 fileproviderd\n7 syncthing\n8 MySyncthingHelper\n"
        )
        self.assertEqual(
            sampler["groups"](sample),
            {
                "Spotlight": 141,
                "CoreSpotlight": 5,
                "iCloud Drive": 4,
                "CloudKit": 5,
                "File providers": 6,
                "Syncthing": 7,
            },
        )

    def test_missing_data_is_not_idle(self):
        for output in ("", "invalid ps output"):
            with self.assertRaises(ValueError):
                sampler["snapshot"](output)
