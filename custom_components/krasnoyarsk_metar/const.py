DOMAIN = "krasnoyarsk_metar"

DEFAULT_NAME = "Метеостанция Красноярск"
DEFAULT_ICAO = "UNKL"

# METAR can update every minute, TAF is updated less often.
# Five minutes is frequent enough for a home weather station while
# staying comfortably below the AviationWeather.gov request limits.
DEFAULT_SCAN_INTERVAL = 300

METAR_URL = "https://aviationweather.gov/api/data/metar"
TAF_URL = "https://aviationweather.gov/api/data/taf"

USER_AGENT = "Home Assistant Krasnoyarsk METAR/TAF"
