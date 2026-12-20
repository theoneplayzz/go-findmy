"""Cross-check keytable against the FindMy.py library (pip install FindMy pytest)."""

import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "custom_components", "airtag_local"))

import keytable  # noqa: E402
from findmy import FindMyAccessory  # noqa: E402


def _accessory(days: int) -> FindMyAccessory:
    return FindMyAccessory(
        master_key=os.urandom(28),
        skn=os.urandom(32),
        sks=os.urandom(32),
        paired_at=datetime.now(timezone.utc) - timedelta(days=days),
    )


def test_macs_match_library_for_primary_and_secondary():
    acc = _accessory(20)
    data = acc.to_json()
    data["name"] = "T"
    tags = keytable.load_tags([data])
    table = keytable.KeyTable(tags)
    table.update()
    ind = 1234
    for key in acc.keys_at(ind):
        assert table.lookup(key.mac_address) is tags[0], key.key_type


def test_unknown_mac_is_none():
    acc = _accessory(3)
    table = keytable.KeyTable(keytable.load_tags([acc.to_json()]))
    table.update()
    assert table.lookup("C0:FF:EE:00:11:22") is None
    assert table.lookup("not a mac") is None


def test_two_tags_dont_mix_and_extension_is_incremental():
    a, b = _accessory(10), _accessory(10)
    tags = keytable.load_tags([a.to_json(), b.to_json()])
    table = keytable.KeyTable(tags)
    first = table.update()
    assert first > 0
    later = table.update(datetime.now(timezone.utc) + timedelta(hours=2))
    assert 0 < later < first  # only the new indices
    key_b = next(iter(b.keys_at(500)))
    assert table.lookup(key_b.mac_address) is tags[1]
    key_a = next(iter(a.keys_at(900)))
    assert table.lookup(key_a.mac_address) is tags[0]
