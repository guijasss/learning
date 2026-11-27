from typing import Dict, Optional


class HashKeyValueStore:
    def __init__(self):
        self.index: Dict[str, int] = {}
        self.filename = "kvdb"

    def set(self, key: str, value: str) -> None:
        file = open(self.filename, "ab")
        offset = file.tell()
        file.write(f"{key},{value}\n".encode("utf-8"))
        self.index.update({
            key: offset
        })
        file.close()

    def get(self, key: str) -> str:
        file = open(self.filename, "rb")
        offset: Optional[int] = self.index.get(key)

        if offset is None:
           raise ValueError(f"Key {key} was not found in database!")

        file.seek(offset)
        data = file.readline()
        file.close()

        return data.decode("utf-8").split(",")[1].rstrip("\n\n")

    def clear(self) -> None:
        file = open(self.filename, "wb")
        file.truncate(0)
        file.close()

db = HashKeyValueStore()

db.clear()

db.set("Ashe", "Freljord")
db.set("Azir","Shurima")
db.set("Pyke", "Bilgewater")
db.set("Aurelion Sol","Mount Targon")
db.set("Irelia", "Ionia")

print(db.get("Aurelion Sol"))
