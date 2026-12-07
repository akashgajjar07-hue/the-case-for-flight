# Stage A: sample data QA

Operating hours are 08:00-20:00 GST on the six whole GST days inside each UTC week.

## OMAA sample-2024-07

```json
{
 "station": "OMAA",
 "week": "sample-2024-07",
 "raw_rows": 170,
 "identical_duplicates": 0,
 "bad_timestamp": 0,
 "conflicting_duplicate_rows": 0,
 "quarantined": 0,
 "quarantine_examples": [],
 "routine_on_hour": 168,
 "off_hour_specials": 2,
 "decode_success_pct": 100.0,
 "duplicate_share_pct": 0.0,
 "operating_hours": 72,
 "coverage_pct": 100.0,
 "stale_hour_pct": 0.0,
 "unknown_hour_pct": 0.0,
 "gust_status": {
  "not_reported": 170
 },
 "censored_visibility_pct": 51.76,
 "weather_categories": {
  "haze": 8,
  "dust": 6
 },
 "temp_c_range": [
  32.0,
  44.0
 ],
 "wind_kt_range": [
  2,
  16
 ],
 "vis_km_range": [
  4.0,
  10.0
 ],
 "conservative": {
  "pass": 46,
  "block": 26
 },
 "permissive": {
  "pass": 72
 },
 "checks": {
  "decode_ge_99": true,
  "temp_plausible": true,
  "wind_plausible": true,
  "vis_plausible": true
 }
}
```

## OMAA sample-2024-03

```json
{
 "station": "OMAA",
 "week": "sample-2024-03",
 "raw_rows": 182,
 "identical_duplicates": 0,
 "bad_timestamp": 0,
 "conflicting_duplicate_rows": 0,
 "quarantined": 0,
 "quarantine_examples": [],
 "routine_on_hour": 168,
 "off_hour_specials": 14,
 "decode_success_pct": 100.0,
 "duplicate_share_pct": 0.0,
 "operating_hours": 72,
 "coverage_pct": 100.0,
 "stale_hour_pct": 0.0,
 "unknown_hour_pct": 0.0,
 "gust_status": {
  "not_reported": 181,
  "present": 1
 },
 "censored_visibility_pct": 76.92,
 "weather_categories": {
  "haze": 8,
  "fog_mist": 15
 },
 "temp_c_range": [
  16.0,
  35.0
 ],
 "wind_kt_range": [
  2,
  16
 ],
 "vis_km_range": [
  0.2,
  10.0
 ],
 "conservative": {
  "pass": 63,
  "block": 9
 },
 "permissive": {
  "pass": 69,
  "block": 3
 },
 "checks": {
  "decode_ge_99": true,
  "temp_plausible": true,
  "wind_plausible": true,
  "vis_plausible": true
 }
}
```

## OMAL sample-2024-07

```json
{
 "station": "OMAL",
 "week": "sample-2024-07",
 "raw_rows": 172,
 "identical_duplicates": 0,
 "bad_timestamp": 0,
 "conflicting_duplicate_rows": 0,
 "quarantined": 0,
 "quarantine_examples": [],
 "routine_on_hour": 168,
 "off_hour_specials": 4,
 "decode_success_pct": 100.0,
 "duplicate_share_pct": 0.0,
 "operating_hours": 72,
 "coverage_pct": 100.0,
 "stale_hour_pct": 0.0,
 "unknown_hour_pct": 0.0,
 "gust_status": {
  "not_reported": 172
 },
 "censored_visibility_pct": 37.79,
 "weather_categories": {
  "haze": 18,
  "thunder": 1
 },
 "temp_c_range": [
  30.0,
  47.0
 ],
 "wind_kt_range": [
  1,
  17
 ],
 "vis_km_range": [
  2.0,
  10.0
 ],
 "conservative": {
  "block": 54,
  "pass": 18
 },
 "permissive": {
  "pass": 65,
  "block": 7
 },
 "checks": {
  "decode_ge_99": true,
  "temp_plausible": true,
  "wind_plausible": true,
  "vis_plausible": true
 }
}
```

## OMAL sample-2024-03

```json
{
 "station": "OMAL",
 "week": "sample-2024-03",
 "raw_rows": 177,
 "identical_duplicates": 0,
 "bad_timestamp": 0,
 "conflicting_duplicate_rows": 0,
 "quarantined": 0,
 "quarantine_examples": [],
 "routine_on_hour": 168,
 "off_hour_specials": 9,
 "decode_success_pct": 100.0,
 "duplicate_share_pct": 0.0,
 "operating_hours": 72,
 "coverage_pct": 100.0,
 "stale_hour_pct": 0.0,
 "unknown_hour_pct": 0.0,
 "gust_status": {
  "not_reported": 177
 },
 "censored_visibility_pct": 70.62,
 "weather_categories": {
  "precip": 2,
  "haze": 3,
  "fog_mist": 10
 },
 "temp_c_range": [
  15.0,
  33.0
 ],
 "wind_kt_range": [
  2,
  16
 ],
 "vis_km_range": [
  0.3,
  10.0
 ],
 "conservative": {
  "pass": 65,
  "block": 7
 },
 "permissive": {
  "pass": 71,
  "block": 1
 },
 "checks": {
  "decode_ge_99": true,
  "temp_plausible": true,
  "wind_plausible": true,
  "vis_plausible": true
 }
}
```
