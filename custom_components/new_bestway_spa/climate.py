from datetime import timedelta
import asyncio
import logging

from homeassistant.components.climate import ClimateEntity
from homeassistant.components.climate.const import ClimateEntityFeature, HVACMode
from homeassistant.const import UnitOfTemperature
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.loader import async_get_integration

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass, entry, async_add_entities):
    data = hass.data[DOMAIN][entry.entry_id]
    coordinator = data["coordinator"]
    api = data["api"]

    if "manifest_version" not in hass.data[DOMAIN]:
        integration = await async_get_integration(hass, DOMAIN)
        hass.data[DOMAIN]["manifest_version"] = integration.version

    device_id = entry.title.lower().replace(" ", "_")
    async_add_entities(
        [BestwaySpaThermostat(coordinator, api, entry.title, device_id, hass)]
    )


class BestwaySpaThermostat(CoordinatorEntity, ClimateEntity):
    has_entity_name = True
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT]
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE

    def __init__(self, coordinator, api, title, device_id, hass):
        super().__init__(coordinator)
        self._api = api
        self._attr_translation_key = "thermostat"
        self._attr_translation_placeholders = {"name": f"{title} Thermostat"}
        self._attr_unique_id = f"{device_id}_thermostat"
        self._device_id = device_id
        self.hass = hass
        # The local Hydrojet Pro datapoint stores whole degrees only.
        # Keep the original cloud API granularity for non-local entries.
        self._attr_target_temperature_step = (
            1 if getattr(api, "is_local", False) else 0.5
        )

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
    def native_current_temperature(self):
        return self.coordinator.data.get("water_temperature")

    @property
    def native_target_temperature(self):
        return self.coordinator.data.get("temperature_setting")

    @property
    def native_temperature_unit(self):
        unit_code = self.coordinator.data.get("temperature_unit", 1)
        return (
            UnitOfTemperature.FAHRENHEIT
            if unit_code == 0
            else UnitOfTemperature.CELSIUS
        )

    @property
    def min_temp(self):
        unit_code = self.coordinator.data.get("temperature_unit", 1)
        return 68 if unit_code == 0 else 20

    @property
    def max_temp(self):
        unit_code = self.coordinator.data.get("temperature_unit", 1)
        return 104 if unit_code == 0 else 40

    @property
    def hvac_mode(self):
        heater_state = self.coordinator.data.get("heater_state")
        power_state = self.coordinator.data.get("power_state")
        _LOGGER.debug("Heater state: %s, Power state: %s", heater_state, power_state)

        if heater_state is None or power_state != 1:
            return HVACMode.OFF

        is_heating = heater_state != 0
        _LOGGER.debug(
            "Heater is actively heating (state %s): %s", heater_state, is_heating
        )
        return HVACMode.HEAT if is_heating else HVACMode.OFF

    async def _apply_write_result(self, result, description):
        if result is False:
            raise HomeAssistantError(f"Bestway did not confirm {description}")
        if getattr(self._api, "is_local", False) and isinstance(result, dict):
            self.coordinator.async_set_updated_data(result)
        else:
            if not getattr(self._api, "is_local", False):
                await asyncio.sleep(2)
            await self.coordinator.async_request_refresh()

    async def async_set_temperature(self, **kwargs):
        temperature = kwargs.get("temperature")
        if temperature is not None:
            temperature = int(round(temperature)) if getattr(self._api, "is_local", False) else int(temperature)
            result = await self._api.set_state("temperature_setting", temperature)
            await self._apply_write_result(
                result, "the requested target temperature"
            )

    async def async_set_hvac_mode(self, hvac_mode):
        if hvac_mode == HVACMode.HEAT:
            result = await self._api.set_state("heater_state", 1)
            if getattr(self._api, "is_local", False):
                await self._apply_write_result(result, "heater ON")
        elif hvac_mode == HVACMode.OFF:
            result = await self._api.set_state("heater_state", 0)
            await self._apply_write_result(result, "heater OFF")


__all__ = ["async_setup_entry"]
