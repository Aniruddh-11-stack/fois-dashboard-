# Streamlit dashboard review & redesign

Screenshots were taken from the app running on **synthetic** data
(`scripts/make_sample_data.py`, 2,683 rows, same 23-column shape as the FOIS export).
They show the layout, not real FOIS figures.

## Before

| Data Extractor | Map | Trends | Raw data |
|---|---|---|---|
| ![](screenshots/before/01_extractor.png) | ![](screenshots/before/02_dashboard_map.png) | ![](screenshots/before/03_dashboard_trends.png) | ![](screenshots/before/04_dashboard_raw.png) |

## Bugs found (all fixed)

| # | Problem | Effect |
|---|---|---|
| 1 | `plotly`, `folium` and `streamlit-folium` were missing from `requirements.txt` | The app crashed on import on Streamlit Cloud |
| 2 | Upload passed an `UploadedFile` to `os.path.exists()` | It raised a `TypeError` that was swallowed, so **every upload silently loaded nothing** |
| 3 | The delivery timeline didn't fill months with no deliveries | Lines were drawn straight across empty months (e.g. Jul 2024 → Jan 2026), making up trends that weren't in the data |
| 4 | Map colours were `"blue" if 'COAL' in name else "green"`, on `RAKE CMDT` | Almost every marker came out green, there was no legend, and the spec asks for colour by `CMDT` |
| 5 | Plotly's default palette repeats colours | Pie/line charts had several commodities in the same colour (IMCL/CLNK, NCL/IS) |
| 6 | `selected_consignee` was only defined when a CNSG column existed | `NameError` on files without CNSG |
| 7 | KPIs: only "Total Records" was shown, although outstanding and matured were already computed | The key outstanding-vs-matured split was hidden |
| 8 | `DEMAND DATE` was parsed without a format | A per-row `dateutil` fallback with a warning, and DD-MM vs MM-DD could be ambiguous |
| 9 | Extractor: in the `except` branch, `submit_btn_el` could be undefined | `NameError` if the Submit button lookup failed |
| 10 | The raw table showed `00:00:00` on every date, and the map had a fixed 800 px width | Cosmetic |

## Redesign (`dashboard.py`)

- **Sidebar filters:** consignee (searchable, defaults to UTCL), indent status, demand-date range and commodity, plus an always-available upload under *Data source*.
- **Header:** names the consignee, date span, record count, source file and when it was last updated.
- **KPI row:** indents (unique ODR NO, so 1 indent = 1 per spec 4.2), matured, outstanding, fulfilment rate, and median lead time (supplied − demand).
- **Tabs**
  - *Overview:* monthly demand stacked by status with empty months set to zero, top commodities, and top origin stations.
  - *Station map:* Plotly map with bubble size = indents and colour = main commodity (top 3 + Other), a hover breakdown, and a "stations without coordinates" list.
  - *Commodity timeline:* matured indents by RAKE CMDT, with empty periods set to zero and the bucket chosen automatically (day/week/month). It defaults to stacked bars for sparse data; lines are a toggle. Also shows lead time by commodity.
  - *SLAG analysis:* draft of Component 4 (KPIs, station sourcing, records), marked as awaiting manager input.
  - *Data:* formatted dates, a duplicates toggle and CSV download.
- **Colours** follow each commodity within a consignee, so filtering never repaints the remaining series. The palette is a fixed, colour-blind-checked order, with "Other" in grey.

| Overview | Map | Timeline | SLAG | Data |
|---|---|---|---|---|
| ![](screenshots/after/01_Overview.png) | ![](screenshots/after/02_Station_map.png) | ![](screenshots/after/03_Commodity_timeline.png) | ![](screenshots/after/04_SLAG_analysis.png) | ![](screenshots/after/05_Data.png) |

## Further suggestions (not done)

1. **Station coordinates:** only 20 stations are mapped. Load the Indian Railways station master so the map shows every station.
2. **Storage per spec 3.2:** keep zone-wise and period-wise sheets with timestamps and deduplication. Right now `fois_data.xlsx` is overwritten on each run, and outstanding and matured rows get mixed together.
3. **Extractor UX:** add a progress bar across zones, read the CAPTCHA image element instead of a full-page screenshot, and close the driver automatically.
4. **Hosting:** Selenium/Chromium on Streamlit Cloud is fragile. Consider running extraction locally or on a schedule, and keep the hosted app dashboard-only.
