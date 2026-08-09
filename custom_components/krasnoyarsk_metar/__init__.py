from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DEFAULT_ICAO,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    METAR_URL,
    TAF_URL,
    USER_AGENT,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = KrasnoyarskMetarCoordinator(
        hass,
        entry.data.get("icao", DEFAULT_ICAO),
    )

    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(
        entry,
        ["sensor"],
    )

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(
        entry,
        ["sensor"],
    )

    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id, None)

    return unloaded


class KrasnoyarskMetarCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, icao: str) -> None:
        self.icao = icao.upper()

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{self.icao}",
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )

    async def _fetch_json(
        self,
        session: aiohttp.ClientSession,
        url: str,
    ) -> Any:
        params = {
            "ids": self.icao,
            "format": "json",
        }

        async with session.get(
            url,
            params=params,
            timeout=aiohttp.ClientTimeout(total=20),
            headers={"User-Agent": USER_AGENT},
        ) as response:
            response.raise_for_status()
            return await response.json(content_type=None)

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            async with aiohttp.ClientSession() as session:
                metar_data = await self._fetch_json(session, METAR_URL)
                taf_data = await self._fetch_json(session, TAF_URL)

        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise UpdateFailed(
                f"Не удалось получить данные AviationWeather.gov: {err}"
            ) from err

        if not isinstance(metar_data, list) or not metar_data:
            raise UpdateFailed(f"METAR для {self.icao} не найден")

        metar = metar_data[0]

        if not isinstance(metar, dict):
            raise UpdateFailed("Некорректный ответ METAR API")

        taf = None
        if isinstance(taf_data, list) and taf_data:
            candidate = taf_data[0]
            if isinstance(candidate, dict):
                taf = candidate

        return {
            "metar": metar,
            "taf": taf,
        }
