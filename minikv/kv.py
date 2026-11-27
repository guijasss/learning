from typing import Dict, Optional
from os.path import getsize


class HashKeyValueStore:
    def __init__(self):
        self.__index: Dict[str, int] = {}
        self.__active_segment_file = "segment_00000000"
        self.TOMBSTONE_SYMBOL = "__TOMBSTONE__"
        self.MAX_SEGMENT_SIZE = 1024 * 1024 # +- 1MB

    @property
    def active_segment_size(self) -> int:
        return getsize(self.__active_segment_file)

    def __increment_active_segment_file(self) -> None:
        """
        if current active_segment_file is segment_00001234, then this function sets it to segment_00001235
        """
        active_version = str(int(self.__active_segment_file.split("_")[1]))
        self.__active_segment_file = "segment_" + "".join(["0"] * (8 - len(active_version))) + str(int(active_version) + 1)

    def set(self, key: str, value: str) -> None:
        if getsize(self.__active_segment_file) > self.MAX_SEGMENT_SIZE:
            self.__increment_active_segment_file()

        file = open(self.__active_segment_file, "ab")
        offset = file.tell()
        file.write(f"{key},{value}\n".encode("utf-8"))
        self.__index.update({
            key: offset
        })
        file.close()

    def get(self, key: str) -> str:
        file = open(self.__active_segment_file, "rb") # não necessariamente será desse file
        offset: Optional[int] = self.__index.get(key)

        if offset is None:
           raise ValueError(f"Key {key} was not found in database!")

        file.seek(offset)
        data = file.readline()
        file.close()

        return data.decode("utf-8").split(",")[1].rstrip("\n\n")

    def delete(self, key: str) -> None:
        self.set(key, self.TOMBSTONE_SYMBOL)
        self.__index.pop(key)

    def clear(self) -> None:
        file = open(self.__active_segment_file, "wb")
        file.truncate(0)
        file.close()

db = HashKeyValueStore()

db.clear()

db.set("Ashe", "Freljord")
db.set("Azir","Shurima")
db.set("Pyke", "Bilgewater")
db.set("Aurelion Sol","Mount Targon")
db.set("Irelia", "Ionia")
db.set("Irelia", "Noxus")

db.delete("Pyke")
print(db.get("Irelia"))
print(db.active_segment_size)
