"""
Names in Cyrillic, with accents or emoji are read as written (issue 35, fixed
2026-12-08).

Item files are written as UTF-8 (item_manager), but `v1.read_template`, which
Kairos uses to read templates and items, opened them without an encoding, so
on a Windows machine set to Cyrillic (cp1251, like the pilot's) the names came
back garbled: Home showed mojibake, and Done reached the day's log but not the
item's history (its name did not match). The same for the day's manual edits
and today's completion log. These tests fail only on a machine whose default
encoding is not UTF-8 (the pilot's is cp1251); elsewhere they pass either way.
"""
import os
import sys
import tempfile
import unittest

import yaml

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from modules.scheduler import v1  # noqa: E402

NAMES = ["Сутрешно разтягане", "Café au lait ☕", "Lesen 📚"]


def write_utf8(path, data):
    with open(path, "w", encoding="utf-8") as handle:
        yaml.safe_dump(data, handle, allow_unicode=True)


class Utf8Names(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_read_template_keeps_the_names(self):
        path = os.path.join(self.tmp.name, "day.yml")
        write_utf8(path, {"name": NAMES[0], "children": [{"name": n, "type": "habit"} for n in NAMES]})
        data = v1.read_template(path)
        self.assertEqual(data["name"], NAMES[0])
        self.assertEqual([c["name"] for c in data["children"]], NAMES)

    def test_manual_modifications_round_trip(self):
        path = os.path.join(self.tmp.name, "manual.yml")
        v1.save_manual_modifications([{"item_name": n, "action": "trim"} for n in NAMES], path)
        self.assertEqual([m["item_name"] for m in v1.load_manual_modifications(path)], NAMES)


if __name__ == "__main__":
    unittest.main()
