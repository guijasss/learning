from typing import Optional

from src.record import Record


class DictMemtable:
    def __init__(self) -> None:
        self.storage = {}

    def __len__(self):
        return len(self.storage.keys())

    def put(self, key: str, value: str) -> None:
        self.storage.update({key: Record(key, value, tombstone=False)})

    def delete(self, key: str) -> None:
        self.storage.update({key: Record(key, value="", tombstone=True)})

    def get(self, key: str) -> Optional[Record]:
        return self.storage.get(key)

    def size_bytes(self) -> int:
        return sum([record.size for record in self.storage.values()])

    def sorted_records(self):
        return sorted(self.storage.values(), key=lambda record: record.key)
