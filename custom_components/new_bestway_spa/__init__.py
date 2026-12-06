from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import AUTH_ACCOUNT, AUTH_LEGACY, CONF_AUTH_METHOD, CONF_USE_LOCAL_LAN, DOMAIN, supports_local_lan
from .local_api import BestwayLocalAPI
from .spa_api import (
    BestwayAccountAPI,
    BestwayApiError,
    BestwayAuthError,
    BestwaySpaAPI,
    authenticate,
)

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["switch", "number", "sensor", "climate", "select", "button"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Bestway Spa, preferring local Gizwits LAN control when available."""
    session = async_get_clientsession(hass)
    api = None

    if entry.data.get(CONF_AUTH_METHOD, AUTH_LEGACY) == AUTH_ACCOUNT:
        # The account entry already stores the device MAC. Try the local GAgent
        # protocol first: it avoids regional/cloud login failures and keeps
        # working even if Bestway's account gateway is unavailable.
        if entry.options.get(CONF_USE_LOCAL_LAN, entry.data.get(CONF_USE_LOCAL_LAN, False)) and entry.data.get("mac") and supports_local_lan(entry.data.get("product_key")):
            local_api = BestwayLocalAPI(entry.data)
            try:
                await local_api.get_status()
            except Exception as err:
                _LOGGER.debug("Bestway local LAN setup unavailable; trying cloud account: %s", err)
            else:
                api = local_api
                _LOGGER.info("Bestway Hydrojet Pro connected through the local LAN protocol")

        if api is None:
            api = BestwayAccountAPI(session, entry.data)
            try:
                await api.login()
            except BestwayAuthError as err:
                raise ConfigEntryAuthFailed(str(err)) from err
            except BestwayApiError as err:
                raise ConfigEntryNotReady(str(err)) from err
    else:
        token = await authenticate(session, entry.data)
        if not token:
            _LOGGER.error("Authentication failed: no Bestway token returned")
            return False
        api = BestwaySpaAPI(session, {**entry.data, "token": token})

    async def async_update_data():
        try:
            return await api.get_status()
        except BestwayAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except Exception as err:
            raise UpdateFailed(f"Error fetching spa data: {err}") from err

    coordinator = DataUpdateCoordinator(
        hass,
        _LOGGER,
        name="Bestway Spa",
        update_method=async_update_data,
        update_interval=timedelta(seconds=30 if getattr(api, "is_local", False) else 60),
    )

    await coordinator.async_config_entry_first_refresh()

    if not coordinator.last_update_success:
        return False

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = {
        "api": api,
        "coordinator": coordinator,
    }

    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload the Bestway Spa entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Apply option changes to the running integration."""
    await hass.config_entries.async_reload(entry.entry_id)
