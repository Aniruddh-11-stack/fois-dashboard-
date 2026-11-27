# 🚆 FOIS Data Dashboard & Extractor

A robust Streamlit application to **automate data extraction** from the Indian Railways FOIS website and **visualize** freight operations data on an interactive dashboard.

## 🌟 Features

### 1. Data Extractor 📥
-   **Multi-Zone Support**: Queue up multiple zones (e.g., CR, ECO, NR) to extract sequentially.
-   **Combined Data**: Automatically consolidates data from all selected zones into a single `fois_data.xlsx`.
-   **Smart Querying**:
    -   **Outstanding ODR(s)**
    -   **Matured Indents** (Last 7, 15, or 30 days).
-   **Resilient Automation**:
    -   Uses **Selenium** with extended timeouts (up to 10 minutes) for slow FOIS servers.
    -   Interactive CAPTCHA handling.

### 2. Interactive Dashboard 📊
-   **Geographic Map**: Visualizes loading stations (`STTN FROM`) on an India map.
    -   *includes custom coordinates for sidings like MGPV, MUAT, etc.*
-   **Trend Analysis**:
    -   **Monthly/Daily Trends**: Auto-switches view based on data range.
    -   **Delivery Timeline**: Multi-line chart tracking matured indents by Commodity or Consignee.
-   **Key Metrics**: Track Outstanding vs. Matured indents.
-   **Duplicate Checker**: Identify potential duplicate entries in raw data.

## 🌐 Web Dashboard (Vercel)
Live at https://fois-dashboard.vercel.app. It is a static page (`web/index.html`) with the dashboard only; run the extractor locally and upload its Excel file.

- The Excel file is read in the browser. The page has no code to upload it.
- Libraries load from jsDelivr and SheetJS; map tiles load from OpenStreetMap.
- Station coordinates come from `station_coordinates_PLACEHOLDER.csv`. Redeploy after editing it. Station codes and coordinates must not contain commas.
- `vercel.json` holds the build settings.

## 🛠️ Technology Stack
-   **Python 3.8+**
-   **Streamlit**: Web Interface.
-   **Selenium**: Automation.
-   **Pandas**: Data Manipulation.
-   **Plotly & Folium**: Visualization.

## 🚀 How to Run Locally

1.  **Clone the repository**:
    ```bash
    git clone https://github.com/YOUR_USERNAME/fois-data-extractor.git
    cd fois-data-extractor
    ```

2.  **Install Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Run the App**:
    ```bash
    streamlit run app.py
    ```

4.  **Usage**:
    -   **Data Extractor**: Select Zones -> Start -> Enter CAPTCHAs -> Download Data.
    -   **Dashboard**: Switch via Sidebar -> View Maps & Trends.

## 💡 Best Practices
-   **Extraction**: For large zones, use **"Last 7 Days"** or **"Last 15 Days"** to prevent timeouts.
-   **Data Loading**: The dashboard copies the Excel file to a temp location, so you can keep `fois_data.xlsx` open while running the app!

## ⚠️ Note
This tool is for internal use to facilitate data access. Please respect the FOIS website's usage policies.
