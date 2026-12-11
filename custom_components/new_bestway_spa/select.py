import asyncio
import logging

from homeassistant.components.select import SelectEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
OPTIONS = ["Off", "L1", "L2"]


async def async_setup_entry(hass, entry, async_add_entities):
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    api = data["api"]
    device_id = entry.title.lower().replace(" ", "_")
    async_add_entities([BestwaySpaBubbleSelect(coordinator, api, entry.title, device_id)])


class BestwaySpaBubbleSelect(CoordinatorEntity, SelectEntity):
    has_entity_name = True
    _attr_options = OPTIONS

    def __init__(self, coordinator, api, title, device_id):
        super().__init__(coordinator)
        self._api = api
        self._attr_translation_key = "bubble_mode"
        self._attr_translation_placeholders = {"name": f"{title} Bubbles"}
        self._attr_unique_id = f"{device_id}_bubble_mode"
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
    def current_option(self):
        wave_state = self.coordinator.data.get("wave_state")
        _LOGGER.debug("Current wave_state: %s", wave_state)
        if wave_state is None:
            return None
        if wave_state == 0:
            return "Off"
        if getattr(self._api, "is_local", False):
            return "L1" if wave_state <= 40 else "L2"
        return "L1" if wave_state == 100 else "L2"

    async def async_select_option(self, option: str):
        _LOGGER.debug("User selected bubble mode: %s", option)
        if getattr(self._api, "is_local", False):
            # Hydrojet_Pro's local datapoint uses a numeric 0..100 wave level.
            level = {"Off": 0, "L1": 40, "L2": 100}[option]
            result = await self._api.set_state("wave_state", level)
            if result is False:
                raise HomeAssistantError(f"Bestway did not confirm bubble mode {option}")
            if isinstance(result, dict):
                self.coordinator.async_set_updated_data(result)
        else:
            # Preserve the Bestway Connect cloud API's step-based behaviour.
            if option == "Off":
                await self._api.set_state("wave_state", 0)
            elif option == "L1":
                await self._api.set_state("wave_state", 0)
                await asyncio.sleep(1.5)
                await self._api.set_state("wave_state", 1)
            elif option == "L2":
                await self._api.set_state("wave_state", 0)
                await asyncio.sleep(1.5)
                await self._api.set_state("wave_state", 1)
                await asyncio.sleep(1.5)
                await self._api.set_state("wave_state", 1)
        if not getattr(self._api, "is_local", False):
            await self.coordinator.async_request_refresh()


__all__ = ["async_setup_entry"]
