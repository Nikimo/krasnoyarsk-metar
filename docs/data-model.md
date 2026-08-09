# Data model

The integration follows the AviationWeather.gov v4 API schema.

METAR fields used include `temp`, `dewp`, `wdir`, `wspd`, `wgst`, `visib`,
`altim`, `slp`, `presTend`, `maxT`, `minT`, `maxT24`, `minT24`, `precip`,
`pcp3hr`, `pcp6hr`, `pcp24hr`, `snow`, `vertVis`, `wxString`, `clouds`,
`fltCat`, `rawOb`, `lat`, `lon`, `elev`, `reportTime` and `receiptTime`.

TAF fields used include the current/next `fcsts` item, its validity period,
wind, gusts, visibility, cloud layers, weather string, probability and
forecast-change type, plus the raw TAF.

Visibility in the API is in statute miles and is converted to kilometres.
Precipitation is reported by the API in inches and converted to millimetres.
Snow depth is reported in inches and converted to centimetres.
Wind is kept internally in knots so Home Assistant can display it in the
user-selected wind-speed unit.
