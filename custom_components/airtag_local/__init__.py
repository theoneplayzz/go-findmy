"""AirTag presence at home, detected locally through Home Assistant's Bluetooth adapters."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from homeassistant.components import bluetooth
from homeassistant.components.bluetooth import (
    BluetoothCallbackMatcher,
    BluetoothChange,
    BluetoothScanningMode,
    BluetoothServiceInfoBleak,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import CONF_TAGS, DOMAIN, SIGNAL
from .keytable import KeyTable, Tag

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["binary_sensor", "sensor"]
REFRESH = timedelta(hours=1)


@dataclass
class Seen:
    last_seen: datetime | None = None
    rssi: int | None = None
    address: str | None = None


@dataclass
class Runtime:
    table: KeyTable
    seen: dict[str, Seen] = field(default_factory=dict)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    tags = [Tag.from_json(item) for item in entry.data[CONF_TAGS]]
    table = KeyTable(tags)

    async def _build() -> None:
        added = await hass.async_add_executor_job(table.update)
        _LOGGER.info("AirTag key table ready: %s addresses for %s tags", added, len(tags))

    # Heavy CPU work: run in the background so Home Assistant startup is not delayed.
    entry.async_create_background_task(hass, _build(), "airtag_local_build_table")
    runtime = Runtime(table, {tag.identifier: Seen() for tag in tags})
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

    @callback
    def _advertisement(info: BluetoothServiceInfoBleak, change: BluetoothChange) -> None:
        tag = table.lookup(info.address)
        if tag is None:
            if info.rssi > -75:
                _LOGGER.debug("Unmatched nearby AirTag-like advert %s rssi %s", info.address, info.rssi)
            return
        seen = runtime.seen[tag.identifier]
        seen.last_seen = dt_util.utcnow()
        seen.rssi = info.rssi
        seen.address = info.address
        async_dispatcher_send(hass, SIGNAL.format(entry=entry.entry_id, ident=tag.identifier))

    entry.async_on_unload(
        bluetooth.async_register_callback(
            hass,
            _advertisement,
            BluetoothCallbackMatcher(manufacturer_id=76, manufacturer_data_start=[0x12], connectable=False),
            BluetoothScanningMode.PASSIVE,
        )
    )

    async def _refresh(_now: datetime) -> None:
        await hass.async_add_executor_job(table.update)

    entry.async_on_unload(async_track_time_interval(hass, _refresh, REFRESH))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return ok
