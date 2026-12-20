from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, SIGNAL


class TagEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry_id: str, runtime, tag_dict: dict, suffix: str) -> None:
        self._entry_id = entry_id
        self._runtime = runtime
        self._ident = tag_dict["identifier"]
        self._seen = runtime.seen[self._ident]
        self._attr_unique_id = f"{entry_id}_{self._ident}_{suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry_id}_{self._ident}")},
            name=tag_dict.get("name") or "AirTag",
            manufacturer="Apple",
            model="AirTag (Bluetooth)",
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL.format(entry=self._entry_id, ident=self._ident), self._on_seen
            )
        )

    @callback
    def _on_seen(self) -> None:
        self.async_write_ha_state()
