"""Check that the committed records cover the P1 pilot list and stay inside the approved phases."""

import json
from pathlib import Path
import unittest

from livingbible.translation import load_records

ROOT = Path(__file__).resolve().parents[1]
# P1 pilot list plus P2 and P3 (owner approval, round 9; north star 1.9): records outside the pilot list must be
# SBLGNT (P2), TAHOT (P3, from round 24), or Swete (P3 deuterocanon and Greek additions, from round 144).
PHASE_SOURCES = {"sblgnt", "tahot", "swete"}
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
        outside = sorted(key for key in set(found) - set(expected) if key[0] not in PHASE_SOURCES)
        self.assertEqual(outside, [], "Records outside the pilot list and outside an approved phase.")
        self.assertEqual({key: found[key] for key in expected}, expected)


if __name__ == "__main__":
    unittest.main()
