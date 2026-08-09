from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback

from .const import DEFAULT_ICAO, DEFAULT_NAME, DOMAIN


class KrasnoyarskMetarConfigFlow(
    config_entries.ConfigFlow,
    domain=DOMAIN,
):
    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}

        if user_input is not None:
            icao = user_input["icao"].strip().upper()
            name = user_input["name"].strip() or DEFAULT_NAME

            if len(icao) != 4 or not icao.isalnum():
                errors["icao"] = "invalid_icao"
            else:
                await self.async_set_unique_id(f"metar_{icao}")
                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=name,
                    data={
                        "name": name,
                        "icao": icao,
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required("name", default=DEFAULT_NAME): str,
                    vol.Required("icao", default=DEFAULT_ICAO): str,
                }
            ),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return OptionsFlowHandler()


class OptionsFlowHandler(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        return self.async_create_entry(
            title="",
            data=user_input or {},
        )
