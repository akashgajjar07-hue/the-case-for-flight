# Data and asset licences

The MIT licence in `LICENSE` covers the code. Data and fonts keep their own terms. Only small derived summaries are
committed; raw downloads are fetched by the scripts and are not redistributed.

## Airport weather reports (METAR)
Retrieved from the [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/) ASOS archive, which should be cited.
The underlying reports are issued by aviation meteorological services and exchanged internationally. The committed files
in `data/processed/` are hourly pass, block or unknown states derived from them, with reasons. NOAA ISD and ERA5 were
considered during source review and are not used in any result.

## Road geometry
© OpenStreetMap contributors. OpenStreetMap data is available under the
[Open Database Licence](https://opendatacommons.org/licenses/odbl/). The extract was obtained from Geofabrik.
`data/processed/lane_distributions.json` holds distance and time distributions derived from it, with no coordinates.

## Fonts
Bricolage Grotesque, Instrument Sans and IBM Plex Mono, under the SIL Open Font Licence. Licence texts are in
`web/public/fonts/`.

## Regulatory timeline and source register
Short factual entries compiled by the author with a note of how each was checked. The linked sources remain the
property of their publishers.
