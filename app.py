import streamlit as st
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select
import pandas as pd
import time
import os
import shutil
import subprocess
from io import BytesIO, StringIO
import plotly.express as px
import folium
from streamlit_folium import st_folium

# Try importing webdriver_manager for local compatibility
try:
    from webdriver_manager.chrome import ChromeDriverManager
    from webdriver_manager.core.os_manager import ChromeType
    HAS_WDM = True
except ImportError:
    HAS_WDM = False

# Page Config
st.set_page_config(page_title="FOIS Dashboard System", page_icon="🚆", layout="wide")

# --- Helper Functions for Selenium ---

def get_driver():
    """Initializes and returns a headless Chrome driver with Cloud support."""
    if 'driver' in st.session_state and st.session_state.driver:
        return st.session_state.driver

    options = Options()
    # options.add_argument("--headless") # Commented out for local debugging if visualization needed
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--disable-features=VizDisplayCompositor")
    options.add_argument("--disable-features=NetworkService")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--page-load-strategy=none") 
    
    try:
        # 1. Streamlit Cloud (Linux) Strategy
        if os.path.exists("/usr/bin/chromium") and os.path.exists("/usr/bin/chromedriver"):
            options.binary_location = "/usr/bin/chromium"
            options.add_argument("--headless=new") 
            service = Service("/usr/bin/chromedriver")
            driver = webdriver.Chrome(service=service, options=options)
        
        # 2. Local Strategy (Windows/Mac) using WebDriver Manager
        elif HAS_WDM:
            # st.toast("Using Webdriver Manager for Local Chrome...")
            try:
                driver_path = ChromeDriverManager().install()
                service = Service(driver_path)
                driver = webdriver.Chrome(service=service, options=options)
            except Exception as e:
                st.error(f"WDM Error: {e}")
                driver = webdriver.Chrome(options=options)
            
        # 3. Fallback (PATH)
        else:
            driver = webdriver.Chrome(options=options)
            
        driver.set_page_load_timeout(600) 
        driver.set_script_timeout(600)
        
        st.session_state.driver = driver
            
    except Exception as e:
        st.error(f"Error initializing driver: {e}")
        st.info("Troubleshooting: \n1. Update Chrome.\n2. Kill stuck chrome processes.")
        raise e
        
    return driver

def close_driver():
    if 'driver' in st.session_state and st.session_state.driver:
        try:
            st.session_state.driver.quit()
        except:
            pass
        st.session_state.driver = None

# --- Data Loading Helper ---
@st.cache_data
def load_data(file_path):
    """Loads and cleans FOIS data to DataFrame."""
    try:
        # Check if file exists
        if not os.path.exists(file_path):
            return None
            
        # Robust Read: Copy to temp file to avoid lock issues
        temp_file = f"temp_{int(time.time())}.xlsx"
        try:
            shutil.copy2(file_path, temp_file)
            read_path = temp_file
        except:
            read_path = file_path # Fallback to direct read

        try:
            # Read Excel - Try to handle potential multi-header issues
            df = pd.read_excel(read_path)
            if 'DVSN' not in df.columns:
                 df = pd.read_excel(read_path, header=1) # Try skipping one row
        finally:
            # Cleanup temp file
            if os.path.exists(temp_file):
                try:
                    os.remove(temp_file)
                except:
                    pass

        # Clean Column Names
        df.columns = [str(col).strip() for col in df.columns]
        
        # Numeric Conversion
        cols_to_numeric = ['OTSG', 'SUPPLIED UNTS', 'INDENTED 8W', 'UNTS']
        for col in cols_to_numeric:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0)
                
        # Date Parsing
        date_cols = ['DEMAND DATE', 'SUPPLIED TIME', 'REGN DATE']
        for col in date_cols:
            if col in df.columns:
                # Assuming DD-MM-YY or similar
                df[col] = pd.to_datetime(df[col], dayfirst=True, errors='coerce')

        return df
    except Exception as e:
        # st.error(f"Error loading data: {e}") # Suppress to avoid UI clutter, return None
        return None

# --- Main App Structure ---

st.sidebar.title("FOIS System")
app_mode = st.sidebar.radio("Navigate", ["Data Extractor", "Dashboard"])

# ==========================
# MODE 1: DATA EXTRACTOR
# ==========================
if app_mode == "Data Extractor":
    st.title("🚆 FOIS Data Extractor (Multi-Zone)")
    st.markdown("""
    This tool automates data extraction from the [FOIS Website](https://www.fois.indianrail.gov.in/FOISWebPortal/pages/FWP_ODROtsgDtls.jsp).
    **Instructions:**
    1. Select Query Type and Zones.
    2. Click **Start Extraction**.
    3. For each zone, enter the CAPTCHA provided.
    4. Download the consolidated Excel file at the end.
    """)
    
    # --- Session State Management ---
    if 'processing_queue' not in st.session_state:
        st.session_state.processing_queue = []
    if 'extracted_data' not in st.session_state:
        st.session_state.extracted_data = {} # { "Zone_Key": df }
    if 'current_step' not in st.session_state:
        st.session_state.current_step = 'config' # config, processing, done
    if 'page_loaded_for_zone' not in st.session_state:
        st.session_state.page_loaded_for_zone = None
    if 'captcha_image' not in st.session_state:
        st.session_state.captcha_image = None

    # 1. Configuration Phase
    if st.session_state.current_step == 'config':
        st.subheader("1. Configuration")
        
        col1, col2 = st.columns(2)
        with col1:
            query_type = st.radio(
                "Select Query Type:",
                options=["Outstanding ODR(s)", "Matured Indents (Last 30 Days)"],
                index=0
            )
            
            # Period (Conditional)
            selected_period_val = None
            period_label = "N/A"
            if query_type == "Matured Indents (Last 30 Days)":
                period_days = st.radio(
                    "Select Period:",
                    options=["Last 7 Days", "Last 15 Days", "Last 30 Days"],
                    index=0
                )
                period_map = {"Last 7 Days": "7", "Last 15 Days": "15", "Last 30 Days": "30"}
                selected_period_val = period_map[period_days]
                period_label = period_days.replace(" ", "")

        with col2:
            zone_options = [
                "CR", "DFCR", "EC", "ECO", "ER", "KR", "NC", "NE", "NF", 
                "NPLR", "NR", "NW", "SC", "SE", "SEC", "SR", "SW", "WC", "WR"
            ]
            selected_zones = st.multiselect("Select Zones:", zone_options, default=["ECO"])

        if st.button("Start Extraction", type="primary"):
            if not selected_zones:
                st.error("Please select at least one zone.")
            else:
                # Initialize Queue
                queue = []
                for z in selected_zones:
                    queue.append({
                        "zone": z,
                        "type": query_type,
                        "period_val": selected_period_val,
                        "period_label": period_label
                    })
                
                st.session_state.processing_queue = queue
                st.session_state.extracted_data = {}
                st.session_state.current_step = 'processing'
                st.session_state.page_loaded_for_zone = None # Reset
                st.rerun()

    # 2. Processing Phase
    elif st.session_state.current_step == 'processing':
        
        if not st.session_state.processing_queue:
            st.session_state.current_step = 'done'
            st.rerun()
        
        current_task = st.session_state.processing_queue[0]
        curr_zone = current_task['zone']
        curr_type = current_task['type']
        
        st.info(f"Processing: **{curr_zone}** - {curr_type} ({len(st.session_state.processing_queue)} remaining)")
        
        driver = get_driver()
        # INCREASED TIMEOUT: FOIS can be slow. 20s -> 180s
        wait = WebDriverWait(driver, 180) 
        
        # Navigation Logic (Run only if not already loaded for this zone)
        if st.session_state.page_loaded_for_zone != curr_zone:
            with st.spinner(f"Loading page for {curr_zone}..."):
                try:
                    url = "https://www.fois.indianrail.gov.in/FOISWebPortal/pages/FWP_ODROtsgDtls.jsp"
                    driver.set_page_load_timeout(300) # Ensure page load doesn't time out easily
                    driver.get(url)  
                    
                    # A. Select Query Type
                    try:
                        if curr_type == "Outstanding ODR(s)":
                            selector = "input[value='ODR_RK_OTSG']"
                        else:
                            selector = "input[value='MATURED_INDENTS']"
                        
                        radio_btn = wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
                        if not radio_btn.is_selected():
                            radio_btn.click()
                            time.sleep(1)
                    except Exception as e:
                        st.warning(f"Could not select Query Type: {e}")

                    # B. Select Zone
                    try:
                        zone_dropdown = wait.until(EC.presence_of_element_located((By.TAG_NAME, "select")))
                        select = Select(zone_dropdown)
                        select.select_by_value(curr_zone)
                    except:
                        try:
                            select.select_by_visible_text(curr_zone)
                        except Exception as e:
                            st.error(f"Failed to select Zone {curr_zone}: {e}")

                    # C. Select Period
                    if current_task['period_val']:
                        try:
                            period_rad = driver.find_element(By.CSS_SELECTOR, f"input[name='Optn'][value='{current_task['period_val']}']")
                            if not period_rad.is_selected():
                                period_rad.click()
                        except Exception as e:
                            st.warning(f"Could not select Period: {e}")

                    # Screenshot
                    time.sleep(2)
                    st.session_state.captcha_image = driver.get_screenshot_as_png()
                    st.session_state.page_loaded_for_zone = curr_zone
                    
                except Exception as e:
                    st.error(f"Error loading page for {curr_zone}: {e}")
                    if st.button("Skip this Zone"):
                        st.session_state.processing_queue.pop(0)
                        st.session_state.page_loaded_for_zone = None
                        st.rerun()
                    st.stop()

        # Display Captcha & Form
        if st.session_state.captcha_image:
            col_img, col_form = st.columns([1, 1])
            with col_img:
                st.image(st.session_state.captcha_image, caption=f"CAPTCHA for {curr_zone}", use_container_width=True)
                if st.button("Refresh Page / New Captcha"):
                    st.session_state.page_loaded_for_zone = None
                    st.rerun()

            with col_form:
                with st.form(key=f"form_{curr_zone}"):
                    captcha_text = st.text_input("Enter CAPTCHA:", key=f"input_{curr_zone}")
                    submit_btn = st.form_submit_button("Extract Data")
                
                if submit_btn and captcha_text:
                    with st.spinner("Extracting..."):
                        try:
                            # 1. Fill Captcha
                            try:
                                try:
                                    captcha_box = driver.find_element(By.ID, "txtCaptcha")
                                except:
                                    captcha_box = driver.find_element(By.NAME, "txtCaptcha")
                                captcha_box.clear()
                                captcha_box.send_keys(captcha_text)
                            except:
                                inputs = driver.find_elements(By.CSS_SELECTOR, "input[type='text']")
                                if inputs:
                                    inputs[-1].send_keys(captcha_text)

                            # 2. Click Submit
                            try:
                                submit_btn_el = driver.find_element(By.XPATH, "//input[@type='button' and @value='Submit'] | //button[text()='Submit']")
                                submit_btn_el.click()
                            except:
                                driver.execute_script("arguments[0].click();", submit_btn_el)
                            
                            # 3. Wait & Extract
                            time.sleep(5)
                            
                            if "WE ARE UNABLE TO PROCESS YOUR REQUEST CURRENTLY" in driver.page_source:
                                st.error("Server Error. Please try again.")
                                st.session_state.page_loaded_for_zone = None # Force reload
                            else:
                                try:
                                    wait.until(EC.frame_to_be_available_and_switch_to_it((By.ID, "frmDtls")))
                                    wait.until(EC.presence_of_element_located((By.TAG_NAME, "table")))
                                    
                                    # Use page_source instead of execute_script for large DOMs to avoid timeouts
                                    html_content = driver.page_source
                                    dfs = pd.read_html(StringIO(html_content))
                                    
                                    target_df = None
                                    max_rows = 0
                                    for df in dfs:
                                        if df.shape[0] > max_rows:
                                            max_rows = df.shape[0]
                                            target_df = df
                                    
                                    if target_df is not None:
                                        st.success(f"Success! {target_df.shape[0]} rows.")
                                        
                                        # Store Data
                                        key = f"{curr_zone}_{'Matured' if current_task['period_val'] else 'Outstanding'}"
                                        if current_task['period_label'] != "N/A":
                                            key += f"_{current_task['period_label']}"
                                        
                                        st.session_state.extracted_data[key] = target_df
                                        
                                        # Save Cumulative to fois_data.xlsx for Dashboard Use
                                        output_file = "fois_data.xlsx"
                                        try:
                                            # Concatenate all current session data
                                            all_dfs = list(st.session_state.extracted_data.values())
                                            if all_dfs:
                                                combined_df = pd.concat(all_dfs, ignore_index=True)
                                                combined_df.to_excel(output_file, index=False)
                                        except Exception as e:
                                            print(f"Save Error: {e}")

                                        # Move to next
                                        st.session_state.processing_queue.pop(0)
                                        st.session_state.page_loaded_for_zone = None # Reset for next zone
                                        driver.switch_to.default_content() # Reset frame
                                        st.rerun()
                                    else:
                                        st.error("No data found. Captcha might be wrong.")
                                        st.session_state.page_loaded_for_zone = None # Force reload to get new captcha
                                        driver.switch_to.default_content()
                                        
                                except Exception as e:
                                    st.error(f"Table Extraction Failed: {e}")
                                    st.session_state.page_loaded_for_zone = None
                                    driver.switch_to.default_content()

                        except Exception as e:
                            st.error(f"Execution Error: {e}")

    # 3. Done Phase
    elif st.session_state.current_step == 'done':
        st.subheader("Extraction Complete ✅")
        st.balloons()
        
        if st.session_state.extracted_data:
            st.write("### Summary of Extracted Data")
            
            # Combine into Excel
            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                for sheet_name, df in st.session_state.extracted_data.items():
                    # Clean columns
                    try:
                        df.columns = [' '.join(map(str, col)).strip() if isinstance(col, tuple) else col for col in df.columns]
                    except:
                        pass
                    
                    # Excel sheets have max len 31
                    safe_sheet_name = sheet_name[:31]
                    df.to_excel(writer, sheet_name=safe_sheet_name, index=False)
                    st.write(f"- **{sheet_name}**: {len(df)} rows")
            
            output.seek(0)
            st.download_button(
                label="📥 Download Consolidated Excel",
                data=output,
                file_name="fois_multi_data.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary"
            )
        else:
            st.warning("No data was extracted.")
            
        if st.button("Start New Extraction"):
            st.session_state.current_step = 'config'
            st.session_state.extracted_data = {}
            st.session_state.processing_queue = []
            st.rerun()

        if st.button("Close Browser"):
            close_driver()

# ==========================
# MODE 2: DASHBOARD
# ==========================
elif app_mode == "Dashboard":
    st.title("📊 FOIS Dashboard")
    
    # 1. Load Data
    # Supports reading from generated file or upload
    data_file = "fois_data.xlsx"
    if not os.path.exists(data_file):
        st.info("No 'fois_data.xlsx' found on server. Please upload one or run Extractor first.")
        uploaded_file = st.file_uploader("Upload FOIS Excel File", type=['xlsx'])
        if uploaded_file:
            data = load_data(uploaded_file)
        else:
            data = None
    else:
        # Robust Read
        data = load_data(data_file)

    if data is not None:
        # --- Preprocessing ---
        # Consignee Filter (Use CNSG per user request)
        consignee_col = 'CNSG' if 'CNSG' in data.columns else 'CONSIGNEE'
        
        if consignee_col in data.columns:
            consignees = sorted(data[consignee_col].astype(str).unique())
            default_ix = consignees.index('UTCL') if 'UTCL' in consignees else 0
            selected_consignee = st.sidebar.selectbox("Filter by Consignee", ["All"] + consignees, index=default_ix + 1 if 'UTCL' in consignees else 0)
            
            if selected_consignee != "All":
                df_filtered = data[data[consignee_col] == selected_consignee].copy()
            else:
                df_filtered = data.copy()
        else:
            df_filtered = data.copy()
            st.sidebar.warning(f"Column '{consignee_col}'/CONSIGNEE not found. Showing all data.")

        st.metric("Total Records", len(df_filtered))

        # --- KPI Calculation ---
        # Logic: Outstanding = SUPPLIED UNTS == 0, Matured = SUPPLIED UNTS > 0
        if 'SUPPLIED UNTS' in df_filtered.columns:
            matured_df = df_filtered[df_filtered['SUPPLIED UNTS'] > 0]
            outstanding_df = df_filtered[df_filtered['SUPPLIED UNTS'] == 0]
        else:
            # Fallback
            matured_df = df_filtered
            outstanding_df = df_filtered
        
        # --- TABS ---
        tab1, tab2, tab3 = st.tabs(["🌎 Map View", "📈 Trend Analysis", "📋 Raw Data"])

        with tab1:
            st.subheader("Geographic Distribution (Station Origin)")
            
            # Load Station Coordinates
            coord_file = "station_coordinates_PLACEHOLDER.csv"
            if os.path.exists(coord_file):
                coords_df = pd.read_csv(coord_file)
                # Ensure keys are distinct
                station_map = dict(zip(coords_df['Station Code'], zip(coords_df['Latitude'], coords_df['Longitude'])))
            else:
                station_map = {}

            # Prepare Map Data
            if 'STTN FROM' in df_filtered.columns:
                group_col = 'RAKE CMDT' if 'RAKE CMDT' in df_filtered.columns else 'CMDT'
                map_data = df_filtered.groupby(['STTN FROM', group_col]).size().reset_index(name='Indents')
                
                # Add Coordinates
                map_data['lat'] = map_data['STTN FROM'].map(lambda x: station_map.get(x, (None, None))[0])
                map_data['lon'] = map_data['STTN FROM'].map(lambda x: station_map.get(x, (None, None))[1])
                
                # Filter out missing coords
                plot_data = map_data.dropna(subset=['lat', 'lon'])
                missing_stations = map_data[map_data['lat'].isna()]['STTN FROM'].unique()
                
                if len(missing_stations) > 0:
                     with st.expander(f"⚠️ Missing Coordinates for {len(missing_stations)} Stations"):
                         st.write(", ".join(missing_stations))
                         st.info("You can add these to 'station_coordinates_PLACEHOLDER.csv' to see them on the map.")

                if not plot_data.empty:
                    # Center on India
                    m = folium.Map(location=[22.5937, 78.9629], zoom_start=5, min_zoom=4, max_bounds=True)
                    
                    # Add Markers
                    for _, row in plot_data.iterrows():
                        folium.CircleMarker(
                            location=[row['lat'], row['lon']],
                            radius=5 + (row['Indents'] / 5), # Scale size (normalized)
                            popup=f"Station: {row['STTN FROM']}<br>Indents: {row['Indents']}<br>Cmdt: {row[group_col]}",
                            tooltip=f"{row['STTN FROM']} ({row['Indents']})",
                            color="blue" if 'COAL' in str(row[group_col]) else "green",
                            fill=True
                        ).add_to(m)
                    
                    st_folium(m, width=800, height=500)
                else:
                    st.warning("No mappable data found. Check missing coordinates.")
            else:
                st.warning("'STTN FROM' column missing.")


        with tab2:
            st.subheader("Detailed Analysis")
            col_a, col_b = st.columns(2)
            
            with col_a:
                st.markdown("#### Monthly Demand Trend")
                if 'DEMAND DATE' in df_filtered.columns:
                    # Logic Update: Count UNIQUE Indents if ODR NO exists, else count rows
                    count_col = 'ODR NO' if 'ODR NO' in df_filtered.columns else None
                    
                    if count_col:
                        # Count unique orders
                        trend_df = df_filtered.groupby(df_filtered['DEMAND DATE'].dt.to_period('M'))[count_col].nunique().reset_index(name='Indents')
                    else:
                        # Fallback: Count rows
                        trend_df = df_filtered.groupby(df_filtered['DEMAND DATE'].dt.to_period('M')).size().reset_index(name='Indents')
                        
                    trend_df['Month'] = trend_df['DEMAND DATE'].astype(str)
                    
                    fig_trend = px.line(trend_df, x='Month', y='Indents', title="Monthly Indents Trend (Unique Orders)" if count_col else "Monthly Indents Trend", markers=True)
                    st.plotly_chart(fig_trend, use_container_width=True)
            
            with col_b:
                st.markdown("#### Commodity Breakdown")
                cmdt_col = 'RAKE CMDT' if 'RAKE CMDT' in df_filtered.columns else 'CMDT'
                if cmdt_col in df_filtered.columns:
                    # Same logic: Count unique orders per commodity or rows
                    if 'ODR NO' in df_filtered.columns:
                         cmdt_counts = df_filtered.groupby(cmdt_col)['ODR NO'].nunique().reset_index()
                         cmdt_counts.columns = ['Commodity', 'Count']
                    else:
                         cmdt_counts = df_filtered[cmdt_col].value_counts().reset_index()
                         cmdt_counts.columns = ['Commodity', 'Count']
                         
                    fig_pie = px.pie(cmdt_counts, names='Commodity', values='Count', title="Indents by Commodity")
                    st.plotly_chart(fig_pie, use_container_width=True)

            st.markdown("#### Delivery Timeline (Multi-Line Chart)")
            # As per user request/image: Multi-line chart
            # Logic: Matured Indents (SUPPLIED UNTS > 0)
            
            time_col = 'SUPPLIED TIME' if 'SUPPLIED TIME' in matured_df.columns else 'DEMAND DATE'
            group_col = 'RAKE CMDT' if selected_consignee != "All" else consignee_col
            
            if not matured_df.empty and time_col in matured_df.columns:
                 # Check Date Range
                 min_date = matured_df[time_col].min()
                 max_date = matured_df[time_col].max()
                 
                 if pd.notnull(min_date) and pd.notnull(max_date):
                     delta_days = (max_date - min_date).days
                     
                     # If range < 60 days -> Daily, else Monthly
                     is_daily = delta_days < 60
                     
                     if is_daily:
                         period_col = matured_df[time_col].dt.date
                         title_suffix = "(Daily)"
                     else:
                         period_col = matured_df[time_col].dt.to_period('M')
                         title_suffix = "(Monthly)"
                     
                     # Group by Period and Dimension
                     # Use ODR NO for count if available
                     if 'ODR NO' in matured_df.columns:
                         time_df = matured_df.groupby([period_col, group_col])['ODR NO'].nunique().reset_index(name='Delivered')
                     else:
                         time_df = matured_df.groupby([period_col, group_col]).size().reset_index(name='Delivered')
                         
                     time_df['Time'] = time_df[time_col].astype(str)
                     
                     title = f"Delivery Trend by {'Commodity' if selected_consignee != 'All' else 'Consignee'} {title_suffix}"
                     fig_line = px.line(time_df, x='Time', y='Delivered', color=group_col, title=title, markers=True)
                     st.plotly_chart(fig_line, use_container_width=True)
                 else:
                     st.warning("Date range invalid for plotting.")
            else:
                 st.info("No matured indent data available for line chart.")
                 
        with tab3:
            st.subheader("Raw Data Table")
            
            # Duplicate Check Feature
            if st.checkbox("Show Potential Duplicates (Same Date, CNSG, Commodity)"):
                dup_cols = ['DEMAND DATE', consignee_col]
                if 'RAKE CMDT' in df_filtered.columns: dup_cols.append('RAKE CMDT')
                if 'STTN FROM' in df_filtered.columns: dup_cols.append('STTN FROM')
                
                dups = df_filtered[df_filtered.duplicated(subset=dup_cols, keep=False)].sort_values(by=dup_cols)
                if not dups.empty:
                    st.warning(f"Found {len(dups)} records with identical {', '.join(dup_cols)}")
                    st.dataframe(dups)
                else:
                    st.success("No duplicates found based on Date, Consignee, Commodity, Station.")
            
            st.dataframe(df_filtered)

    else:
        st.warning("No data loaded.")
