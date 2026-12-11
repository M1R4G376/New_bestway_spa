from homeassistant.const import UnitOfTemperature
from homeassistant.components.number import NumberEntity
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from .const import DOMAIN
import asyncio

C_TEMPS = {"min": 20, "max": 40}
F_TEMPS = {"min": 68, "max": 104}


async def async_setup_entry(hass, entry, async_add_entities):
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    api = data["api"]
    device_id = entry.title.lower().replace(" ", "_")
    async_add_entities([BestwaySpaTargetTemperature(coordinator, api, entry.title, device_id)])


class BestwaySpaTargetTemperature(CoordinatorEntity, NumberEntity):
    has_entity_name = True

    def __init__(self, coordinator, api, title, device_id):
        super().__init__(coordinator)
        self._api = api
        self._attr_translation_key = "temperature_setting"
        self._attr_translation_placeholders = {"name": f"{title} Target Temperature"}
        self._attr_unique_id = f"{device_id}_temperature_setting"
        self._device_id = device_id
        self._attr_device_class = "temperature"
        # Hydrojet_Pro's local datapoint stores Tset as an integer uint8.
        self._attr_native_step = 1 if getattr(api, "is_local", False) else 0.5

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
    def native_value(self):
        return self.coordinator.data.get("temperature_setting")

    @property
    def native_unit_of_measurement(self):
        unit_code = self.coordinator.data.get("temperature_unit", 1)
        return UnitOfTemperature.FAHRENHEIT if unit_code == 0 else UnitOfTemperature.CELSIUS

    @property
    def native_min_value(self):
        unit_code = self.coordinator.data.get("temperature_unit", 1)
        return F_TEMPS["min"] if unit_code == 0 else C_TEMPS["min"]

    @property
    def native_max_value(self):
        unit_code = self.coordinator.data.get("temperature_unit", 1)
        return F_TEMPS["max"] if unit_code == 0 else C_TEMPS["max"]

    async def async_set_native_value(self, value: float):
        value = int(round(value)) if getattr(self._api, "is_local", False) else int(value)
        result = await self._api.set_state("temperature_setting", value)
        if result is False:
            raise HomeAssistantError("Bestway did not confirm the requested target temperature")
        if getattr(self._api, "is_local", False) and isinstance(result, dict):
            self.coordinator.async_set_updated_data(result)
        else:
            if not getattr(self._api, "is_local", False):
                await asyncio.sleep(2)
            await self.coordinator.async_request_refresh()
