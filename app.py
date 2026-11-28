"""
SmartBin Live - Smart Waste Bin Monitoring Dashboard (CHRIST University)
Run:  streamlit run app.py
"""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from data_utils import load_campus_data

# ------------------------------------------------------------------
# 1. PAGE SETUP + STYLE
# ------------------------------------------------------------------
st.set_page_config(page_title="SmartBin Live", page_icon="🗑️", layout="wide")

PERIODS = {"Last 24 hours": 24, "Last 3 days": 72, "Last 7 days": 168}
COLORS = {"Normal": "#2ecc71", "Warning": "#f39c12", "Critical": "#e74c3c"}
ICONS = {"Normal": "🟢", "Warning": "🟡", "Critical": "🔴"}
START_INDEX = 24  # replay starts after 24 hours of history
NO_BAR = {"displayModeBar": False}

# Custom CSS (semi-transparent colours so it works in light and dark theme)
st.markdown(
    """
<style>
.block-container {padding-top: 1.5rem; padding-bottom: 2rem;}
footer {visibility: hidden;}
button[data-baseweb="tab"] {font-size: 1rem; font-weight: 600;}

.hero {background: linear-gradient(120deg,#0f9d58 0%,#16a085 55%,#1e88a8 100%);
  color: #fff; padding: 22px 28px; border-radius: 16px; display: flex;
  justify-content: space-between; align-items: center; flex-wrap: wrap;
  gap: 12px; margin-bottom: 18px;}
.hero-title {font-size: 1.9rem; font-weight: 700; line-height: 1.2;}
.hero-sub {font-size: 0.95rem; opacity: 0.9; margin-top: 4px;}
.hero-right {text-align: right;}
.badge {background: rgba(255,255,255,0.22); padding: 6px 14px; border-radius: 999px;
  font-weight: 600; font-size: 0.85rem; display: inline-block;}

.kpi-grid {display: grid; grid-template-columns: repeat(auto-fit,minmax(170px,1fr));
  gap: 14px; margin-bottom: 18px;}
.kpi {background: rgba(128,128,128,0.10); border: 1px solid rgba(128,128,128,0.25);
  border-radius: 14px; padding: 14px 16px;}
.kpi-top {display: flex; justify-content: space-between; align-items: center;}
.kpi-label {font-size: 0.78rem; opacity: 0.75; text-transform: uppercase; letter-spacing: 0.04em;}
.kpi-icon {font-size: 1.3rem;}
.kpi-value {font-size: 2rem; font-weight: 700; line-height: 1.2; margin-top: 4px;}
.kpi-sub {font-size: 0.8rem; opacity: 0.9; min-height: 1.1em;}

.banner {padding: 12px 18px; border-radius: 12px; margin-bottom: 16px; font-weight: 500;}
.banner-red {background: rgba(231,76,60,0.15); border: 1px solid rgba(231,76,60,0.5);}
.banner-green {background: rgba(46,204,113,0.15); border: 1px solid rgba(46,204,113,0.5);}

.section-title {font-size: 1.1rem; font-weight: 600; margin: 6px 0 10px;}

.zone-grid {display: grid; grid-template-columns: repeat(auto-fit,minmax(190px,1fr)); gap: 12px;}
.zone {background: rgba(128,128,128,0.10); border: 1px solid rgba(128,128,128,0.25);
  border-radius: 14px; padding: 14px 16px;}
.zone-top {display: flex; justify-content: space-between; margin-bottom: 10px;}
.zone-top span {opacity: 0.7; font-size: 0.8rem;}
.bar {height: 10px; border-radius: 6px; background: rgba(128,128,128,0.25); overflow: hidden;}
.bar-fill {height: 100%; border-radius: 6px;}
.zone-bottom {display: flex; justify-content: space-between; margin-top: 10px; font-size: 0.85rem;}
.legend span {margin-right: 18px;}
</style>
""",
    unsafe_allow_html=True,
)


def kpi_card(icon, label, value, sub, color):
    return (
        f'<div class="kpi" style="border-top:4px solid {color}">'
        f'<div class="kpi-top"><span class="kpi-label">{label}</span>'
        f'<span class="kpi-icon">{icon}</span></div>'
        f'<div class="kpi-value">{value}</div><div class="kpi-sub">{sub}</div></div>'
    )


def zone_tile(zone, avg, n_bins, n_alerts, color):
    note = f"⚠️ {n_alerts} alert(s)" if n_alerts else "✅ All OK"
    return (
        f'<div class="zone"><div class="zone-top"><b>{zone}</b><span>{n_bins} bins</span></div>'
        f'<div class="bar"><div class="bar-fill" style="width:{avg:.0f}%;background:{color}"></div></div>'
        f'<div class="zone-bottom"><span style="color:{color}"><b>{avg:.0f}%</b> full</span>'
        f"<span>{note}</span></div></div>"
    )


# ------------------------------------------------------------------
# 2. DATA LOADING  (cached = loaded only once)
# ------------------------------------------------------------------
@st.cache_data
def load_data():
    return load_campus_data("campus_sample.csv")


df, source = load_data()
times = df["timestamp"].drop_duplicates().sort_values().to_numpy()


def get_status(value: float, threshold: int) -> str:
    if value >= threshold:
        return "Critical"
    if value >= threshold - 20:
        return "Warning"
    return "Normal"


# ------------------------------------------------------------------
# 3. SIDEBAR  (filters / controls)
# ------------------------------------------------------------------
st.sidebar.title("🗑️ SmartBin Live")
st.sidebar.caption(f"Data: {source}")

st.sidebar.subheader("Filters")
zones = st.sidebar.multiselect(
    "Campus zone", sorted(df["zone"].unique()), default=sorted(df["zone"].unique())
)
period = st.sidebar.selectbox("Period", list(PERIODS), index=1)
threshold = st.sidebar.slider("Alert threshold (%)", 50, 95, 80, step=5)

st.sidebar.subheader("Live replay")
playing = st.sidebar.toggle("▶ Play", value=True)
speed = st.sidebar.select_slider("Update every (seconds)", [2, 3, 5, 10], value=3)

if "idx" not in st.session_state:  # session_state = the app's memory
    st.session_state.idx = min(START_INDEX, len(times) - 1)
if st.sidebar.button("↺ Restart replay"):
    st.session_state.idx = min(START_INDEX, len(times) - 1)


# ------------------------------------------------------------------
# 4. LIVE DASHBOARD  (a fragment re-runs by itself every few seconds)
# ------------------------------------------------------------------
run_every = speed if playing else None


@st.fragment(run_every=run_every)
def dashboard():
    # Move the replay clock one step forward
    if playing:
        st.session_state.idx = (st.session_state.idx + 1) % len(times)
    now = pd.Timestamp(times[st.session_state.idx])

    # Data up to "now" for the selected zones
    hist = df[(df["timestamp"] <= now) & (df["zone"].isin(zones))]
    if hist.empty:
        st.warning("No data for the selected zones.")
        return

    win = hist[hist["timestamp"] >= now - pd.Timedelta(hours=PERIODS[period])]
    latest = hist.groupby("bin_id").tail(1).copy()  # newest reading of each bin
    latest["status"] = latest["fill_level"].apply(lambda v: get_status(v, threshold))

    # ---- Hero banner ----
    state = "● LIVE" if playing else "⏸ PAUSED"
    st.markdown(
        '<div class="hero"><div>'
        '<div class="hero-title">🗑️ SmartBin Live</div>'
        '<div class="hero-sub">Real-time waste bin monitoring · CHRIST University</div></div>'
        f'<div class="hero-right"><span class="badge">{state}</span>'
        f'<div class="hero-sub">🕒 {now:%d %b %Y, %I:%M %p}</div></div></div>',
        unsafe_allow_html=True,
    )

    # ---- Numbers used by the cards ----
    alerts = latest[latest["fill_level"] >= threshold].sort_values("fill_level", ascending=False)
    n_alerts = len(alerts)
    avg_fill = latest["fill_level"].mean()
    low_batt = int((latest["battery_level"] < 20).sum())
    prev = hist[hist["timestamp"] < now].groupby("bin_id").tail(1)
    delta = (avg_fill - prev["fill_level"].mean()) if not prev.empty else None

    if delta is None:
        delta_html = "&nbsp;"
    else:
        arrow, col = ("▲", "#e74c3c") if delta > 0 else ("▼", "#2ecc71")
        delta_html = f'<span style="color:{col}">{arrow} {abs(delta):.1f}% vs previous hour</span>'

    # ---- Alert banner ----
    if n_alerts:
        names = ", ".join(alerts["bin_id"].head(5)) + ("..." if n_alerts > 5 else "")
        st.markdown(
            f'<div class="banner banner-red">🚨 <b>{n_alerts} bin(s)</b> above {threshold}% '
            f"need collection: {names}</div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div class="banner banner-green">✅ All bins are below the {threshold}% alert level.</div>',
            unsafe_allow_html=True,
        )

    # ---- KPI cards ----
    st.markdown(
        '<div class="kpi-grid">'
        + kpi_card("🗑️", "Total bins", len(latest), f"in {latest['zone'].nunique()} zones", "#3498db")
        + kpi_card("🚨", "Alerts", n_alerts, f"above {threshold}%", "#e74c3c" if n_alerts else "#2ecc71")
        + kpi_card("📊", "Average fill", f"{avg_fill:.0f}%", delta_html, COLORS[get_status(avg_fill, threshold)])
        + kpi_card("♻️", "Overflow", f"{latest['overflow_kg'].sum():.1f} kg", "estimated", "#9b59b6")
        + kpi_card("🔋", "Low battery", low_batt, "sensors below 20%", "#f39c12" if low_batt else "#2ecc71")
        + "</div>",
        unsafe_allow_html=True,
    )

    # Pop-up when new alerts appear
    if n_alerts > st.session_state.get("prev_alerts", 0):
        st.toast(f"{n_alerts} bin(s) above {threshold}%", icon="🚨")
    st.session_state.prev_alerts = n_alerts

    # ---- Tabs ----
    tab1, tab2, tab3, tab4 = st.tabs(["📊 Overview", "🗺️ Map", "📈 Trends", "🚨 Alerts"])

    # ============ TAB 1: OVERVIEW ============
    with tab1:
        left, right = st.columns([2, 3])

        with left:
            st.markdown('<div class="section-title">Campus fill level</div>', unsafe_allow_html=True)
            gauge = go.Figure(
                go.Indicator(
                    mode="gauge+number",
                    value=avg_fill,
                    number={"suffix": "%"},
                    gauge={
                        "axis": {"range": [0, 100]},
                        "bar": {"color": COLORS[get_status(avg_fill, threshold)]},
                        "steps": [
                            {"range": [0, threshold - 20], "color": "rgba(46,204,113,0.25)"},
                            {"range": [threshold - 20, threshold], "color": "rgba(243,156,18,0.25)"},
                            {"range": [threshold, 100], "color": "rgba(231,76,60,0.25)"},
                        ],
                        "threshold": {"line": {"color": "#e74c3c", "width": 4}, "thickness": 0.8, "value": threshold},
                    },
                )
            )
            gauge.update_layout(height=260, margin=dict(t=30, b=10, l=30, r=30))
            st.plotly_chart(gauge, width="stretch", config=NO_BAR, key="gauge")

        with right:
            st.markdown('<div class="section-title">Zone overview</div>', unsafe_allow_html=True)
            zs = latest.groupby("zone").agg(
                avg=("fill_level", "mean"),
                bins=("bin_id", "count"),
                alerts=("fill_level", lambda s: int((s >= threshold).sum())),
            ).reset_index()
            tiles = "".join(
                zone_tile(r.zone, r.avg, r.bins, r.alerts, COLORS[get_status(r.avg, threshold)])
                for r in zs.itertuples()
            )
            st.markdown(f'<div class="zone-grid">{tiles}</div>', unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            st.markdown('<div class="section-title">Bin status</div>', unsafe_allow_html=True)
            counts = latest["status"].value_counts().reset_index()
            counts.columns = ["status", "bins"]
            donut = px.pie(counts, names="status", values="bins", hole=0.6,
                           color="status", color_discrete_map=COLORS)
            donut.update_layout(height=280, margin=dict(t=10, b=10, l=10, r=10))
            st.plotly_chart(donut, width="stretch", config=NO_BAR, key="donut")

        with c2:
            st.markdown('<div class="section-title">Top 5 fullest bins</div>', unsafe_allow_html=True)
            top5 = latest.nlargest(5, "fill_level").sort_values("fill_level")
            bars = px.bar(top5, x="fill_level", y="bin_id", orientation="h", color="status",
                          color_discrete_map=COLORS, text="fill_level")
            bars.update_traces(texttemplate="%{x:.0f}%", textposition="inside")
            bars.update_layout(height=280, showlegend=False, margin=dict(t=10, b=10, l=10, r=10),
                               xaxis_range=[0, 100], xaxis_title=None, yaxis_title=None)
            st.plotly_chart(bars, width="stretch", config=NO_BAR, key="top5")

        st.markdown('<div class="section-title">Live bin status</div>', unsafe_allow_html=True)
        view = latest.sort_values("fill_level", ascending=False).copy()
        view["Status"] = view["status"].map(lambda s: f"{ICONS[s]} {s}")
        view = view[["bin_id", "zone", "fill_level", "battery_level", "Status"]].rename(
            columns={"bin_id": "Bin", "zone": "Zone", "fill_level": "Fill level", "battery_level": "Battery"}
        )
        st.dataframe(
            view,
            hide_index=True,
            width="stretch",
            column_config={
                "Fill level": st.column_config.ProgressColumn("Fill level", min_value=0, max_value=100, format="%.0f%%"),
                "Battery": st.column_config.ProgressColumn("Battery", min_value=0, max_value=100, format="%.0f%%"),
            },
        )

    # ============ TAB 2: MAP ============
    with tab2:
        st.markdown('<div class="section-title">Bin locations on campus</div>', unsafe_allow_html=True)
        map_df = latest.copy()
        map_df["color"] = map_df["status"].map(COLORS)
        map_df["size"] = 20 + map_df["fill_level"]
        st.map(map_df, latitude="lat", longitude="lon", color="color", size="size")
        st.markdown(
            '<div class="legend"><span>🟢 Normal</span><span>🟠 Warning</span>'
            "<span>🔴 Critical</span><span>(bigger dot = fuller bin)</span></div>",
            unsafe_allow_html=True,
        )

    # ============ TAB 3: TRENDS ============
    with tab3:
        chosen = st.selectbox("Select a bin", sorted(latest["bin_id"]), key="chosen_bin")
        one = win[win["bin_id"] == chosen]
        current = float(latest.loc[latest["bin_id"] == chosen, "fill_level"].iloc[0])

        # Simple "time to full" estimate from the last 6 readings
        recent = hist[hist["bin_id"] == chosen].tail(6)
        ttf = "-"
        if current >= 100:
            ttf = "Full now"
        elif len(recent) >= 2:
            hours = (recent["timestamp"].iloc[-1] - recent["timestamp"].iloc[0]).total_seconds() / 3600
            rate = (recent["fill_level"].iloc[-1] - recent["fill_level"].iloc[0]) / hours if hours > 0 else 0
            if rate > 0:
                ttf = f"~{(100 - current) / rate:.1f} h"

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Current fill", f"{current:.0f}%")
        m2.metric("Average (period)", f"{one['fill_level'].mean():.0f}%")
        m3.metric("Peak (period)", f"{one['fill_level'].max():.0f}%")
        m4.metric("Time to full", ttf)

        t1, t2 = st.columns(2)
        with t1:
            st.markdown(f'<div class="section-title">Fill level - {chosen}</div>', unsafe_allow_html=True)
            line = px.line(one, x="timestamp", y="fill_level")
            line.update_traces(line_color="#16a085", fill="tozeroy", fillcolor="rgba(22,160,133,0.15)")
            line.add_hline(y=threshold, line_dash="dash", line_color="#e74c3c",
                           annotation_text="Alert level", annotation_position="top left")
            line.update_layout(height=340, yaxis_range=[0, 100], xaxis_title=None,
                               yaxis_title="Fill %", margin=dict(t=10, b=10))
            st.plotly_chart(line, width="stretch", config=NO_BAR, key="trend")

        with t2:
            st.markdown('<div class="section-title">Peak waste hours (all bins)</div>', unsafe_allow_html=True)
            hourly = (
                win.assign(hour=win["timestamp"].dt.hour)
                .groupby("hour", as_index=False)["fill_level"].mean()
            )
            hourly["peak"] = hourly["fill_level"] == hourly["fill_level"].max()
            hb = px.bar(hourly, x="hour", y="fill_level", color="peak",
                        color_discrete_map={True: "#e67e22", False: "#16a085"})
            hb.update_layout(height=340, showlegend=False, xaxis_title="Hour of day",
                             yaxis_title="Avg fill %", margin=dict(t=10, b=10))
            st.plotly_chart(hb, width="stretch", config=NO_BAR, key="hourly")

    # ============ TAB 4: ALERTS ============
    with tab4:
        st.markdown('<div class="section-title">Collection priority (fullest first)</div>', unsafe_allow_html=True)
        if alerts.empty:
            st.success("All bins are below the alert threshold ✅")
        else:
            plan = alerts[["bin_id", "zone", "fill_level", "overflow_kg"]].copy()
            plan.insert(0, "Priority", range(1, len(plan) + 1))
            plan = plan.rename(columns={"bin_id": "Bin", "zone": "Zone",
                                        "fill_level": "Fill level", "overflow_kg": "Overflow (kg)"})
            st.dataframe(
                plan, hide_index=True, width="stretch",
                column_config={"Fill level": st.column_config.ProgressColumn(
                    "Fill level", min_value=0, max_value=100, format="%.0f%%")},
            )
            st.download_button("⬇ Download pickup list (CSV)", plan.to_csv(index=False),
                               file_name="collection_list.csv", mime="text/csv")

        with st.expander("🔋 Low battery sensors"):
            low = latest[latest["battery_level"] < 20][["bin_id", "zone", "battery_level"]]
            if low.empty:
                st.write("All sensor batteries are healthy.")
            else:
                st.dataframe(low, hide_index=True, width="stretch")


dashboard()
