from typing import Dict, Optional, Tuple
from os.path import getsize, isfile
from pathlib import Path

from src.exceptions import KeyNotFoundException
from src.record import Record


class Log:
    def __init__(self):
        self.DATA_DIR = Path(__file__).resolve().parent / "data"
        self.WAL_DIR = self.DATA_DIR / "wal"
        self.__index: Dict[str, Tuple[Path, int]] = {}
        self.__active_segment_file: Path = self.__segment_path(0)
        self.MAX_SEGMENT_SIZE: int = 1024 * 1024 # +- 1MB
        self.__init_database()

    @property
    def active_segment_size(self) -> int:
        return getsize(self.__active_segment_file)


    def __init_database(self):
        self.WAL_DIR.mkdir(parents=True, exist_ok=True)


    def __segment_path(self, segment_id: int) -> Path:
        return self.WAL_DIR / f"segment_{segment_id:08d}"


    def __segment_id(self, segment_path: Path) -> int:
        return int(segment_path.name.removeprefix("segment_"))


    def __increment_active_segment_file(self) -> None:
        """
        if current active_segment_file is segment_00001234, then this function sets it to segment_00001235
        """
        next_id = self.__segment_id(self.__active_segment_file) + 1
        self.__active_segment_file = self.__segment_path(next_id)


    def __append(self, record: Record) -> int:
        data = record.encode()

        if self.__should_create_new_segment_file(data):
            self.__increment_active_segment_file()

        with open(self.__active_segment_file, "ab") as file:
            offset = file.tell()
            file.write(data)

        self.__index.update({
            record.key: (self.__active_segment_file, offset)
        })

        return offset


    def __should_create_new_segment_file(self, data: bytes) -> bool:
        return isfile(self.__active_segment_file) and getsize(self.__active_segment_file) + len(data) > self.MAX_SEGMENT_SIZE


    def set(self, key: str, value: str) -> None:
        offset = self.__append(Record(
            key=key,
            value=value,
            tombstone=False
        ))
        self.__index.update({
            key: (self.__active_segment_file, offset)
        })

    def get(self, key: str) -> Record:
        segment_and_offset: Optional[Tuple[str, int]] = self.__index.get(key)

        if segment_and_offset is None:
           raise KeyNotFoundException(f"Key {key} was not found in database!")

        segment, offset = segment_and_offset

        with open(segment, "rb") as file:
            file.seek(offset)
            data = Record.read(file)

        if data is None:
            raise ValueError("Something has gone wrong!")

        return data


    def delete(self, key: str) -> None:
        self.__append(Record(
            key=key,
            value="",
            tombstone=True
        ))
        self.__index.pop(key)


    def drop(self) -> None:
        for segment in self.WAL_DIR.glob("segment_*"):
            segment.unlink()
        self.__index.clear()
        self.__active_segment_file = self.__segment_path(0)
