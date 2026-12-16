import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import platforms


class BrowserCoverageTest(unittest.TestCase):
    def test_old_and_new_samples_keep_missing_time_out_of_platform_totals(self):
        day = "2026-12-15"
        start = int(datetime.fromisoformat(day + "T04:00:00").timestamp())
        rows = [
            ("com.officecommun.search", "x.com", None),
            ("com.officecommun.search", "", None),
            ("com.officecommun.search", "", "internal_page"),
            ("com.officecommun.search", "", "hidden_tab"),
            ("app.zen-browser.zen", "", "unsupported"),
            ("com.officecommun.search", "", "timeout"),
            ("com.tinyspeck.slackmacgap", "", "not_browser"),
        ]
        with tempfile.TemporaryDirectory() as tmp, patch.object(platforms, "LOG_DIR", Path(tmp)), patch.object(
            platforms, "screen_time", return_value={"com.tinyspeck.slackmacgap": 123}
        ):
            ticks = []
            for i, (app, host, status) in enumerate(rows):
                fields = [str(start + i * 5), "5", "0", app, host]
                if status:
                    fields.append(status)
                ticks.append("\t".join(fields))
            (Path(tmp) / (day + ".tsv")).write_text("\n".join(ticks))
            result = platforms.collect(day, Path(tmp), start, start + 100, start + 100)
        totals = {row["name"]: row for row in result["rows"]}
        self.assertEqual(result["browser_seconds"], 30)
        self.assertEqual(result["unread"], 20)
        self.assertEqual(totals["x"]["web"], 5)
        self.assertEqual(totals["slack"]["app"], 123)
        self.assertFalse(totals["instagram"]["complete"])
        self.assertIn("coverage incomplete", platforms._cell(totals["instagram"]))
        self.assertIn("coverage incomplete", platforms.compare_card(result, result, "a", "b"))


if __name__ == "__main__":
    unittest.main()
