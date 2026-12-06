"""Redesigned FOIS dashboard view.

Called from app.py via ``render_dashboard()``. Kept separate from the Selenium
extractor so the dashboard can be developed and tested on its own.
"""
from __future__ import annotations

import os
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------------------------
# Visual tokens
# ---------------------------------------------------------------------------
# Categorical slots in fixed order (CVD-validated order; never cycled).
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
OTHER = "#a3a3a3"
INK = "#191919"
INK_2 = "#666666"
GRID = "#ececec"
STATUS_COLORS = {"Matured": SERIES[0], "Outstanding": SERIES[1]}

MAX_LINE_SERIES = 7   # + "Other" = 8 slots
MAX_MAP_SERIES = 3    # scatter/map: only the first 3 slots separate well all-pairs

DATA_FILE = "fois_data.xlsx"
COORD_FILE = "station_coordinates_PLACEHOLDER.csv"
SLAG_CODES = {"SLAG", "IS", "GBFS", "BFS"}

DATE_FORMATS = [
    "%d-%m-%y", "%d-%m-%Y",
    "%d-%m-%y %H:%M", "%d-%m-%Y %H:%M",
    "%d-%m-%y %H:%M:%S", "%d-%m-%Y %H:%M:%S",
]


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------
def _parse_dates(s: pd.Series) -> pd.Series:
    """FOIS dates are DD-MM-YY; try explicit formats before any guessing."""
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    txt = s.astype(str).str.strip()
    txt = txt.where(~txt.isin(["", "nan", "NaT", "None"]))
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    for fmt in DATE_FORMATS:
        todo = out.isna() & txt.notna()
        if not todo.any():
            break
        out.loc[todo] = pd.to_datetime(txt[todo], format=fmt, errors="coerce")
    todo = out.isna() & txt.notna()
    if todo.any():  # e.g. Excel already stored a real datetime -> ISO text
        out.loc[todo] = pd.to_datetime(txt[todo], errors="coerce", format="mixed", dayfirst=True)
    return out


@st.cache_data(show_spinner="Reading FOIS data…")
def _read_excel(raw: bytes) -> pd.DataFrame:
    from io import BytesIO

    df = pd.read_excel(BytesIO(raw))
    if "DVSN" not in [str(c).strip() for c in df.columns]:
        df = pd.read_excel(BytesIO(raw), header=1)
    df.columns = [str(c).strip() for c in df.columns]
    df = df.loc[:, ~df.columns.str.startswith("Unnamed")]

    for col in ["OTSG", "SUPPLIED UNTS", "INDENTED 8W", "UNTS"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)
    for col in ["DEMAND DATE", "SUPPLIED TIME", "REGN DATE"]:
        if col in df.columns:
            df[col] = _parse_dates(df[col])
    for col in ["CNSG", "CONSIGNEE", "STTN FROM", "CMDT", "RAKE CMDT"]:
        if col in df.columns:
            df[col] = df[col].astype(str).str.strip()

    # Spec 7.4: Outstanding = SUPPLIED UNTS == 0, Matured = SUPPLIED UNTS > 0
    if "SUPPLIED UNTS" in df.columns:
        df["STATUS"] = np.where(df["SUPPLIED UNTS"] > 0, "Matured", "Outstanding")
    else:
        df["STATUS"] = "Unknown"
    if {"SUPPLIED TIME", "DEMAND DATE"} <= set(df.columns):
        lead = (df["SUPPLIED TIME"] - df["DEMAND DATE"]).dt.days
        df["LEAD DAYS"] = lead.where((df["STATUS"] == "Matured") & (lead >= 0))
    return df


def load_data(source) -> pd.DataFrame | None:
    """Accepts a file path or a Streamlit UploadedFile."""
    try:
        if isinstance(source, str):
            if not os.path.exists(source):
                return None
            with open(source, "rb") as fh:  # read bytes; works while Excel has it open
                raw = fh.read()
        else:
            raw = source.getvalue()
        return _read_excel(raw)
    except Exception as exc:  # surface the reason instead of failing silently
        st.error(f"Could not read the FOIS file: {exc}")
        return None


@st.cache_data
def _load_coords(path: str, mtime: float) -> dict:
    if not os.path.exists(path):
        return {}
    c = pd.read_csv(path)
    return {str(r["Station Code"]).strip(): (r["Latitude"], r["Longitude"], r.get("Station Name", ""))
            for _, r in c.iterrows()}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def count_indents(df: pd.DataFrame) -> int:
    """Spec 4.2: one indent = 1, regardless of wagon count."""
    return int(df["ODR NO"].nunique()) if "ODR NO" in df.columns else len(df)


def _agg_count(df: pd.DataFrame, by: list[str], name: str = "Indents") -> pd.DataFrame:
    if "ODR NO" in df.columns:
        return df.groupby(by, observed=True)["ODR NO"].nunique().reset_index(name=name)
    return df.groupby(by, observed=True).size().reset_index(name=name)


def _color_map(series: pd.Series, n: int) -> dict:
    """Rank once on the consignee's full data so filters never repaint survivors."""
    top = series.value_counts().index[:n].tolist()
    cmap = {k: SERIES[i] for i, k in enumerate(top)}
    cmap["Other"] = OTHER
    return cmap


def _fold(series: pd.Series, cmap: dict) -> pd.Series:
    return series.where(series.isin(cmap.keys()), "Other")


def _style(fig: go.Figure, height: int = 360, legend: bool = True) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=INK, size=13),
        hoverlabel=dict(bgcolor="white", font_color=INK, bordercolor=GRID),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title_text="",
                    font=dict(color=INK_2)),
        bargap=0.25,
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID, tickfont=dict(color=INK_2), title_font=dict(color=INK_2))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont=dict(color=INK_2), title_font=dict(color=INK_2))
    return fig


def _int_axis(fig: go.Figure, axis: str, max_val: float) -> None:
    """Counts are whole numbers - never show 0.5 ticks."""
    upd = fig.update_xaxes if axis == "x" else fig.update_yaxes
    upd(tickformat=",d", rangemode="tozero", **({"dtick": 1} if max_val <= 8 else {}))


def _month_index(start: pd.Timestamp, end: pd.Timestamp) -> pd.PeriodIndex:
    return pd.period_range(start.to_period("M"), end.to_period("M"), freq="M")


def _css():
    st.markdown(
        """
        <style>
          .block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1400px;}
          [data-testid="stMetric"] {background: #fff;}
          [data-testid="stMetricLabel"] p {color: #666; font-size: .82rem; text-transform: uppercase; letter-spacing: .04em;}
          [data-testid="stMetricValue"] {font-size: 1.9rem; font-weight: 600;}
          .fois-sub {color:#666; margin-top:-.6rem; margin-bottom: 1rem; font-size: .95rem;}
          .fois-pill {display:inline-block; padding:2px 10px; border-radius:999px; background:#eef4fd;
                      color:#1b64be; font-size:.8rem; font-weight:600; margin-left:.5rem; vertical-align:middle;}
          .fois-draft {background:#fff4e5; color:#8a4b00;}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Main view
# ---------------------------------------------------------------------------
def render_dashboard():
    _css()

    # ---- Data source ------------------------------------------------------
    with st.sidebar.expander("Data source", expanded=not os.path.exists(DATA_FILE)):
        uploaded = st.file_uploader("Upload FOIS Excel (.xlsx)", type=["xlsx"],
                                    help="Overrides fois_data.xlsx for this session.")
    if uploaded is not None:
        data, source_label = load_data(uploaded), uploaded.name
    elif os.path.exists(DATA_FILE):
        data = load_data(DATA_FILE)
        updated = datetime.fromtimestamp(os.path.getmtime(DATA_FILE)).strftime("%d %b %Y, %H:%M")
        source_label = f"{DATA_FILE} · updated {updated}"
    else:
        data, source_label = None, None

    if data is None or data.empty:
        st.title("FOIS Freight Dashboard")
        st.info("No data yet. Run the **Data Extractor**, or upload a FOIS Excel file "
                "from **Data source** in the sidebar.")
        return

    # ---- Filters ----------------------------------------------------------
    cons_col = next((c for c in ["CNSG", "CONSIGNEE"] if c in data.columns), None)
    st.sidebar.markdown("### Filters")
    if cons_col:
        consignees = sorted(data[cons_col].dropna().unique())
        options = ["All consignees"] + consignees
        default = options.index("UTCL") if "UTCL" in options else 0
        consignee = st.sidebar.selectbox("Consignee", options, index=default,
                                         help="Type to search all consignee codes.")
    else:
        consignee = "All consignees"
        st.sidebar.warning("No CNSG / CONSIGNEE column - showing all data.")

    base = data if consignee == "All consignees" else data[data[cons_col] == consignee]

    status = st.sidebar.segmented_control("Indent status", ["All", "Matured", "Outstanding"],
                                          default="All") or "All"

    dates = base["DEMAND DATE"].dropna() if "DEMAND DATE" in base.columns else pd.Series(dtype="datetime64[ns]")
    if not dates.empty:
        dmin, dmax = dates.min().date(), dates.max().date()
        picked = st.sidebar.date_input("Demand date", (dmin, dmax), min_value=dmin, max_value=dmax,
                                       format="DD/MM/YYYY")
    else:
        picked = ()

    cmdt_col = "CMDT" if "CMDT" in base.columns else ("RAKE CMDT" if "RAKE CMDT" in base.columns else None)
    sel_cmdt = []
    if cmdt_col:
        sel_cmdt = st.sidebar.multiselect("Commodity", sorted(base[cmdt_col].dropna().unique()),
                                          placeholder="All commodities")

    df = base
    if status != "All":
        df = df[df["STATUS"] == status]
    if isinstance(picked, (tuple, list)) and len(picked) == 2:
        lo, hi = pd.Timestamp(picked[0]), pd.Timestamp(picked[1]) + pd.Timedelta(days=1)
        df = df[(df["DEMAND DATE"] >= lo) & (df["DEMAND DATE"] < hi)]
    if sel_cmdt:
        df = df[df[cmdt_col].isin(sel_cmdt)]

    # Stable colour maps for this consignee (independent of the other filters)
    cmdt_cmap_map = _color_map(base[cmdt_col], MAX_MAP_SERIES) if cmdt_col else {}
    rake_col = "RAKE CMDT" if "RAKE CMDT" in base.columns else cmdt_col
    rake_cmap = _color_map(base[rake_col], MAX_LINE_SERIES) if rake_col else {}

    # ---- Header -----------------------------------------------------------
    st.title("FOIS Freight Dashboard")
    span = ""
    if not df.empty and "DEMAND DATE" in df.columns and df["DEMAND DATE"].notna().any():
        span = f" · {df['DEMAND DATE'].min():%b %Y} – {df['DEMAND DATE'].max():%b %Y}"
    who = consignee if consignee != "All consignees" else f"All {len(data[cons_col].unique()) if cons_col else ''} consignees"
    st.markdown(f"<div class='fois-sub'><b>{who}</b>{span} · {len(df):,} records · {source_label}</div>",
                unsafe_allow_html=True)

    if df.empty:
        st.warning("No records match the current filters.")
        return

    # ---- KPI row ----------------------------------------------------------
    matured = df[df["STATUS"] == "Matured"]
    outstanding = df[df["STATUS"] == "Outstanding"]
    n_all, n_mat, n_out = count_indents(df), count_indents(matured), count_indents(outstanding)
    lead = matured["LEAD DAYS"].dropna() if "LEAD DAYS" in matured.columns else pd.Series(dtype=float)

    k = st.columns(5)
    k[0].metric("Indents", f"{n_all:,}", help="Unique ODR numbers - each indent counts once, whatever its wagon count.", border=True)
    k[1].metric("Matured", f"{n_mat:,}", help="SUPPLIED UNTS > 0", border=True)
    k[2].metric("Outstanding", f"{n_out:,}", help="SUPPLIED UNTS = 0", border=True)
    k[3].metric("Fulfilment rate", f"{(n_mat / n_all * 100 if n_all else 0):.0f}%", border=True)
    k[4].metric("Median lead time", f"{lead.median():.0f} days" if not lead.empty else "–",
                help="SUPPLIED TIME − DEMAND DATE, matured indents only.", border=True)

    tabs = st.tabs(["Overview", "Station map", "Commodity timeline", "SLAG analysis", "Data"])

    # ---- Overview (Component 2) -------------------------------------------
    with tabs[0]:
        left, right = st.columns([3, 2], gap="large")
        with left:
            st.markdown("##### Monthly demand")
            st.caption("Indents per month by demand date, split by status (1 indent = 1, not wagon count).")
            if "DEMAND DATE" in df.columns and df["DEMAND DATE"].notna().any():
                m = df.dropna(subset=["DEMAND DATE"]).assign(Month=lambda x: x["DEMAND DATE"].dt.to_period("M"))
                t = _agg_count(m, ["Month", "STATUS"])
                idx = pd.MultiIndex.from_product(
                    [_month_index(m["DEMAND DATE"].min(), m["DEMAND DATE"].max()), ["Matured", "Outstanding"]],
                    names=["Month", "STATUS"])
                t = t.set_index(["Month", "STATUS"]).reindex(idx, fill_value=0).reset_index()
                t["Month"] = t["Month"].dt.to_timestamp()
                fig = px.bar(t, x="Month", y="Indents", color="STATUS", color_discrete_map=STATUS_COLORS,
                             category_orders={"STATUS": ["Matured", "Outstanding"]})
                fig.update_traces(marker_line_color="white", marker_line_width=1,
                                  hovertemplate="%{x|%b %Y}<br>%{y} indents<extra>%{fullData.name}</extra>")
                fig.update_xaxes(title=None, dtick="M3", tickformat="%b\n%Y")
                fig.update_yaxes(title=None)
                _int_axis(fig, "y", t.groupby("Month")["Indents"].sum().max())
                st.plotly_chart(_style(fig, 380), width="stretch")
        with right:
            st.markdown("##### Top commodities")
            st.caption(f"Indents by {cmdt_col}.")
            if cmdt_col:
                c = _agg_count(df, [cmdt_col]).sort_values("Indents", ascending=False).head(10)
                fig = px.bar(c.iloc[::-1], x="Indents", y=cmdt_col, orientation="h", text="Indents")
                fig.update_traces(marker_color=SERIES[0], textposition="outside", cliponaxis=False,
                                  textfont_color=INK_2, hovertemplate="%{y}: %{x} indents<extra></extra>")
                fig.update_xaxes(visible=False)
                fig.update_yaxes(title=None, gridcolor="rgba(0,0,0,0)")
                st.plotly_chart(_style(fig, 380, legend=False), width="stretch")

        st.markdown("##### Top origin stations")
        if "STTN FROM" in df.columns:
            s = _agg_count(df, ["STTN FROM", "STATUS"])
            order = s.groupby("STTN FROM")["Indents"].sum().sort_values(ascending=False).head(12).index
            s = s[s["STTN FROM"].isin(order)]
            fig = px.bar(s, x="STTN FROM", y="Indents", color="STATUS", color_discrete_map=STATUS_COLORS,
                         category_orders={"STTN FROM": list(order), "STATUS": ["Matured", "Outstanding"]})
            fig.update_traces(marker_line_color="white", marker_line_width=1,
                              hovertemplate="%{x}<br>%{y} indents<extra>%{fullData.name}</extra>")
            fig.update_xaxes(title=None)
            fig.update_yaxes(title=None)
            _int_axis(fig, "y", s.groupby("STTN FROM")["Indents"].sum().max())
            st.plotly_chart(_style(fig, 300), width="stretch")

    # ---- Map (Component 1) --------------------------------------------------
    with tabs[1]:
        st.markdown("##### Origin stations (STTN FROM)")
        st.caption("Bubble size = indents. Colour = main commodity loaded at the station "
                   f"(top {MAX_MAP_SERIES} {cmdt_col} for this consignee; the rest are grouped as Other).")
        coords = _load_coords(COORD_FILE, os.path.getmtime(COORD_FILE) if os.path.exists(COORD_FILE) else 0)
        if "STTN FROM" in df.columns and cmdt_col:
            g = _agg_count(df, ["STTN FROM", cmdt_col])
            stn = g.groupby("STTN FROM").agg(Indents=("Indents", "sum")).reset_index()
            dom = g.sort_values("Indents", ascending=False).drop_duplicates("STTN FROM").set_index("STTN FROM")[cmdt_col]
            mix = g.sort_values("Indents", ascending=False).groupby("STTN FROM").apply(
                lambda x: ", ".join(f"{a} {b}" for a, b in zip(x[cmdt_col], x["Indents"])), include_groups=False)
            stn["Main commodity"] = _fold(stn["STTN FROM"].map(dom), cmdt_cmap_map)
            stn["Mix"] = stn["STTN FROM"].map(mix)
            stn["lat"] = stn["STTN FROM"].map(lambda x: coords.get(x, (None,))[0])
            stn["lon"] = stn["STTN FROM"].map(lambda x: coords.get(x, (None, None))[1])
            stn["Name"] = stn["STTN FROM"].map(lambda x: coords.get(x, (None, None, ""))[2] or x)
            plot = stn.dropna(subset=["lat", "lon"])
            missing = stn[stn["lat"].isna()].sort_values("Indents", ascending=False)

            mcol, scol = st.columns([3, 1], gap="large")
            with mcol:
                if not plot.empty:
                    fig = px.scatter_map(
                        plot, lat="lat", lon="lon", size="Indents", size_max=34,
                        color="Main commodity", color_discrete_map=cmdt_cmap_map,
                        category_orders={"Main commodity": list(cmdt_cmap_map.keys())},
                        custom_data=["STTN FROM", "Name", "Indents", "Mix"],
                        zoom=4, center={"lat": 22.5, "lon": 80.5}, map_style="carto-positron")
                    fig.update_traces(hovertemplate="<b>%{customdata[0]}</b> · %{customdata[1]}<br>"
                                                    "%{customdata[2]} indents<br>%{customdata[3]}<extra></extra>")
                    fig.update_layout(height=560, margin=dict(l=0, r=0, t=0, b=0),
                                      legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0, title_text=""))
                    st.plotly_chart(fig, width="stretch")
                else:
                    st.warning("None of these stations have coordinates yet.")
            with scol:
                mapped = int(plot["Indents"].sum()) if not plot.empty else 0
                total = int(stn["Indents"].sum())
                st.metric("Indents on map", f"{mapped:,} / {total:,}", border=True)
                if not missing.empty:
                    st.markdown(f"**{len(missing)} stations without coordinates**")
                    st.dataframe(missing[["STTN FROM", "Indents"]], hide_index=True, height=300,
                                 width="stretch")
                    st.caption(f"Add them to `{COORD_FILE}` to plot them.")
        else:
            st.warning("Columns STTN FROM / CMDT are missing.")

    # ---- Commodity timeline (Component 3) ------------------------------------
    with tabs[2]:
        st.markdown("##### Matured indents by commodity")
        mt = matured.copy()
        tcol = "SUPPLIED TIME" if "SUPPLIED TIME" in mt.columns and mt["SUPPLIED TIME"].notna().any() else "DEMAND DATE"
        if mt.empty or tcol not in mt.columns or mt[tcol].isna().all():
            st.info("No matured indents in the current selection.")
        else:
            mt = mt.dropna(subset=[tcol])
            span_days = (mt[tcol].max() - mt[tcol].min()).days
            freq, label = ("D", "day") if span_days < 45 else (("W-MON", "week") if span_days < 180 else ("M", "month"))
            st.caption(f"Indents supplied per {label} by {rake_col} (date = {tcol}). "
                       f"Top {MAX_LINE_SERIES} commodities for this consignee are shown; the rest are grouped as Other. "
                       "Click a legend entry to hide it, double-click to isolate it.")
            mt["Commodity"] = _fold(mt[rake_col], rake_cmap)
            mt["Period"] = mt[tcol].dt.to_period(freq)
            t = _agg_count(mt, ["Period", "Commodity"])
            periods = pd.period_range(mt["Period"].min(), mt["Period"].max(), freq=freq)
            present = [c for c in rake_cmap if c in t["Commodity"].unique()]
            idx = pd.MultiIndex.from_product([periods, present], names=["Period", "Commodity"])
            t = t.set_index(["Period", "Commodity"]).reindex(idx, fill_value=0).reset_index()  # zero-fill gaps
            t["Date"] = t["Period"].dt.start_time
            sparse = t["Indents"].max() <= 3
            form = st.segmented_control("Chart", ["Stacked bars", "Lines"],
                                        default="Stacked bars" if sparse else "Lines",
                                        key="timeline_form", label_visibility="collapsed") or "Lines"
            if form == "Lines":
                fig = px.line(t, x="Date", y="Indents", color="Commodity", color_discrete_map=rake_cmap,
                              category_orders={"Commodity": present}, markers=len(periods) <= 40)
                fig.update_traces(line_width=2, marker_size=8,
                                  hovertemplate="%{y}<extra>%{fullData.name}</extra>")
                ymax = t["Indents"].max()
            else:
                fig = px.bar(t[t["Indents"] > 0], x="Date", y="Indents", color="Commodity",
                             color_discrete_map=rake_cmap, category_orders={"Commodity": present})
                fig.update_traces(marker_line_color="white", marker_line_width=1,
                                  hovertemplate="%{y}<extra>%{fullData.name}</extra>")
                ymax = t.groupby("Date")["Indents"].sum().max()
            fig.update_layout(hovermode="x unified")
            fig.update_xaxes(title=None)
            fig.update_yaxes(title=None)
            _int_axis(fig, "y", ymax)
            st.plotly_chart(_style(fig, 420), width="stretch")

            if "LEAD DAYS" in mt.columns and mt["LEAD DAYS"].notna().any():
                st.markdown("##### Supply lead time by commodity")
                st.caption("Days from demand to supply, matured indents. Box = middle 50 %, line = median.")
                lt = mt.dropna(subset=["LEAD DAYS"])
                fig = px.box(lt, x="Commodity", y="LEAD DAYS", color="Commodity", color_discrete_map=rake_cmap,
                             category_orders={"Commodity": present}, points=False)
                fig.update_xaxes(title=None)
                fig.update_yaxes(title="days", rangemode="tozero")
                st.plotly_chart(_style(fig, 320, legend=False), width="stretch")

    # ---- SLAG (Component 4 - draft) ------------------------------------------
    with tabs[3]:
        st.markdown("##### SLAG sourcing <span class='fois-pill fois-draft'>Draft · awaiting manager input</span>",
                    unsafe_allow_html=True)
        is_slag = pd.Series(False, index=df.index)
        for col in ["CMDT", "RAKE CMDT"]:
            if col in df.columns:
                is_slag |= df[col].str.upper().isin(SLAG_CODES) | df[col].str.upper().str.contains("SLAG", na=False)
        slag = df[is_slag]
        if slag.empty:
            st.info("No SLAG indents (CMDT/RAKE CMDT = SLAG, IS, GBFS) in the current selection.")
        else:
            s_mat = slag[slag["STATUS"] == "Matured"]
            slead = s_mat["LEAD DAYS"].dropna() if "LEAD DAYS" in s_mat.columns else pd.Series(dtype=float)
            c = st.columns(4)
            c[0].metric("SLAG indents", count_indents(slag), border=True)
            c[1].metric("Matured", count_indents(s_mat), border=True)
            c[2].metric("Outstanding", count_indents(slag[slag["STATUS"] == "Outstanding"]), border=True)
            c[3].metric("Median lead time", f"{slead.median():.0f} days" if not slead.empty else "–", border=True)
            a, b = st.columns(2, gap="large")
            with a:
                st.caption("Indents by origin station and status")
                s = _agg_count(slag, ["STTN FROM", "STATUS"])
                order = s.groupby("STTN FROM")["Indents"].sum().sort_values().index
                fig = px.bar(s, y="STTN FROM", x="Indents", color="STATUS", orientation="h",
                             color_discrete_map=STATUS_COLORS,
                             category_orders={"STTN FROM": list(order)[::-1], "STATUS": ["Matured", "Outstanding"]})
                fig.update_traces(marker_line_color="white", marker_line_width=1)
                fig.update_xaxes(title=None)
                fig.update_yaxes(title=None)
                _int_axis(fig, "x", s.groupby("STTN FROM")["Indents"].sum().max())
                st.plotly_chart(_style(fig, 320), width="stretch")
            with b:
                st.caption("SLAG records")
                cols = [c for c in ["ODR NO", "STTN FROM", "RAKE CMDT", "DEMAND DATE", "SUPPLIED TIME", "STATUS", "LEAD DAYS"]
                        if c in slag.columns]
                st.dataframe(slag[cols].sort_values("DEMAND DATE", ascending=False), hide_index=True, height=320,
                             width="stretch",
                             column_config={"DEMAND DATE": st.column_config.DateColumn(format="DD MMM YYYY"),
                                            "SUPPLIED TIME": st.column_config.DateColumn(format="DD MMM YYYY")})

    # ---- Data ---------------------------------------------------------------
    with tabs[4]:
        top = st.columns([3, 1])
        show_dups = top[0].toggle("Show only potential duplicates (same date, consignee, commodity, station)")
        view = df
        if show_dups:
            keys = [c for c in ["DEMAND DATE", cons_col, "RAKE CMDT", "STTN FROM"] if c and c in df.columns]
            view = df[df.duplicated(subset=keys, keep=False)].sort_values(keys)
            st.caption(f"{len(view)} rows share the same {', '.join(keys)}.")
        top[1].download_button("Download CSV", view.to_csv(index=False).encode(), file_name="fois_filtered.csv",
                               mime="text/csv", width="stretch")
        date_cfg = {c: st.column_config.DatetimeColumn(format="DD MMM YYYY") for c in
                    ["DEMAND DATE", "REGN DATE", "SUPPLIED TIME"] if c in view.columns}
        st.dataframe(view, hide_index=True, width="stretch", height=560, column_config=date_cfg)
