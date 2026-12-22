# MEUS JSON specification (v1.0.0 draft)

A lightweight exchange format for Marine Ecosystems of the United States (MEUS) indicators. Use any programming language. Standardize the interface, not the science.

## 1. Required fields

Every file has the same **ten** top-level fields. One file represents one indicator, region, product type, variant and analysis/reporting period (which may span several years).

| Field | What to provide |
|---|---|
| `schema_version` | `"1.0.0"` |
| `indicator` | Stable snake_case ID, e.g. `ocean_acidification` |
| `product_type` | `timeseries`, `map`, or `summary` |
| `region` | Stable namespaced ID, e.g. `ecocaps:beaufort_sea` |
| `source` | Dataset or provider, preferably with version |
| `period` | Inclusive intended reporting/analysis window: `start` and `end` in YYYY-MM-DD |
| `temporal_resolution` | `daily`, `weekly`, `monthly`, `seasonal`, `annual`, `irregular`, or `period` |
| `primary_variable` | Default variable to visualize, matching a key in `variables` |
| `variables` | Named variables; each requires `units` and `description` |
| `data` | Values with either dates or geographic coordinates (see below) |

Optional top-level fields: `variant` (defaults to `default`; use distinct IDs for warm/cold or other distinct products) and `metadata` (any relevant scientific context). Other top-level keys are not accepted.

## 2. Time series or summary

A time series or summary contains a list of records. Each record includes `date` and a value for every declared variable, which may be null. Use ISO YYYY-MM-DD dates, increasing and unique. Dates identify the beginning of an interval; `period_end` is inclusive and optional for daily, weekly, monthly and annual intervals (default: same day, six days later, end of calendar month, or December 31 respectively). For monthly/annual records, start on the first day of the month/year. For seasonal records, supply `period_end`. Irregular records default to one day unless `period_end` is given. `period` resolution represents a single whole-window record with `date` equal to `period.start`, and inferred `period_end` equal to `period.end`. Intervals must not overlap or extend outside `period`.

You may omit unobserved regular periods or include explicit nulls. Neither means zero; the API should show gaps rather than interpolate them. An empty list indicates no delivered records. Use `summary` for stoplights, annual statistics or other period summaries; it has the same record structure as `timeseries`.

**Synthetic example (monthly pH):**

```json
{
  "schema_version": "1.0.0",
  "indicator": "ocean_acidification",
  "product_type": "timeseries",
  "region": "example:california_current",
  "source": "Synthetic demonstration (not observed data)",
  "period": {"start": "2026-01-01", "end": "2026-12-31"},
  "temporal_resolution": "monthly",
  "primary_variable": "ph",
  "variables": {
    "ph": {"units": "1", "description": "Monthly pH on the total scale"}
  },
  "data": [
    {"date": "2026-01-01", "ph": 8.06},
    {"date": "2026-02-01", "ph": 8.03},
    {"date": "2026-03-01", "ph": null}
  ]
}
```

## 3. Map

Use `product_type: "map"` and `temporal_resolution: "period"`. The `data` object has four fields: `latitude`, `longitude`, `longitude_convention`, and `values`. Coordinates are latitude/longitude cell centers in WGS84 geographic degrees (EPSG:4326), sorted strictly increasing with regular spacing on each axis. Longitudes must follow `-180_to_180` (−180 inclusive, 180 exclusive) or `0_to_360` (0 inclusive, 360 exclusive). Use the latter where needed to avoid the antimeridian seam. The map resolution is inferred, not fixed; latitude and longitude spacing may differ. Reorder values with coordinates, not independently.

`values` contains one 2-D array per declared variable in `[latitude][longitude]` order. Its dimensions must match the coordinate lengths. Do not supply additional shape/CRS fields. Map period can span one day through many years.

**Synthetic example (long-term SST trend):**

```json
{
  "schema_version": "1.0.0",
  "indicator": "sst_trend",
  "product_type": "map",
  "region": "meus:global",
  "source": "Synthetic demonstration (not observed data)",
  "period": {"start": "1982-01-01", "end": "2026-12-31"},
  "temporal_resolution": "period",
  "primary_variable": "trend",
  "variables": {
    "trend": {"units": "degC decade-1", "description": "Long-term SST trend"}
  },
  "data": {
    "latitude": [30.125, 30.375],
    "longitude": [-120.375, -120.125],
    "longitude_convention": "-180_to_180",
    "values": {"trend": [[0.31, 0.24], [0.28, null]]}
  }
}
```

## 4. Variables and scientific context

- Use snake_case variable names (not `date` or `period_end`). Give each meaningful units, e.g. `degC`, `km2`, `days`, `count`, or `1` for dimensionless quantities. Use JSON numbers by default. Optional `data_type` can be `number`, `integer`, `string`, or `boolean`. Never encode missing values as strings, NaN, or sentinel numbers; use `null`.
- To represent a category, include `categories` in its variable definition (each item has a `value`, `label`, and optional hex `color`). Use a matching `data_type`. Example: `{"units":"1","description":"Historical category","data_type":"integer","categories":[{"value":-1,"label":"Low"},{"value":0,"label":"Typical"}]}`. Category codes must appear in the mapping; do not infer them from anomaly magnitude.
- `metadata` is optional; add only useful context. For example: `{"climatology":"1991-2020","method":"Area-weighted mean","threshold_sigma":1.26}`. Do not invent climatologies for indicators without one. Optional variable-level `metadata` can specify a method, instrument or uncertainty convention.
- If actual represented data coverage is different from the intended reporting period, include `metadata.coverage` with inclusive `start`/`end` when known (example: a year-to-date map). Coverage refers to the represented primary output intervals, not individual source sampling times. Record-based coverage can usually be derived from non-null primary records; raw source coverage/counts can be described separately. Do not claim unavailable observations. Keep native sources and optional detailed methods separately.

## 5. Delivery and validation

- Use consistent canonical region and indicator IDs. Region names and boundaries can live in a shared registry; do not equate different boundaries. One indicator/region/product type/variant/period per file. Use a distinct indicator or `variant` to distinguish separate products with otherwise identical identity.
- Suggested filename: `<region_namespace>__<region_id>__<indicator>__<variant>__<product_type>__<start>__<end>.json`. Use `default` if variant is omitted. The API reads identity from content, not filenames. Keep delivery JSONs separate from figures, raw data, and other JSONs. Version folder: `json_products/v1.0.0/`.
- The API should select a reader by `product_type` and use `variables` and `primary_variable` to discover what can be plotted. Dates, grids, variables and types are strict; methods and ancillary metadata are flexible.
- This draft supports regional records and rectilinear maps. Point observations, trajectories, vector geometries, depth profiles and subdaily timestamps need a separately agreed product format. Do not force them into an unsuitable raster or series.

Validate before ingesting:

```bash
pip install jsonschema
python validate_meus_json.py path/to/product.json
python validate_meus_json.py path/to/delivery_folder/
```

The companion JSON Schema checks structure; the validator also checks date intervals, declared variables, value types, category codes and grid shape/coordinates. See the schema's synthetic examples for a stoplight summary. `--self-test` exercises valid and invalid examples. R and other producers can submit JSON to the same central validator without running Python locally.

**Status:** draft for team review, December 22, 2026. Version 1.0.0 is the proposed first release. Earlier prototype files use a different format and must be re-exported; no scientific calculations need to change.
