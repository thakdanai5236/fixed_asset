# pages/work_hours_tracking.py

import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import text
from datetime import datetime, timedelta, time
import sys
from pathlib import Path

# Add parent directory to path to import database module
sys.path.append(str(Path(__file__).parent.parent))
from database import get_engine

st.title("⏱️ Work Hours Tracking")

# --- Get Database Engine ---
engine = get_engine()

# --- Load Data Functions ---
@st.cache_data(ttl=30)
def load_assets():
    """ดึงข้อมูลเครื่องจักรจาก asset_master"""
    with engine.connect() as conn:
        query = """
            SELECT DISTINCT 
                asset_code,
                asset_name,
                asset_type,
                ownership_type,
                serial_no,
                qty,
                unit
            FROM asset_master
            ORDER BY asset_code
        """
        try:
            df = pd.read_sql(query, conn)
            if df.empty:
                df = pd.DataFrame({
                    'asset_code': ['EXCAV', 'CRANE', 'BULLD', 'TRUCK'],
                    'asset_name': ['Excavator', 'Crane', 'Bulldozer', 'Truck'],
                    'asset_type': ['Heavy Equipment', 'Heavy Equipment', 'Heavy Equipment', 'Heavy Equipment'],
                    'ownership_type': ['Own', 'Own', 'Own', 'Own'],
                    'serial_no': ['SN001', 'SN002', 'SN003', 'SN004'],
                    'qty': [1, 1, 1, 1],
                    'unit': ['Unit', 'Unit', 'Unit', 'Unit']
                })
        except:
            df = pd.DataFrame(columns=['asset_code', 'asset_name', 'asset_type', 'ownership_type', 'serial_no', 'qty', 'unit'])
    return df

@st.cache_data(ttl=30)
def load_projects():
    """ดึงข้อมูลโครงการจาก asset_location"""
    with engine.connect() as conn:
        query = """
            SELECT DISTINCT 
                project_code,
                project_name
            FROM asset_location
            WHERE project_code IS NOT NULL
            ORDER BY project_code
        """
        try:
            df = pd.read_sql(query, conn)
            if df.empty:
                df = pd.DataFrame({
                    'project_code': ['PJ001', 'PJ002', 'PJ003'],
                    'project_name': ['Project 1', 'Project 2', 'Project 3']
                })
        except:
            df = pd.DataFrame(columns=['project_code', 'project_name'])
    return df

@st.cache_data(ttl=30)
def load_usage_logs(date_filter=None):
    """ดึงข้อมูลการใช้งานจาก asset_usage_log"""
    with engine.connect() as conn:
        query = """
            SELECT 
                ul.id,
                ul.asset_code,
                am.asset_name,
                am.ownership_type,
                ul.project_code,
                al.project_name,
                ul.used_by_code,
                ul.usage_date,
                ul.start_time,
                ul.end_time,
                ul.used_hours
            FROM asset_usage_log ul
            LEFT JOIN asset_master am ON ul.asset_code = am.asset_code
            LEFT JOIN asset_location al ON ul.project_code = al.project_code
        """
        
        if date_filter:
            query += f" WHERE ul.usage_date >= '{date_filter}'"
        
        query += " ORDER BY ul.usage_date DESC, ul.start_time DESC"
        
        try:
            df = pd.read_sql(query, conn)
        except:
            df = pd.DataFrame(columns=[
                'id', 'asset_code', 'asset_name', 'ownership_type', 'project_code',
                'project_name', 'used_by_code', 'usage_date', 'start_time', 
                'end_time', 'used_hours'
            ])
    return df

def calculate_hours(start_time, end_time):
    if isinstance(start_time, str):
        start_time = datetime.strptime(start_time, '%H:%M:%S').time()
    if isinstance(end_time, str):
        end_time = datetime.strptime(end_time, '%H:%M:%S').time()
    
    start_dt = datetime.combine(datetime.today(), start_time)
    end_dt = datetime.combine(datetime.today(), end_time)
    
    if end_dt < start_dt:
        end_dt += timedelta(days=1)
    
    duration = end_dt - start_dt
    hours = duration.total_seconds() / 3600
    return round(hours, 2)

# --- Load Data ---
df_assets = load_assets()
df_projects = load_projects()

# Sidebar Filters
st.sidebar.header("🔍 Filters")
date_range = st.sidebar.date_input(
    "Date Range",
    value=(datetime.now().date() - timedelta(days=30), datetime.now().date()),
    max_value=datetime.now().date()
)

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
    df_logs = load_usage_logs(start_date)
    # Convert usage_date to date for comparison
    df_logs = df_logs[pd.to_datetime(df_logs['usage_date']).dt.date <= end_date]
else:
    df_logs = load_usage_logs()

# Filter by asset
selected_assets = st.sidebar.multiselect(
    "Machines",
    options=df_assets['asset_code'].tolist() if not df_assets.empty else [],
    default=None
)

if selected_assets:
    df_logs = df_logs[df_logs['asset_code'].isin(selected_assets)]

# --- Dashboard Statistics ---
st.subheader("📊 Overview")

col1, col2, col3, col4 = st.columns(4)

with col1:
    total_hours = df_logs['used_hours'].sum() if not df_logs.empty else 0
    st.metric("Total Hours", f"{total_hours:,.2f} hrs")

with col2:
    total_records = len(df_logs)
    st.metric("Records", f"{total_records:,}")

with col3:
    active_machines = df_logs['asset_code'].nunique() if not df_logs.empty else 0
    st.metric("Active Machines", active_machines)

with col4:
    active_projects = df_logs['project_code'].nunique() if not df_logs.empty else 0
    st.metric("Active Projects", active_projects)

# --- Add New Record ---
st.subheader("➕ Log Work Hours")

with st.expander("Enter Data", expanded=False):
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if df_assets.empty:
            st.warning("No machines in database")
            asset_code = st.text_input("Asset Code")
        else:
            asset_options = [f"{row['asset_code']} - {row['asset_name']} ({row['ownership_type']})" 
                           for _, row in df_assets.iterrows()]
            selected_asset = st.selectbox("Machine", asset_options)
            asset_code = selected_asset.split(' - ')[0] if selected_asset else None
    
    with col2:
        if df_projects.empty:
            project_code = st.text_input("Project Code")
        else:
            project_options = [f"{row['project_code']} - {row['project_name']}" 
                             for _, row in df_projects.iterrows()]
            selected_project = st.selectbox("Project", project_options)
            project_code = selected_project.split(' - ')[0] if selected_project else None
    
    with col3:
        used_by_code = st.text_input("Used By (e.g., EMP001)")
    
    col4, col5, col6 = st.columns(3)
    
    with col4:
        usage_date = st.date_input("Date", value=datetime.now().date())
    
    with col5:
        start_time_log = st.time_input("Start Time", value=time(8, 0))
    
    with col6:
        end_time_log = st.time_input("End Time", value=time(17, 0))
    
    if start_time_log and end_time_log:
        preview_hours = calculate_hours(start_time_log, end_time_log)
        st.info(f"⏱️ Work Hours: **{preview_hours} hours**")
    
    if st.button("💾 Save", type="primary", use_container_width=True):
        if not asset_code or not project_code:
            st.error("Fill all required fields")
        else:
            used_hours = calculate_hours(start_time_log, end_time_log)
            
            if used_hours <= 0:
                st.error("End time must be after start time")
            else:
                with engine.begin() as conn:
                    conn.execute(text("""
                        INSERT INTO asset_usage_log 
                        (asset_code, project_code, used_by_code, usage_date, 
                         start_time, end_time, used_hours)
                        VALUES (:ac, :pc, :ubc, :ud, :st, :et, :uh)
                    """), {
                        "ac": asset_code,
                        "pc": project_code,
                        "ubc": used_by_code or None,
                        "ud": usage_date,
                        "st": start_time_log,
                        "et": end_time_log,
                        "uh": used_hours
                    })
                st.success("✅ Saved successfully!")
                st.cache_data.clear()
                st.rerun()

# --- Usage Logs Table ---
st.subheader("📋 Records")

if not df_logs.empty:
    display_df = df_logs.copy()
    display_df['usage_date'] = pd.to_datetime(display_df['usage_date']).dt.strftime('%d/%m/%Y')
    display_df['used_hours'] = display_df['used_hours'].apply(lambda x: f"{x:.2f}")
    
    cols_to_show = ['id', 'asset_code', 'asset_name', 'ownership_type', 'project_code', 
                    'project_name', 'usage_date', 'start_time', 'end_time', 'used_hours']
    
    st.dataframe(
        display_df[cols_to_show],
        use_container_width=True,
        hide_index=True
    )
    
    with st.expander("🗑️ Delete Record"):
        col1, col2 = st.columns([2, 1])
        with col1:
            delete_id = st.number_input("Enter ID to delete", min_value=1, step=1)
        with col2:
            st.write("")
            st.write("")
            if st.button("Delete", type="secondary"):
                with engine.begin() as conn:
                    result = conn.execute(
                        text("DELETE FROM asset_usage_log WHERE id = :id"),
                        {"id": delete_id}
                    )
                if result.rowcount > 0:
                    st.success("✅ Deleted")
                    st.cache_data.clear()
                    st.rerun()
                else:
                    st.error("❌ ID not found")
else:
    st.info("📭 No data yet - start logging work hours")

# --- Analytics ---
if not df_logs.empty:
    st.subheader("📈 Analytics")
    
    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 By Machine", 
        "📊 By Project", 
        "📊 By Ownership", 
        "📅 Daily Trend"
    ])
    
    with tab1:
        machine_hours = df_logs.groupby(['asset_code', 'asset_name'])['used_hours'].sum().reset_index()
        machine_hours = machine_hours.sort_values('used_hours', ascending=False)
        
        fig1 = px.bar(
            machine_hours,
            x='asset_name',
            y='used_hours',
            title='Total Hours by Machine',
            labels={'asset_name': 'Machine', 'used_hours': 'Hours'},
            color='used_hours',
            color_continuous_scale='Blues'
        )
        fig1.update_layout(height=400)
        st.plotly_chart(fig1, use_container_width=True)
        
        st.dataframe(
            machine_hours.rename(columns={
                'asset_code': 'Code',
                'asset_name': 'Machine',
                'used_hours': 'Total Hours'
            }),
            use_container_width=True,
            hide_index=True
        )
    
    with tab2:
        project_hours = df_logs.groupby(['project_code', 'project_name'])['used_hours'].sum().reset_index()
        project_hours = project_hours.sort_values('used_hours', ascending=False)
        
        fig2 = px.pie(
            project_hours,
            values='used_hours',
            names='project_name',
            title='Hours Distribution by Project',
            hole=0.4
        )
        fig2.update_traces(textposition='inside', textinfo='percent+label')
        fig2.update_layout(height=400)
        st.plotly_chart(fig2, use_container_width=True)
        
        st.dataframe(
            project_hours.rename(columns={
                'project_code': 'Code',
                'project_name': 'Project',
                'used_hours': 'Total Hours'
            }),
            use_container_width=True,
            hide_index=True
        )
    
    with tab3:
        if 'ownership_type' in df_logs.columns:
            ownership_hours = df_logs.groupby('ownership_type')['used_hours'].sum().reset_index()
            
            col1, col2 = st.columns(2)
            
            with col1:
                fig3 = px.pie(
                    ownership_hours,
                    values='used_hours',
                    names='ownership_type',
                    title='Usage by Ownership Type',
                    color_discrete_map={'Own': '#2ecc71', 'Rented': '#e74c3c'}
                )
                fig3.update_layout(height=350)
                st.plotly_chart(fig3, use_container_width=True)
            
            with col2:
                st.write("**Summary**")
                for _, row in ownership_hours.iterrows():
                    percentage = (row['used_hours']/ownership_hours['used_hours'].sum()*100)
                    st.metric(
                        f"{row['ownership_type']}",
                        f"{row['used_hours']:.2f} hrs",
                        f"{percentage:.1f}%"
                    )
    
    with tab4:
        daily_hours = df_logs.groupby('usage_date')['used_hours'].sum().reset_index()
        daily_hours['usage_date'] = pd.to_datetime(daily_hours['usage_date'])
        daily_hours = daily_hours.sort_values('usage_date')
        
        fig4 = px.line(
            daily_hours,
            x='usage_date',
            y='used_hours',
            title='Daily Work Hours Trend',
            labels={'usage_date': 'Date', 'used_hours': 'Hours'},
            markers=True
        )
        fig4.update_layout(height=400)
        st.plotly_chart(fig4, use_container_width=True)

# --- Export ---
st.subheader("📥 Export Data")
if not df_logs.empty:
    col1, col2 = st.columns(2)
    
    with col1:
        csv = df_logs.to_csv(index=False).encode('utf-8-sig')
        st.download_button(
            label="💾 Download CSV",
            data=csv,
            file_name=f"work_hours_{datetime.now().strftime('%Y%m%d')}.csv",
            mime="text/csv",
            use_container_width=True
        )
    
    with col2:
        summary = f"""Work Hours Report
Date Range: {date_range[0]} to {date_range[1] if len(date_range) == 2 else 'present'}

Total Hours: {df_logs['used_hours'].sum():.2f} hrs
Total Records: {len(df_logs)}
Active Machines: {df_logs['asset_code'].nunique()}
Active Projects: {df_logs['project_code'].nunique()}
"""
        st.download_button(
            label="📄 Download Summary",
            data=summary,
            file_name=f"summary_{datetime.now().strftime('%Y%m%d')}.txt",
            mime="text/plain",
            use_container_width=True
        )

st.divider()
st.caption("💡 Connected to Neon PostgreSQL | Auto-refresh every 30 seconds")