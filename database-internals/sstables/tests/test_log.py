import shutil
import tempfile
import unittest
from pathlib import Path

from src.log import Log
from src.record import Record
from src.exceptions import KeyNotFoundException


def make_log(tmp_dir: Path, max_segment_size: int = 1024 * 1024) -> Log:
    """Build a Log that writes to tmp_dir instead of the real data/wal."""
    log = Log()
    log.WAL_DIR = tmp_dir
    log.MAX_SEGMENT_SIZE = max_segment_size
    log.drop()
    return log


def read_segment(path: Path) -> list[tuple[int, Record]]:
    """Return every (offset, record) stored in a segment file, in write order."""
    entries = []
    with open(path, "rb") as f:
        while True:
            offset = f.tell()
            record = Record.read(f)
            if record is None:
                return entries
            entries.append((offset, record))


class LogTest(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.log = make_log(self.tmp_dir)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir)

    def segments(self) -> list[Path]:
        return sorted(self.tmp_dir.glob("segment_*"))

    # --- set / get -------------------------------------------------------

    def test_get_returns_value_that_was_set(self):
        self.log.set("Ashe", "Freljord")

        record = self.log.get("Ashe")

        self.assertEqual(record.value, "Freljord")
        self.assertFalse(record.tombstone)

    def test_get_missing_key_raises(self):
        with self.assertRaises(KeyNotFoundException):
            self.log.get("Teemo")

    def test_overwrite_returns_newest_value(self):
        self.log.set("Irelia", "Ionia")
        self.log.set("Irelia", "Noxus")

        self.assertEqual(self.log.get("Irelia").value, "Noxus")

    def test_overwrite_keeps_old_version_on_disk(self):
        self.log.set("Irelia", "Ionia")
        self.log.set("Irelia", "Noxus")

        values = [r.value for _, r in read_segment(self.segments()[0])]

        self.assertEqual(values, ["Ionia", "Noxus"])

    def test_values_with_separators_and_accents_round_trip(self):
        tricky = {
            "comma": "Noxus, Ionia",
            "newline": "line one\nline two",
            "accent": "Ação",
            "key, with comma": "ok",
        }
        for key, value in tricky.items():
            self.log.set(key, value)

        for key, value in tricky.items():
            with self.subTest(key=key):
                self.assertEqual(self.log.get(key).value, value)

    def test_empty_value_is_not_a_tombstone(self):
        self.log.set("Azir", "")

        record = self.log.get("Azir")

        self.assertEqual(record.value, "")
        self.assertFalse(record.tombstone)

    # --- delete / tombstone ----------------------------------------------

    def test_get_after_delete_raises(self):
        self.log.set("Pyke", "Bilgewater")
        self.log.delete("Pyke")

        with self.assertRaises(KeyNotFoundException):
            self.log.get("Pyke")

    def test_delete_appends_tombstone_to_disk(self):
        self.log.set("Pyke", "Bilgewater")
        self.log.delete("Pyke")

        records = [r for _, r in read_segment(self.segments()[0])]

        self.assertEqual(records, [
            Record("Pyke", "Bilgewater", tombstone=False),
            Record("Pyke", "", tombstone=True),
        ])

    def test_delete_does_not_affect_other_keys(self):
        self.log.set("Pyke", "Bilgewater")
        self.log.set("Ashe", "Freljord")
        self.log.delete("Pyke")

        self.assertEqual(self.log.get("Ashe").value, "Freljord")

    def test_set_after_delete_brings_key_back(self):
        self.log.set("Pyke", "Bilgewater")
        self.log.delete("Pyke")
        self.log.set("Pyke", "Ionia")

        self.assertEqual(self.log.get("Pyke").value, "Ionia")

    def test_delete_missing_key_does_not_raise_and_key_stays_missing(self):
        # Current behaviour: deleting an unknown key is allowed and still
        # writes a tombstone. Change this test if you decide it should raise.
        self.log.delete("Teemo")

        with self.assertRaises(KeyNotFoundException):
            self.log.get("Teemo")

    # --- segments --------------------------------------------------------

    def test_small_segment_limit_creates_several_segments(self):
        log = make_log(self.tmp_dir, max_segment_size=40)
        for i in range(10):
            log.set(f"key{i}", f"value{i}")

        self.assertGreater(len(self.segments()), 1)
        for i in range(10):
            with self.subTest(i=i):
                self.assertEqual(log.get(f"key{i}").value, f"value{i}")

    def test_segments_do_not_exceed_limit(self):
        # Each record here is 9 (header) + 4 (key) + 6 (value) = 19 bytes,
        # so a 50-byte segment fits 2 records (38 bytes); a 3rd would make 57.
        log = make_log(self.tmp_dir, max_segment_size=50)
        for i in range(6):
            log.set(f"key{i}", f"value{i}")

        for segment in self.segments():
            with self.subTest(segment=segment.name):
                self.assertLessEqual(segment.stat().st_size, 50)

    def test_delete_works_across_segments(self):
        log = make_log(self.tmp_dir, max_segment_size=40)
        log.set("Pyke", "Bilgewater")
        for i in range(6):
            log.set(f"key{i}", f"value{i}")
        log.delete("Pyke")

        with self.assertRaises(KeyNotFoundException):
            log.get("Pyke")
        self.assertEqual(log.get("key0").value, "value0")

    # --- drop ------------------------------------------------------------

    def test_drop_removes_segments_and_keys(self):
        self.log.set("Ashe", "Freljord")
        self.log.drop()

        self.assertEqual(self.segments(), [])
        with self.assertRaises(KeyNotFoundException):
            self.log.get("Ashe")

    def test_set_after_drop_starts_at_first_segment(self):
        log = make_log(self.tmp_dir, max_segment_size=40)
        for i in range(6):
            log.set(f"key{i}", f"value{i}")
        log.drop()
        log.set("Ashe", "Freljord")

        self.assertEqual([s.name for s in self.segments()], ["segment_00000000"])
        self.assertEqual(log.get("Ashe").value, "Freljord")


if __name__ == "__main__":
    unittest.main()
