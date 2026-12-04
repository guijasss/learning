import struct
from dataclasses import dataclass
from typing import BinaryIO, Optional, Tuple


# Layout: [flag: 1 byte][key_len: 4 bytes][value_len: 4 bytes][key][value]
# "<" = little-endian, "B" = unsigned 1-byte int, "I" = unsigned 4-byte int.
HEADER = struct.Struct("<BII")

FLAG_VALUE = 0
FLAG_TOMBSTONE = 1


class TruncatedRecordError(Exception):
    """The file ended in the middle of a record (e.g. a crash during a write)."""


@dataclass(frozen=True)
class Record:
    key: str
    value: str
    tombstone: bool

    def encode(self) -> bytes:
        key_bytes = self.key.encode("utf-8")
        value_bytes = b"" if self.tombstone else self.value.encode("utf-8")
        flag = FLAG_TOMBSTONE if self.tombstone else FLAG_VALUE
        header = HEADER.pack(flag, len(key_bytes), len(value_bytes))
        return header + key_bytes + value_bytes

    @property
    def size(self):
        return len(self.encode())

    @classmethod
    def decode(cls, buf: bytes, offset: int = 0) -> Tuple["Record", int]:
        """Decode the record that starts at `offset` inside `buf`.

        Returns the record and the offset where the next record starts.
        """
        if offset + HEADER.size > len(buf):
            raise TruncatedRecordError(f"header at offset {offset} needs {HEADER.size} bytes, buffer has {len(buf) - offset}")

        flag, key_len, value_len = HEADER.unpack_from(buf, offset)

        key_start = offset + HEADER.size
        value_start = key_start + key_len
        end = value_start + value_len

        if end > len(buf):
            raise TruncatedRecordError(f"record at offset {offset} needs {end - offset} bytes, buffer has {len(buf) - offset}")

        key = buf[key_start:value_start].decode("utf-8")
        value = buf[value_start:end].decode("utf-8")
        return cls(key, value, tombstone=(flag == FLAG_TOMBSTONE)), end

    @classmethod
    def read(cls, file: BinaryIO) -> Optional["Record"]:
        """Read the record at the file's current position and advance past it.

        Returns None at a clean end of file. Raises TruncatedRecordError if the
        file ends in the middle of a record.
        """
        header = file.read(HEADER.size)
        if not header:
            return None
        if len(header) < HEADER.size:
            raise TruncatedRecordError(f"header has {len(header)} of {HEADER.size} bytes")

        _, key_len, value_len = HEADER.unpack(header)
        body = file.read(key_len + value_len)
        if len(body) < key_len + value_len:
            raise TruncatedRecordError(f"body has {len(body)} of {key_len + value_len} bytes")

        record, _ = cls.decode(header + body)
        return record
