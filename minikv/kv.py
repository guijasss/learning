from typing import Dict, Optional, Tuple
from os.path import getsize, isfile
from pathlib import Path


class HashKeyValueStore:
    def __init__(self):
        self.DATA_DIR = Path(__file__).resolve().parent / "data"
        self.__index: Dict[str, Tuple[Path, int]] = {}
        self.__active_segment_file: Path = self.__segment_path(0)
        self.TOMBSTONE_SYMBOL = "__TOMBSTONE__"
        self.MAX_SEGMENT_SIZE = 64 # +- 1MB
        self.__init_database()

    @property
    def active_segment_size(self) -> int:
        return getsize(self.__active_segment_file)


    def __init_database(self):
        self.DATA_DIR.mkdir(exist_ok=True)


    def __segment_path(self, segment_id: int) -> Path:
        return self.DATA_DIR / f"segment_{segment_id:08d}"


    def __segment_id(self, segment_path: Path) -> int:
        return int(segment_path.name.removeprefix("segment_"))


    def __increment_active_segment_file(self) -> None:
        """
        if current active_segment_file is segment_00001234, then this function sets it to segment_00001235
        """
        next_id = self.__segment_id(self.__active_segment_file) + 1
        self.__active_segment_file = self.__segment_path(next_id)


    def should_create_new_segment_file(self, value_to_write: str) -> bool:
        return isfile(self.__active_segment_file) and getsize(self.__active_segment_file) + len(value_to_write.encode('utf-8')) > self.MAX_SEGMENT_SIZE


    def set(self, key: str, value: str) -> None:
        if self.should_create_new_segment_file(value):
            self.__increment_active_segment_file()

        file = open(self.__active_segment_file, "ab")
        offset = file.tell()
        file.write(f"{key},{value}\n".encode("utf-8"))
        self.__index.update({
            key: (self.__active_segment_file, offset)
        })
        file.close()

    def get(self, key: str) -> str:
        segment_and_offset: Optional[Tuple[str, int]] = self.__index.get(key)

        if segment_and_offset is None:
           raise ValueError(f"Key {key} was not found in database!")

        segment, offset = segment_and_offset
        file = open(segment, "rb")
        file.seek(offset)
        data = file.readline()
        file.close()

        return data.decode("utf-8").split(",")[1].rstrip("\n\n")


    def delete(self, key: str) -> None:
        self.set(key, self.TOMBSTONE_SYMBOL)
        self.__index.pop(key)


    def drop(self) -> None:
        for segment in self.DATA_DIR.glob("segment_*"):
            segment.unlink()
        self.__index.clear()
        self.__active_segment_file = self.__segment_path(0)

db = HashKeyValueStore()

db.drop()

db.set("Ashe", "Freljord")
db.set("Azir","Shurima")
db.set("Pyke", "Bilgewater")
db.set("Aurelion Sol","Mount Targon")
db.set("Irelia", "Ionia")
db.set("Irelia", "Noxus")


print(db.get("Pyke"))
