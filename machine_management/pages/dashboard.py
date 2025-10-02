# pages/dashboard.py

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import sys
from pathlib import Path

# Add parent directory to path to import database module
sys.path.append(str(Path(__file__).parent.parent))
from database import get_engine

st.title("🏠 Dashboard Overview")

# --- Get Database Engine ---
engine = get_engine()

# --- Load Dashboard Data ---
@st.cache_data(ttl=30)
def load_dashboard_data():
    with engine.connect() as conn:
        machines = pd.read_sql("""
            SELECT machine, current_status, last_updated
            FROM machine_status
            ORDER BY machine
        """, conn)
        
        upcoming_bookings = pd.read_sql("""
            SELECT 
                mb.asset_code,
                am.asset_name as machine,
                mb.project,
                mb.start_time,
                mb.end_time,
                mb.status
            FROM machine_booking mb
            LEFT JOIN asset_master am ON mb.asset_code = am.asset_code
            WHERE mb.start_time >= CURRENT_TIMESTAMP
            AND mb.start_time <= CURRENT_TIMESTAMP + INTERVAL '7 days'
            AND mb.status != 'Cancelled'
            ORDER BY mb.start_time
            LIMIT 10
        """, conn)
        
        work_hours = pd.read_sql("""
            SELECT 
                asset_code,
                SUM(used_hours) as total_hours,
                COUNT(*) as usage_count
            FROM asset_usage_log
            WHERE usage_date >= CURRENT_DATE - INTERVAL '30 days'
            GROUP BY asset_code
            ORDER BY total_hours DESC
        """, conn)
        
        today_active = pd.read_sql("""
            SELECT 
                mb.asset_code,
                am.asset_name as machine,
                mb.project,
                mb.start_time,
                mb.end_time,
                mb.status
            FROM machine_booking mb
            LEFT JOIN asset_master am ON mb.asset_code = am.asset_code
            WHERE DATE(mb.start_time) = CURRENT_DATE
            AND mb.status != 'Cancelled'
            ORDER BY mb.start_time
        """, conn)
        
    return machines, upcoming_bookings, work_hours, today_active

# Load data
df_machines, df_upcoming, df_work_hours, df_today = load_dashboard_data()

# --- KPI Cards ---
st.subheader("📊 Real-time Overview")

col1, col2, col3, col4, col5 = st.columns(5)

status_count = df_machines['current_status'].value_counts()

with col1:
    st.metric("🟢 Working", status_count.get('Working', 0))

with col2:
    st.metric("🟡 Idle", status_count.get('Idle', 0))

with col3:
    st.metric("🔴 Maintenance", status_count.get('Maintenance', 0))

with col4:
    st.metric("📅 Today's Jobs", status_count.get('Working', 0))  # Changed this line to use Working count

with col5:
    st.metric("🔧 Total Machines", len(df_machines))

st.divider()

# --- Main Dashboard Layout ---
col_left, col_right = st.columns([1.5, 1])

with col_left:
    # Machine Status Overview
    st.subheader("🔧 Machine Status Overview")
    
    if not df_machines.empty:
        status_colors = {
            'Working': '🟢',
            'Idle': '🟡',
            'Maintenance': '🔴'
        }
        
        for _, row in df_machines.iterrows():
            status_icon = status_colors.get(row['current_status'], '⚪')
            col_a, col_b, col_c = st.columns([2, 2, 2])
            
            col_a.write(f"**{row['machine']}**")
            col_b.write(f"{status_icon} {row['current_status']}")
            col_c.caption(f"Updated: {pd.to_datetime(row['last_updated']).strftime('%H:%M')}")
    else:
        st.info("No machines registered")
    
    st.divider()
    
    # Today's Schedule (moved here)
    st.subheader("📋 Today's Schedule")
    
    if not df_today.empty:
        df_display = df_today.copy()
        df_display['start_time'] = pd.to_datetime(df_display['start_time']).dt.strftime('%Y-%m-%d %H:%M')
        df_display['end_time'] = pd.to_datetime(df_display['end_time']).dt.strftime('%Y-%m-%d %H:%M')
        
        st.dataframe(
            df_display[['machine', 'project', 'start_time', 'end_time', 'status']], 
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No bookings today")
        
    st.divider()
    
    # Upcoming Bookings
    st.subheader("📅 Upcoming Bookings (Next 7 Days)")
    
    if not df_upcoming.empty:
        df_display = df_upcoming.copy()
        df_display['start_time'] = pd.to_datetime(df_display['start_time']).dt.strftime('%Y-%m-%d %H:%M')
        df_display['end_time'] = pd.to_datetime(df_display['end_time']).dt.strftime('%Y-%m-%d %H:%M')
        
        st.dataframe(
            df_display[['machine', 'project', 'start_time', 'end_time', 'status']], 
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No upcoming bookings")

with col_right:
    # Remove Today's Schedule section from right column since it's moved
    pass

# --- Work Hours Summary ---
st.subheader("⏱️ Work Hours Summary (Last 30 Days)")

if not df_work_hours.empty:
    col1, col2 = st.columns(2)
    
    with col1:
        fig1 = px.bar(
            df_work_hours,
            x='asset_code',
            y='total_hours',
            title='Total Hours by Machine',
            labels={'asset_code': 'Machine', 'total_hours': 'Hours'},
            color='total_hours',
            color_continuous_scale='Blues'
        )
        fig1.update_layout(height=350, showlegend=False)
        st.plotly_chart(fig1, use_container_width=True)
    
    with col2:
        st.write("**Details**")
        summary_df = df_work_hours.copy()
        summary_df.columns = ['Machine', 'Total Hours', 'Usage Count']
        summary_df['Avg Hours/Use'] = (summary_df['Total Hours'] / summary_df['Usage Count']).round(2)
        st.dataframe(summary_df, use_container_width=True, hide_index=True)
else:
    st.info("No work hours logged in the last 30 days")

st.divider()

# --- Utilization Rate ---
if not df_work_hours.empty:
    st.subheader("📈 Machine Utilization Rate")
    
    standard_hours = 200
    df_work_hours['utilization_rate'] = (df_work_hours['total_hours'] / standard_hours * 100).round(2)
    
    cols = st.columns(min(len(df_work_hours), 4))
    
    for idx, (col, row) in enumerate(zip(cols, df_work_hours.itertuples())):
        with col:
            fig = go.Figure(go.Indicator(
                mode="gauge+number",
                value=row.utilization_rate,
                title={'text': row.asset_code},
                gauge={
                    'axis': {'range': [None, 100]},
                    'bar': {'color': "darkblue"},
                    'steps': [
                        {'range': [0, 50], 'color': "lightgray"},
                        {'range': [50, 80], 'color': "lightblue"},
                        {'range': [80, 100], 'color': "lightgreen"}
                    ],
                    'threshold': {
                        'line': {'color': "red", 'width': 4},
                        'thickness': 0.75,
                        'value': 90
                    }
                }
            ))
            fig.update_layout(height=250, margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig, use_container_width=True)

st.divider()
st.caption("💡 Tip: Navigate using the sidebar to access different modules")