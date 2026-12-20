from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import CONF_TAGS, CONF_TIMEOUT, DEFAULT_TIMEOUT, DOMAIN
from .entity import TagEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    runtime = hass.data[DOMAIN][entry.entry_id]
    timeout = timedelta(minutes=entry.data.get(CONF_TIMEOUT, DEFAULT_TIMEOUT))
    async_add_entities(
        TagPresence(entry.entry_id, runtime, t, timeout) for t in entry.data[CONF_TAGS]
    )


class TagPresence(TagEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PRESENCE
    _attr_name = "Zu Hause (Bluetooth)"

    def __init__(self, entry_id, runtime, tag_dict, timeout) -> None:
        super().__init__(entry_id, runtime, tag_dict, "presence")
        self._timeout = timeout

    @property
    def is_on(self) -> bool:
        return self._seen.last_seen is not None and dt_util.utcnow() - self._seen.last_seen < self._timeout

    @property
    def extra_state_attributes(self) -> dict:
        return {"last_seen": self._seen.last_seen, "address": self._seen.address}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        async def _tick(_now: datetime) -> None:
            self.async_write_ha_state()

        self.async_on_remove(async_track_time_interval(self.hass, _tick, timedelta(minutes=1)))
