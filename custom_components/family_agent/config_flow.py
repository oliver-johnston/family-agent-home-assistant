"""Configure the Family Agent Assist listener from Home Assistant."""

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_TOKEN, CONF_URL
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .client import AssistClient, AssistError, normalize_url
from .const import DOMAIN

SCHEMA = vol.Schema(
    {
        vol.Required(CONF_URL): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
        vol.Required(CONF_TOKEN): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD)
        ),
    }
)


class FamilyAgentConfigFlow(ConfigFlow, domain=DOMAIN):
    """Validate a direct connection to the Assist listener."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, str] | None = None
    ) -> ConfigFlowResult:
        """Add a new connection."""
        if self._async_current_entries():
            return self.async_abort(reason="already_configured")
        return await self._async_configure("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, str] | None = None
    ) -> ConfigFlowResult:
        """Change the origin or rotate the token."""
        return await self._async_configure("reconfigure", user_input)

    async def _async_configure(
        self, step_id: str, user_input: dict[str, str] | None
    ) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            try:
                url = normalize_url(user_input[CONF_URL])
            except ValueError:
                errors[CONF_URL] = "invalid_url"
            else:
                token = user_input[CONF_TOKEN].strip()
                client = AssistClient(async_get_clientsession(self.hass), url, token)
                try:
                    await client.async_check()
                except AssistError as err:
                    errors["base"] = str(err)
                else:
                    data = {CONF_URL: url, CONF_TOKEN: token}
                    if step_id == "reconfigure":
                        return self.async_update_reload_and_abort(
                            self._get_reconfigure_entry(), data_updates=data
                        )
                    return self.async_create_entry(title="Robin", data=data)

        return self.async_show_form(
            step_id=step_id, data_schema=SCHEMA, errors=errors
        )
