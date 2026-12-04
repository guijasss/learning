import unittest
from random import Random
from typing import Dict, Optional

from src.memtable import DictMemtable
from src.record import Record


class MemtableModel:
    """Reference model: keeps the latest Record of each key, tombstones included."""

    def __init__(self):
        self.dados: Dict[str, Record] = {}

    def put(self, key: str, value: str) -> None:
        self.dados[key] = Record(key, value, tombstone=False)

    def delete(self, key: str) -> None:
        self.dados[key] = Record(key, "", tombstone=True)

    def get(self, key: str) -> Optional[Record]:
        return self.dados.get(key)


KEYS = ["Irelia", "Pyke", "Azir", "Bel'Veth", "Ashe", "Aurelion Sol", "Jinx", "Lux"]
VALUES = ["Ionia", "Águas de Sentina", "Shurima", "Void", "Freljord", "Targon", "Zaun", "Demacia", ""]
OPERATIONS = ["PUT", "DELETE", "GET"]
WEIGHTS = [5, 2, 3]


def run_random_operations(memtable_cls: type[DictMemtable], seed: int, n_operations: int) -> None:
    """Apply the same random operations to the model and to a new memtable, comparing every read."""
    rng = Random(seed)
    model = MemtableModel()
    memtable = memtable_cls()

    for i in range(n_operations):
        op = rng.choices(OPERATIONS, weights=WEIGHTS)[0]
        key = rng.choice(KEYS)
        context = f"seed={seed} op={i} {op}({key!r})"

        if op == "PUT":
            value = rng.choice(VALUES)
            model.put(key, value)
            memtable.put(key, value)

        elif op == "DELETE":
            model.delete(key)
            memtable.delete(key)

        elif op == "GET":
            expected = model.get(key)
            actual = memtable.get(key)
            assert actual == expected, f"{context}: expected {expected}, got {actual}"

    # Final state checks.
    expected_records = [model.dados[k] for k in sorted(model.dados)]
    assert len(memtable) == len(model.dados), f"seed={seed}: len {len(memtable)} != {len(model.dados)}"
    assert memtable.size_bytes() == sum(r.size for r in expected_records), f"seed={seed}: size_bytes differs"
    assert memtable.sorted_records() == expected_records, f"seed={seed}: sorted_records differs"


class MemtableContract:
    """Tests every memtable implementation must pass.

    Not a TestCase on purpose: unittest only runs the concrete subclasses below,
    each one setting memtable_cls to the implementation under test.
    """

    memtable_cls: type[DictMemtable]

    def make(self) -> DictMemtable:
        return self.memtable_cls()

    def test_random_operations_match_model(self):
        for seed in range(20):
            with self.subTest(seed=seed):
                run_random_operations(self.memtable_cls, seed, n_operations=10_000)

    def test_get_missing_key_returns_none(self):
        self.assertIsNone(self.make().get("Teemo"))

    def test_delete_keeps_tombstone(self):
        memtable = self.make()
        memtable.put("Pyke", "Bilgewater")
        memtable.delete("Pyke")

        self.assertEqual(memtable.get("Pyke"), Record("Pyke", "", tombstone=True))

    def test_overwrite_returns_newest_value(self):
        memtable = self.make()
        memtable.put("Irelia", "Ionia")
        memtable.put("Irelia", "Noxus")

        self.assertEqual(memtable.get("Irelia").value, "Noxus")
        self.assertEqual(len(memtable), 1)

    def test_sorted_records_are_in_key_order(self):
        memtable = self.make()
        for key in ["Pyke", "Ashe", "Irelia"]:
            memtable.put(key, "x")

        self.assertEqual([r.key for r in memtable.sorted_records()], ["Ashe", "Irelia", "Pyke"])


class DictMemtableTest(MemtableContract, unittest.TestCase):
    memtable_cls = DictMemtable


if __name__ == "__main__":
    unittest.main()
