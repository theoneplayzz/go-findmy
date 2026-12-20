from __future__ import annotations

import json

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow
from homeassistant.helpers import selector

from .const import CONF_TAGS, CONF_TIMEOUT, DEFAULT_TIMEOUT, DOMAIN
from .keytable import load_tags


class AirTagLocalFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._items: dict[str, dict] = {}

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                data = json.loads(user_input["json"])
                items = data if isinstance(data, list) else [data]
                usable = {}
                for item, tag in zip(
                    [i for i in items if isinstance(i, dict) and i.get("master_key") and i.get("skn") and i.get("sks")],
                    load_tags(items),
                    strict=True,
                ):
                    usable[tag.identifier] = {
                        "name": tag.name,
                        "identifier": tag.identifier,
                        "master_key": item["master_key"],
                        "skn": item["skn"],
                        "sks": item["sks"],
                        "paired_at": item["paired_at"],
                    }
                if not usable:
                    errors["base"] = "no_tags"
                else:
                    self._items = usable
                    return await self.async_step_select()
            except (ValueError, KeyError, TypeError):
                errors["base"] = "invalid_json"
        schema = vol.Schema(
            {vol.Required("json"): selector.TextSelector(selector.TextSelectorConfig(multiline=True))}
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_select(self, user_input=None):
        if user_input is not None:
            chosen = [self._items[i] for i in user_input["tags"] if i in self._items]
            return self.async_create_entry(
                title="AirTags (Bluetooth)",
                data={CONF_TAGS: chosen, CONF_TIMEOUT: int(user_input[CONF_TIMEOUT])},
            )
        options = [{"value": ident, "label": it["name"]} for ident, it in self._items.items()]
        schema = vol.Schema(
            {
                vol.Required("tags", default=[o["value"] for o in options]): selector.SelectSelector(
                    selector.SelectSelectorConfig(options=options, multiple=True)
                ),
                vol.Required(CONF_TIMEOUT, default=DEFAULT_TIMEOUT): selector.NumberSelector(
                    selector.NumberSelectorConfig(min=2, max=120, mode=selector.NumberSelectorMode.BOX)
                ),
            }
        )
        return self.async_show_form(step_id="select", data_schema=schema)
