"""Rolling AirTag key derivation and MAC lookup. No Home Assistant imports, so it is testable alone.

Algorithm as in FindMy.py (accessory.py / util/crypto.py): sk_i = X9.63-KDF(sk_{i-1}, "update"),
private_i = (u * master + v) mod n with (u, v) from KDF(sk_i, "diversify"), advertised key = x(private_i * G).
The BLE address is (key[0] | 0xC0) + key[1:6]. The primary key rolls at most every 15 minutes,
the secondary key (used near the owner) once per 96 primary indices.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.kdf.x963kdf import X963KDF

P224_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFF16A2E0B8F03E13DD29455C5C2A3D
INTERVAL = timedelta(minutes=15)
SECONDARY_PERIOD = 96
SLACK = 2000  # indices (~20 days) of headroom: a tag's own counter can run ahead of paired_at


def _kdf(value: bytes, info: bytes, length: int) -> bytes:
    return X963KDF(algorithm=hashes.SHA256(), sharedinfo=info, length=length).derive(value)


def _mac_of_private(priv: int) -> bytes:
    key = ec.derive_private_key(priv, ec.SECP224R1())
    x = key.public_key().public_numbers().x.to_bytes(28, "big")
    return bytes([x[0] | 0xC0]) + x[1:6]


def _private_at(master: int, sk: bytes) -> int:
    at = _kdf(sk, b"diversify", 72)
    u = int.from_bytes(at[:36], "big") % (P224_N - 1) + 1
    v = int.from_bytes(at[36:], "big") % (P224_N - 1) + 1
    return (u * master + v) % P224_N


class _Chain:
    """Walks sk_0, sk_1, ... for one shared secret and yields the MAC of each index."""

    def __init__(self, master: int, initial_sk: bytes) -> None:
        self.master = master
        self.sk = initial_sk
        self.next_index = 0

    def extend(self, upto: int):
        """Yield (index, mac) for every index in [next_index, upto]."""
        while self.next_index <= upto:
            if self.next_index > 0:
                self.sk = _kdf(self.sk, b"update", 32)
            yield self.next_index, _mac_of_private(_private_at(self.master, self.sk))
            self.next_index += 1


@dataclass
class Tag:
    name: str
    identifier: str
    master_key: bytes
    skn: bytes
    sks: bytes
    paired_at: datetime
    primary: _Chain = field(init=False)
    secondary: _Chain = field(init=False)

    def __post_init__(self) -> None:
        master = int.from_bytes(self.master_key, "big")
        self.primary = _Chain(master, self.skn)
        self.secondary = _Chain(master, self.sks)

    @classmethod
    def from_json(cls, item: dict) -> Tag:
        paired = datetime.fromisoformat(item["paired_at"])
        if paired.tzinfo is None:
            paired = paired.replace(tzinfo=timezone.utc)
        master = bytes.fromhex(item["master_key"])
        if len(master) != 28 or len(bytes.fromhex(item["skn"])) != 32 or len(bytes.fromhex(item["sks"])) != 32:
            raise ValueError("bad key lengths")
        return cls(
            name=item.get("name") or item.get("identifier") or "AirTag",
            identifier=item.get("identifier") or item["master_key"][:12],
            master_key=master,
            skn=bytes.fromhex(item["skn"]),
            sks=bytes.fromhex(item["sks"]),
            paired_at=paired,
        )


class KeyTable:
    """Maps 6-byte BLE addresses of every key a tag may currently use to the tag."""

    def __init__(self, tags: list[Tag]) -> None:
        self.tags = tags
        self._macs: dict[bytes, int] = {}

    def update(self, now: datetime | None = None) -> int:
        """Extend the table to cover now. Blocking (CPU): run it in an executor. Returns new entries."""
        now = now or datetime.now(timezone.utc)
        added = 0
        for pos, tag in enumerate(self.tags):
            max_primary = max(0, int((now - tag.paired_at) // INTERVAL)) + SLACK
            for _, mac in tag.primary.extend(max_primary):
                self._macs[mac] = pos
                added += 1
            for _, mac in tag.secondary.extend(max_primary // SECONDARY_PERIOD + 2):
                self._macs[mac] = pos
                added += 1
        return added

    def lookup(self, address: str) -> Tag | None:
        try:
            raw = bytes.fromhex(address.replace(":", "").replace("-", ""))
        except ValueError:
            return None
        pos = self._macs.get(raw)
        return None if pos is None else self.tags[pos]


def load_tags(data: object) -> list[Tag]:
    """Parse the airtags.json list (or a single accessory) into Tags; skips entries without keys."""
    items = data if isinstance(data, list) else [data]
    tags = []
    for item in items:
        if isinstance(item, dict) and item.get("master_key") and item.get("skn") and item.get("sks"):
            tags.append(Tag.from_json(item))
    return tags
