# 🚆 FOIS Data Dashboard & Extractor

A Streamlit app that **pulls freight data from the Indian Railways FOIS portal** and turns it into an **interactive dashboard per consignee** (starting with UTCL, built to scale to all 175+ companies).

**What we are doing, in one line:** FOIS shows Outstanding ODRs and Matured Indents as raw HTML tables, one zone at a time. This app collects them for many zones in one go and answers, for each company: *how much did we order, how much was delivered, from which stations, for which commodities, and how long did supply take?*

```
FOIS portal ──► Data Extractor ──► fois_data.xlsx ──► Dashboard
(per zone,       (Selenium, you      (all zones         (filters, KPIs, map,
 CAPTCHA)         type the CAPTCHA)   combined)          timelines, SLAG, data)
```

> Screenshots below use **synthetic sample data** (`scripts/make_sample_data.py`) in the same 23-column format as the FOIS export, so they show the layout, not real figures.

---

## 📊 The Dashboard

### Filters & headline numbers
Pick a **consignee** (searchable, defaults to UTCL), an **indent status**, a **demand-date range** and **commodities** in the sidebar. Every chart and number on the page follows these filters.

The KPI row shows:

| KPI | Meaning |
|---|---|
| **Indents** | Unique ODR numbers. Each indent counts as 1, whatever its wagon count (spec 4.2) |
| **Matured** | Indents with `SUPPLIED UNTS > 0` (ordered **and** delivered) |
| **Outstanding** | Indents with `SUPPLIED UNTS = 0` (ordered, **not yet** delivered) |
| **Fulfilment rate** | Matured ÷ Indents |
| **Median lead time** | Days from `DEMAND DATE` to `SUPPLIED TIME`, matured indents only |

### 1. Overview: monthly demand trend
Indents per month split into matured and outstanding, plus the top commodities and top origin stations.

![Overview tab](docs/screenshots/after/01_Overview.png)

### 2. Station map: where the freight comes from
Each loading station (`STTN FROM`) is drawn on a map of India. **Bubble size = number of indents**, **colour = main commodity** (`CMDT`). Hover a bubble to see the station's full commodity mix. Stations that have no coordinates yet are listed beside the map. Add them to `station_coordinates_PLACEHOLDER.csv` and they appear on the map.

![Station map tab](docs/screenshots/after/02_Station_map.png)

### 3. Commodity timeline: what was delivered, and when
Matured indents over time, broken down by `RAKE CMDT`. Periods with no deliveries are shown as zero instead of being skipped. The chart groups by day, week or month depending on the date range, and you can switch between stacked bars and lines. Below it, **supply lead time by commodity** shows which commodities are delivered quickly and which wait longest.

![Commodity timeline tab](docs/screenshots/after/03_Commodity_timeline.png)

### 4. SLAG analysis *(draft, awaiting manager input)*
A first cut at the SLAG component (`SLAG`, `IS`, `GBFS`): matured vs outstanding counts, lead time, sourcing by station, and the individual records.

![SLAG analysis tab](docs/screenshots/after/04_SLAG_analysis.png)

### 5. Data: the rows behind the charts
The filtered records with readable dates, a toggle that shows only **potential duplicates** (same date, consignee, commodity and station), and a **CSV download**.

![Data tab](docs/screenshots/after/05_Data.png)

---

## 📥 The Data Extractor

- **Multiple zones in one run:** queue zones such as CR, ECO and NR, and they are fetched one after another.
- **Query types:** **Outstanding ODR(s)**, or **Matured Indents** for the last 7, 15 or 30 days.
- **CAPTCHA in the browser:** the app shows the FOIS page for each zone, you type the CAPTCHA, and it extracts the table.
- **One output file:** all zones are combined into `fois_data.xlsx`, which the dashboard reads, and you can download a workbook with one sheet per zone.
- **Long timeouts** (up to 10 minutes) for slow FOIS servers.

No extraction yet? Upload any FOIS Excel export from **Data source** in the dashboard sidebar.

---

## 🛠️ Technology Stack
- **Python 3.9+**
- **Streamlit** for the web interface
- **Selenium** for the FOIS automation
- **Pandas** for data processing
- **Plotly** for charts and the map

| File | Purpose |
|---|---|
| `app.py` | Navigation and the Data Extractor |
| `dashboard.py` | The dashboard (filters, KPIs, tabs) |
| `station_coordinates_PLACEHOLDER.csv` | Station code → latitude/longitude for the map |
| `scripts/make_sample_data.py` | Generates synthetic FOIS-shaped data for testing |
| `docs/DASHBOARD_REVIEW.md` | Before/after review of the dashboard redesign |

## 🚀 How to Run Locally

1. **Clone the repository:**
   ```bash
   git clone https://github.com/aniruddh-11-stack/fois-dashboard-.git
   ```
   ```bash
   cd fois-dashboard-
   ```

2. **Install the dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. *(Optional)* **Create sample data** to try the dashboard without FOIS access:
   ```bash
   python scripts/make_sample_data.py fois_data.xlsx
   ```

4. **Run the app:**
   ```bash
   streamlit run app.py
   ```

5. **Use it:**
   - **Dashboard:** pick a consignee in the sidebar and explore the tabs.
   - **Data Extractor:** select zones, click Start, enter each CAPTCHA, then download the data.

## 💡 Best Practices
- **Extraction:** for large zones, use **Last 7 Days** or **Last 15 Days** to avoid timeouts.
- **Data loading:** the dashboard reads the file's contents, so you can keep `fois_data.xlsx` open in Excel while the app runs.

## ⚠️ Note
This tool is for internal use to make FOIS data easier to access. Please respect the FOIS website's usage policies.
