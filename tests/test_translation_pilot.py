"""Check that the committed P1 pilot records cover the pilot list exactly."""

import json
from pathlib import Path
import unittest

from livingbible.translation import load_records

ROOT = Path(__file__).resolve().parents[1]
KEY = ("source_id", "source_path", "source_book", "source_chapter", "source_verse", "source_occurrence")


class PilotCompletenessTests(unittest.TestCase):
    def test_each_pilot_group_has_one_record_with_the_pilot_hash(self):
        pilot = json.loads((ROOT / "data/curated/translation/pilot.json").read_text(encoding="utf-8"))
        expected = {tuple(entry[field] for field in KEY): entry["content_hash"] for entry in pilot}
        found = {}
        for _location, record in load_records(ROOT):
            key = tuple(record[field] for field in KEY)
            self.assertNotIn(key, found, f"Duplicate record for {key}.")
            found[key] = record["content_hash"]
        self.assertEqual(sorted(set(expected) - set(found)), [], "Pilot groups without a record.")
        self.assertEqual(sorted(set(found) - set(expected)), [], "Records outside the pilot list.")
        self.assertEqual({key: found[key] for key in expected}, expected)


if __name__ == "__main__":
    unittest.main()
