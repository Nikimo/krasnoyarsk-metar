from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import math
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    DEGREE,
    PERCENTAGE,
    UnitOfLength,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import KrasnoyarskMetarCoordinator
from .const import DEFAULT_NAME, DOMAIN


@dataclass(frozen=True, kw_only=True)
class KrasnoyarskSensorDescription(SensorEntityDescription):
    key: str
    source: str = "metar"
    value_getter: Callable[[dict[str, Any], dict[str, Any]], Any] | None = None


def _number(data, key):
    value = data.get(key)
    return value if isinstance(value, (int, float)) else None


def _datetime_value(data, key):
    value = data.get(key)
    if not value:
        return None

    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None

    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=datetime.now().astimezone().tzinfo)

    return None


def _visibility_km(data, key):
    value = data.get(key)
    if value is None:
        return None

    is_greater = isinstance(value, str) and value.endswith("+")
    try:
        miles = float(str(value).rstrip("+"))
    except ValueError:
        return None

    # AviationWeather.gov reports METAR visibility in statute miles.
    return round(miles * 1.609344, 1)


def _precip_mm(data, key):
    value = data.get(key)
    if not isinstance(value, (int, float)):
        return None
    return round(float(value) * 25.4, 2)


def _snow_cm(data, key):
    value = data.get(key)
    if not isinstance(value, (int, float)):
        return None
    return round(float(value) * 2.54, 1)


def _cloud_base_m(data, key):
    clouds = data.get("clouds") or []
    bases = [
        cloud.get("base")
        for cloud in clouds
        if isinstance(cloud, dict) and isinstance(cloud.get("base"), (int, float))
    ]
    if not bases:
        return None
    return round(min(bases) * 0.3048)


def _clouds_text(data, key):
    clouds = data.get("clouds") or []
    if not clouds:
        return "Нет данных"

    parts = []
    for cloud in clouds:
        if not isinstance(cloud, dict):
            continue
        cover = cloud.get("cover", "")
        base = cloud.get("base")
        if base is None:
            parts.append(str(cover))
        else:
            parts.append(f"{cover} {round(float(base) * 0.3048)} м")
    return ", ".join(parts) if parts else "Нет данных"


def _relative_humidity(data, key):
    temp = data.get("temp")
    dew = data.get("dewp")
    if not isinstance(temp, (int, float)) or not isinstance(dew, (int, float)):
        return None

    # Magnus approximation, sufficient for a weather-station display.
    a = 17.625
    b = 243.04
    gamma_t = a * temp / (b + temp)
    gamma_d = a * dew / (b + dew)
    rh = 100 * math.exp(gamma_d - gamma_t)
    return round(max(0.0, min(100.0, rh)), 1)


def _weather_text(data, key):
    value = data.get("wxString")
    return value if value else "Без существенных явлений"


def _raw(data, key):
    return data.get(key)


def _tafs(coordinator_data):
    taf = coordinator_data.get("taf")
    return taf if isinstance(taf, dict) else {}


def _current_taf_forecast(coordinator_data):
    taf = _tafs(coordinator_data)
    fcsts = taf.get("fcsts") or []
    if not fcsts:
        return {}

    now = datetime.now().timestamp()

    active = [
        item for item in fcsts
        if isinstance(item, dict)
        and isinstance(item.get("timeFrom"), (int, float))
        and isinstance(item.get("timeTo"), (int, float))
        and item["timeFrom"] <= now < item["timeTo"]
    ]

    if active:
        return active[0]

    future = [
        item for item in fcsts
        if isinstance(item, dict)
        and isinstance(item.get("timeFrom"), (int, float))
        and item["timeFrom"] > now
    ]

    return min(future, key=lambda item: item["timeFrom"]) if future else {}


def _taf_value(coordinator_data, key):
    return _current_taf_forecast(coordinator_data).get(key)


def _taf_wind_speed(coordinator_data, key):
    value = _taf_value(coordinator_data, key)

    if not isinstance(value, (int, float)):
        return None

    # AviationWeather.gov returns TAF wind speed/gust in knots.
    # Convert to km/h so the sensor matches the METAR wind sensors.
    return round(float(value) * 1.852, 1)


def _taf_datetime(coordinator_data, key):
    value = _taf_value(coordinator_data, key)
    if not isinstance(value, (int, float)):
        return None
    return datetime.fromtimestamp(
        value,
        tz=datetime.now().astimezone().tzinfo,
    )


def _taf_visibility(coordinator_data, key):
    value = _taf_value(coordinator_data, key)
    if value is None:
        return None

    try:
        value_str = str(value).rstrip("+")
        meters = float(value_str)
    except ValueError:
        return None

    # TAF visibility is reported in meters.
    # 9999 means 10 km or more.
    if meters >= 9999:
        return 10.0

    return round(meters / 1000, 1)


def _taf_clouds(coordinator_data, key):
    return _clouds_text(_current_taf_forecast(coordinator_data), "clouds")


def _taf_raw(coordinator_data, key):
    return _tafs(coordinator_data).get("rawTAF")


def _taf_period_type(coordinator_data, key):
    fcst = _current_taf_forecast(coordinator_data)
    change = fcst.get("fcstChange")
    probability = fcst.get("probability")
    if probability:
        return f"{change or 'PROB'} {probability}%"
    return change or "Основной прогноз"


def _taf_probability(coordinator_data, key):
    return _current_taf_forecast(coordinator_data).get("probability")


SENSORS: tuple[KrasnoyarskSensorDescription, ...] = (
    KrasnoyarskSensorDescription(
        key="temp",
        name="Температура",
        icon="mdi:thermometer",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    KrasnoyarskSensorDescription(
        key="dewp",
        name="Точка росы",
        icon="mdi:water-thermometer",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    KrasnoyarskSensorDescription(
        key="humidity",
        name="Влажность",
        icon="mdi:water-percent",
        device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_getter=_relative_humidity,
    ),
    KrasnoyarskSensorDescription(
        key="altim",
        name="Давление",
        icon="mdi:gauge",
        device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
        native_unit_of_measurement=UnitOfPressure.HPA,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    KrasnoyarskSensorDescription(
        key="slp",
        name="Давление на уровне моря",
        icon="mdi:gauge",
        device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
        native_unit_of_measurement=UnitOfPressure.HPA,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    KrasnoyarskSensorDescription(
        key="presTend",
        name="Изменение давления за 3 часа",
        icon="mdi:gauge-change",
        device_class=SensorDeviceClass.ATMOSPHERIC_PRESSURE,
        native_unit_of_measurement=UnitOfPressure.HPA,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    KrasnoyarskSensorDescription(
        key="wspd",
        name="Скорость ветра",
        icon="mdi:weather-windy",
        device_class=SensorDeviceClass.WIND_SPEED,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    KrasnoyarskSensorDescription(
        key="wgst",
        name="Порыв ветра",
        icon="mdi:weather-windy-variant",
        device_class=SensorDeviceClass.WIND_SPEED,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    KrasnoyarskSensorDescription(
        key="wdir",
        name="Направление ветра",
        icon="mdi:compass",
        device_class=SensorDeviceClass.WIND_DIRECTION,
        native_unit_of_measurement=DEGREE,
        state_class=SensorStateClass.MEASUREMENT_ANGLE,
        suggested_display_precision=0,
    ),
    KrasnoyarskSensorDescription(
        key="visib",
        name="Видимость",
        icon="mdi:eye",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_getter=_visibility_km,
    ),
    KrasnoyarskSensorDescription(
        key="vertVis",
        name="Вертикальная видимость",
        icon="mdi:arrow-collapse-vertical",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.METERS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_getter=lambda data, key: (
            round(float(data[key]) * 0.3048)
            if isinstance(data.get(key), (int, float))
            else None
        ),
    ),
    KrasnoyarskSensorDescription(
        key="cloud_base",
        name="Нижняя граница облаков",
        icon="mdi:cloud-outline",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.METERS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_getter=_cloud_base_m,
    ),
    KrasnoyarskSensorDescription(
        key="precip",
        name="Осадки за 1 час",
        icon="mdi:weather-rainy",
        native_unit_of_measurement="mm",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_getter=_precip_mm,
    ),
    KrasnoyarskSensorDescription(
        key="pcp3hr",
        name="Осадки за 3 часа",
        icon="mdi:weather-rainy",
        native_unit_of_measurement="mm",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_getter=_precip_mm,
    ),
    KrasnoyarskSensorDescription(
        key="pcp6hr",
        name="Осадки за 6 часов",
        icon="mdi:weather-rainy",
        native_unit_of_measurement="mm",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_getter=_precip_mm,
    ),
    KrasnoyarskSensorDescription(
        key="pcp24hr",
        name="Осадки за 24 часа",
        icon="mdi:weather-rainy",
        native_unit_of_measurement="mm",
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=2,
        value_getter=_precip_mm,
    ),
    KrasnoyarskSensorDescription(
        key="snow",
        name="Снежный покров",
        icon="mdi:snowflake",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.CENTIMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_getter=_snow_cm,
    ),
    KrasnoyarskSensorDescription(
        key="maxT",
        name="Максимум за 6 часов",
        icon="mdi:thermometer-chevron-up",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    KrasnoyarskSensorDescription(
        key="minT",
        name="Минимум за 6 часов",
        icon="mdi:thermometer-chevron-down",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    KrasnoyarskSensorDescription(
        key="maxT24",
        name="Максимум за 24 часа",
        icon="mdi:thermometer-chevron-up",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    KrasnoyarskSensorDescription(
        key="minT24",
        name="Минимум за 24 часа",
        icon="mdi:thermometer-chevron-down",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
    ),
    KrasnoyarskSensorDescription(
        key="wxString",
        name="Погодные явления",
        icon="mdi:weather-partly-rainy",
        value_getter=_weather_text,
        state_class=None,
    ),
    KrasnoyarskSensorDescription(
        key="clouds",
        name="Облачность",
        icon="mdi:cloud",
        value_getter=_clouds_text,
        state_class=None,
    ),
    KrasnoyarskSensorDescription(
        key="fltCat",
        name="Категория условий",
        icon="mdi:airplane-alert",
        state_class=None,
    ),
    KrasnoyarskSensorDescription(
        key="rawOb",
        name="Исходный METAR",
        icon="mdi:text-box-outline",
        state_class=None,
    ),
    KrasnoyarskSensorDescription(
        key="reportTime",
        name="Время наблюдения",
        icon="mdi:clock-outline",
        device_class=SensorDeviceClass.TIMESTAMP,
        state_class=None,
        value_getter=lambda data, key: _datetime_value(data, key),
    ),
    KrasnoyarskSensorDescription(
        key="receiptTime",
        name="Время получения",
        icon="mdi:cloud-download-outline",
        device_class=SensorDeviceClass.TIMESTAMP,
        state_class=None,
        value_getter=lambda data, key: _datetime_value(data, key),
    ),
    KrasnoyarskSensorDescription(
        key="elev",
        name="Высота станции",
        icon="mdi:altimeter",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.METERS,
        state_class=SensorStateClass.MEASUREMENT,
        value_getter=lambda data, key: _number(data, key),
    ),
    KrasnoyarskSensorDescription(
        key="lat",
        name="Широта станции",
        icon="mdi:latitude",
        state_class=None,
    ),
    KrasnoyarskSensorDescription(
        key="lon",
        name="Долгота станции",
        icon="mdi:longitude",
        state_class=None,
    ),

    # TAF — the currently active (or next) forecast period.
    KrasnoyarskSensorDescription(
        key="taf_period",
        name="TAF период",
        icon="mdi:calendar-clock",
        source="taf",
        value_getter=_taf_period_type,
        state_class=None,
    ),
    KrasnoyarskSensorDescription(
        key="taf_start",
        name="TAF начало периода",
        icon="mdi:clock-start",
        source="taf",
        device_class=SensorDeviceClass.TIMESTAMP,
        state_class=None,
        value_getter=lambda data, key: _taf_datetime(data, "timeFrom"),
    ),
    KrasnoyarskSensorDescription(
        key="taf_end",
        name="TAF конец периода",
        icon="mdi:clock-end",
        source="taf",
        device_class=SensorDeviceClass.TIMESTAMP,
        state_class=None,
        value_getter=lambda data, key: _taf_datetime(data, "timeTo"),
    ),
    KrasnoyarskSensorDescription(
        key="taf_wspd",
        name="TAF скорость ветра",
        icon="mdi:weather-windy",
        source="taf",
        device_class=SensorDeviceClass.WIND_SPEED,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_getter=lambda data, key: _taf_wind_speed(data, "wspd"),
    ),
    KrasnoyarskSensorDescription(
        key="taf_wgst",
        name="TAF порыв ветра",
        icon="mdi:weather-windy-variant",
        source="taf",
        device_class=SensorDeviceClass.WIND_SPEED,
        native_unit_of_measurement=UnitOfSpeed.KILOMETERS_PER_HOUR,
        state_class=SensorStateClass.MEASUREMENT,
        value_getter=lambda data, key: _taf_wind_speed(data, "wgst"),
    ),
    KrasnoyarskSensorDescription(
        key="taf_wdir",
        name="TAF направление ветра",
        icon="mdi:compass",
        source="taf",
        device_class=SensorDeviceClass.WIND_DIRECTION,
        native_unit_of_measurement=DEGREE,
        state_class=SensorStateClass.MEASUREMENT_ANGLE,
        value_getter=lambda data, key: _taf_value(data, "wdir"),
    ),
    KrasnoyarskSensorDescription(
        key="taf_visib",
        name="TAF видимость",
        icon="mdi:eye",
        source="taf",
        device_class=SensorDeviceClass.DISTANCE,
        native_unit_of_measurement=UnitOfLength.KILOMETERS,
        state_class=SensorStateClass.MEASUREMENT,
        value_getter=_taf_visibility,
    ),
    KrasnoyarskSensorDescription(
        key="taf_clouds",
        name="TAF облачность",
        icon="mdi:cloud",
        source="taf",
        value_getter=_taf_clouds,
        state_class=None,
    ),
    KrasnoyarskSensorDescription(
        key="taf_wx",
        name="TAF погодные явления",
        icon="mdi:weather-partly-rainy",
        source="taf",
        value_getter=lambda data, key: _taf_value(data, "wxString") or "Без существенных явлений",
        state_class=None,
    ),
    KrasnoyarskSensorDescription(
        key="taf_probability",
        name="TAF вероятность",
        icon="mdi:percent",
        source="taf",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        value_getter=_taf_probability,
    ),
    KrasnoyarskSensorDescription(
        key="rawTAF",
        name="Исходный TAF",
        icon="mdi:text-box-outline",
        source="taf",
        value_getter=_taf_raw,
        state_class=None,
    ),
)


async def async_setup_entry(hass, entry, async_add_entities):
    coordinator: KrasnoyarskMetarCoordinator = hass.data[DOMAIN][entry.entry_id]

    async_add_entities(
        KrasnoyarskMetarSensor(coordinator, entry, description)
        for description in SENSORS
    )


class KrasnoyarskMetarSensor(
    CoordinatorEntity[KrasnoyarskMetarCoordinator],
    SensorEntity,
):
    entity_description: KrasnoyarskSensorDescription

    def __init__(self, coordinator, entry, description) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._entry = entry
        self._attr_has_entity_name = True
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry.entry_id)},
            name=self._entry.data.get("name", DEFAULT_NAME),
            manufacturer="Aviation Weather Center",
            model=f"METAR/TAF {self.coordinator.icao}",
            configuration_url="https://aviationweather.gov/",
        )

    @property
    def native_value(self) -> Any:
        description = self.entity_description

        if description.source == "taf":
            data = self.coordinator.data
        else:
            data = self.coordinator.data.get("metar") or {}

        if description.value_getter:
            return description.value_getter(data, description.key)

        return data.get(description.key)
