"""Connect Home Assistant Assist to Family Agent."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_TOKEN, CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .client import AssistClient
from .speech import SpeechView

type AssistConfigEntry = ConfigEntry[AssistClient]

PLATFORMS = [Platform.CONVERSATION]


async def async_setup(hass: HomeAssistant, _config: dict) -> bool:
    """Register the token-authenticated speech bridge once."""
    hass.http.register_view(SpeechView(hass))
    return True


async def async_setup_entry(hass: HomeAssistant, entry: AssistConfigEntry) -> bool:
    """Set up the conversation platform."""
    entry.runtime_data = AssistClient(
        async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_TOKEN]
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: AssistConfigEntry) -> bool:
    """Unload the conversation platform."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
