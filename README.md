# Krasnoyarsk METAR

Custom Home Assistant integration that turns AviationWeather.gov METAR and TAF data for an ICAO station into a single virtual device with separate Home Assistant entities.

The default example is **UNKL — Krasnoyarsk**.

## Features

- Current temperature and dew point
- Relative humidity calculated from temperature and dew point
- Atmospheric pressure and sea-level pressure when available
- 3-hour pressure tendency
- Wind speed, direction and gusts
- Visibility converted from statute miles to the Home Assistant distance unit
- Vertical visibility and cloud base
- Cloud layers
- Present weather phenomena
- Precipitation for 1/3/6/24 hours when reported
- Snow depth when reported
- 6-hour and 24-hour temperature extremes when reported
- METAR observation/receipt timestamps
- Station coordinates and elevation
- Raw METAR
- Active/next TAF period
- TAF wind, gust, direction and visibility
- TAF cloud layers and weather phenomena
- TAF probability/change type
- Raw TAF

All entities are grouped into one Home Assistant device.

## Installation with HACS

1. Add this repository to HACS as a **custom repository** of type **Integration**.
2. Install **Krasnoyarsk METAR**.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration**.
5. Search for **Krasnoyarsk METAR**.
6. Enter the station ICAO code, for example `UNKL`.

After installation, individual entities can be disabled from the Home Assistant UI.

## Data source

Data comes from the public AviationWeather.gov Data API:

- METAR: `https://aviationweather.gov/api/data/metar`
- TAF: `https://aviationweather.gov/api/data/taf`

The API provides worldwide METAR/TAF data. Requests should be limited in scope and frequency; this integration polls every five minutes, which is suitable for a home weather display.

## Notes

METAR is an observation, not a general-purpose weather forecast. TAF is an aerodrome forecast and should be treated as a local airport forecast rather than a city-wide forecast.

The integration does not require an API key.

## License

MIT
