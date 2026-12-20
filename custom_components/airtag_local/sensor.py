from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.const import SIGNAL_STRENGTH_DECIBELS_MILLIWATT

from .const import DOMAIN
from .entity import TagEntity


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    runtime = hass.data[DOMAIN][entry.entry_id]
    entities = []
    for t in entry.data["tags"]:
        entities.append(TagRssi(entry.entry_id, runtime, t))
        entities.append(TagLastSeen(entry.entry_id, runtime, t))
    async_add_entities(entities)


class TagRssi(TagEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_name = "Signalstärke"
    _attr_entity_registry_enabled_default = False

    def __init__(self, entry_id, runtime, tag_dict) -> None:
        super().__init__(entry_id, runtime, tag_dict, "rssi")

    @property
    def native_value(self):
        return self._seen.rssi


class TagLastSeen(TagEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_name = "Zuletzt per Bluetooth gesehen"

    def __init__(self, entry_id, runtime, tag_dict) -> None:
        super().__init__(entry_id, runtime, tag_dict, "last_seen")

    @property
    def native_value(self):
        return self._seen.last_seen
