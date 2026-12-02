import logging

from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN
import asyncio

_LOGGER = logging.getLogger(__name__)

SWITCH_TYPES = [
    ("power_state", "Spa Power"),
    ("filter_state", "Filter"),
    ("heater_state", "Heater"),
    ("hydrojet_state", "Hydrojet"),
    ("wave_state", "Bubbles / Wave"),
]


async def async_setup_entry(hass, entry, async_add_entities):
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    api = data["api"]
    device_id = entry.title.lower().replace(" ", "_")
    async_add_entities([
        BestwaySpaSwitch(coordinator, api, key, name, entry.title, device_id)
        for key, name in SWITCH_TYPES
    ])


class BestwaySpaSwitch(CoordinatorEntity, SwitchEntity):
    has_entity_name = True

    def __init__(self, coordinator, api, key, name, title, device_id):
        super().__init__(coordinator)
        self._api = api
        self._key = key
        self._attr_translation_key = key
        self._attr_translation_placeholders = {"name": f"{title} {name}"}
        self._attr_unique_id = f"{device_id}_{key}"
        self._device_id = device_id

    @property
    def device_info(self):
        return {
            "identifiers": {(DOMAIN, self._device_id)},
            "translation_key": self._attr_translation_key,
            "translation_placeholders": self._attr_translation_placeholders,
            "manufacturer": "Bestway",
            "model": "Spa",
            "sw_version": self.hass.data[DOMAIN].get("manifest_version", "unknown"),
        }

    @property
    def is_on(self):
        state = self.coordinator.data.get(self._key)
        if getattr(self._api, "is_local", False):
            if self._key in ("filter_state", "heater_state", "wave_state"):
                return state not in (None, 0)
            return state == 1
        if self._key == "filter_state":
            return state == 2
        if self._key == "heater_state":
            return state != 0
        if self._key == "wave_state":
            return state != 0
        return state == 1

    @property
    def extra_state_attributes(self):
        if self._key == "wave_state":
            wave_state = self.coordinator.data.get("wave_state")
            if wave_state is None:
                mode = "unknown"
            elif wave_state == 0:
                mode = "off"
            elif getattr(self._api, "is_local", False):
                mode = "L1" if wave_state <= 40 else "L2"
            elif wave_state == 100:
                mode = "L1"
            else:
                mode = "L2"
            return {"bubble_level": mode, "wave_state_value": wave_state}
        return {}

    async def _set_switch_state(self, requested: int) -> None:
        """Send a state request and only refresh after it was accepted."""
        result = await self._api.set_state(self._key, requested)
        if result is False:
            # The LAN backend returns False when the controller ACKs a write but
            # the requested value never appears in a subsequent status frame.
            raise HomeAssistantError(
                f"Bestway did not confirm {self._key}={requested}; check the spa and integration logs"
            )
        if getattr(self._api, "is_local", False) and isinstance(result, dict):
            # Use the same LAN status frame that confirmed the command. Do not
            # immediately poll again: the controller can briefly return its
            # previous shadow value and cause a visible ON -> OFF -> ON flicker.
            self.coordinator.async_set_updated_data(result)
        else:
            if not getattr(self._api, "is_local", False):
                # The cloud endpoint can take a moment to publish its shadow update.
                await asyncio.sleep(2)
            await self.coordinator.async_request_refresh()
        _LOGGER.debug(
            "Bestway %s requested=%s observed=%s",
            self._key,
            requested,
            self.coordinator.data.get(self._key),
        )

    async def async_turn_on(self):
        await self._set_switch_state(1)

    async def async_turn_off(self):
        await self._set_switch_state(0)
