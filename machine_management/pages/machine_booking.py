# pages/machine_booking.py

import streamlit as st
import pandas as pd
import plotly.express as px
from sqlalchemy import text
from datetime import datetime, timedelta
import sys
from pathlib import Path

# Add parent directory to path to import database module
sys.path.append(str(Path(__file__).parent.parent))
from database import get_engine

st.title("📅 Machine Booking")

# --- Get Database Engine ---
engine = get_engine()

# --- Core Functions ---
@st.cache_data(ttl=30)
def load_data():
    with engine.connect() as conn:
        # Get bookings data
        bookings = pd.read_sql("""
            SELECT 
                mb.id,
                mb.asset_code,
                am.asset_name as machine,
                mb.project,
                mb.start_time AS start,
                mb.end_time AS end,
                mb.status
            FROM machine_booking mb
            LEFT JOIN asset_master am ON mb.asset_code = am.asset_code
            ORDER BY mb.start_time DESC
        """, conn)
        
        # Get machine status
        machines = pd.read_sql("""
            SELECT machine, current_status, last_updated
            FROM machine_status
            ORDER BY machine
        """, conn)
        
        # Get asset master data
        assets = pd.read_sql("""
            SELECT asset_code, asset_name
            FROM asset_master
            ORDER BY asset_code
        """, conn)
    
    return bookings, machines, assets

def update_realtime_status():
    now = datetime.now()
    with engine.begin() as conn:
        machines = pd.read_sql("""
            SELECT ms.machine, ms.current_status, am.asset_code 
            FROM machine_status ms
            JOIN asset_master am ON ms.machine = am.asset_name
        """, conn)
        
        bookings = pd.read_sql("""
            SELECT 
                mb.asset_code,
                am.asset_name as machine,
                mb.start_time,
                mb.end_time 
            FROM machine_booking mb
            LEFT JOIN asset_master am ON mb.asset_code = am.asset_code
            WHERE mb.status != 'Cancelled'
        """, conn)
        
        for _, row in machines.iterrows():
            if row['current_status'] == 'Maintenance':
                continue
            
            active = bookings[
                (bookings['asset_code'] == row['asset_code']) &
                (bookings['start_time'] <= now) &
                (bookings['end_time'] >= now)
            ]
            
            new_status = 'Working' if not active.empty else 'Idle'
            conn.execute(text("""
                UPDATE machine_status 
                SET current_status = :s, last_updated = CURRENT_TIMESTAMP
                WHERE machine = :m
            """), {"s": new_status, "m": row['machine']})

update_realtime_status()
df_bookings, df_status, df_assets = load_data()

# --- Status Overview ---
st.subheader("📊 Machine Status")
col1, col2, col3 = st.columns(3)
status_count = df_status['current_status'].value_counts()

col1.metric("🟢 Working", status_count.get('Working', 0))
col2.metric("🟡 Idle", status_count.get('Idle', 0))
col3.metric("🔴 Maintenance", status_count.get('Maintenance', 0))

with st.expander("View Details"):
    st.dataframe(df_status, use_container_width=True, hide_index=True)

# --- Sidebar: Actions ---
with st.sidebar:
    st.header("⚙️ Actions")
    
    # Tab 1: Book Machine
    with st.expander("📅 Book Machine", expanded=True):
        with st.form("booking_form"):
            # Add selection mode
            selection_mode = st.radio(
                "Select machine by:",
                ["Machine Name", "Machine Code"],
                horizontal=True
            )
            
            # Dynamic machine selection based on mode
            if selection_mode == "Machine Name":
                asset_names = df_assets['asset_name'].tolist()
                selected_name = st.selectbox("Machine Name", asset_names)
                # Map name to code
                asset_code = df_assets[df_assets['asset_name'] == selected_name]['asset_code'].iloc[0]
            else:
                asset_codes = df_assets['asset_code'].tolist()
                asset_code = st.selectbox("Machine Code", asset_codes)
                # Get name for success message
                selected_name = df_assets[df_assets['asset_code'] == asset_code]['asset_name'].iloc[0]
            
            project = st.text_input("Project")
            
            col1, col2 = st.columns(2)
            start_date = col1.date_input("Start Date", datetime.now().date())
            start_time = col2.time_input("Start Time", datetime.now().time())
            
            col3, col4 = st.columns(2)
            end_date = col3.date_input("End Date", (datetime.now() + timedelta(hours=2)).date())
            end_time = col4.time_input("End Time", (datetime.now() + timedelta(hours=2)).time())
            
            start = datetime.combine(start_date, start_time)
            end = datetime.combine(end_date, end_time)
            
            submitted = st.form_submit_button("Add Booking", type="primary", use_container_width=True)
            
            if submitted:
                if not project:
                    st.error("Enter project name")
                elif end <= start:
                    st.error("End must be after start")
                else:
                    # Check maintenance
                    machine_status = df_status[df_status['machine'] == selected_name]['current_status'].iloc[0]
                    if machine_status == 'Maintenance':
                        st.error("Machine in maintenance")
                    else:
                        # Check overlap using asset_code
                        overlap = df_bookings[
                            (df_bookings['asset_code'] == asset_code) &
                            (df_bookings['start'] < end) &
                            (df_bookings['end'] > start) &
                            (df_bookings['status'] != 'Cancelled')
                        ]
                        
                        if not overlap.empty:
                            st.error("Time slot occupied")
                        else:
                            with engine.begin() as conn:
                                conn.execute(text("""
                                    INSERT INTO machine_booking 
                                    (asset_code, project, start_time, end_time, status)
                                    VALUES (:ac, :p, :s, :e, 'Scheduled')
                                """), {"ac": asset_code, "p": project, "s": start, "e": end})
                            st.success(f"✅ Booking สำเร็จ: {selected_name} ({asset_code})")
                            st.cache_data.clear()
                            st.rerun()
    
    # Tab 2: Update Status
    with st.expander("🔧 Update Status"):
        with st.form("status_form"):
            machines = df_status['machine'].tolist()
            sel_machine = st.selectbox("Machine", machines)
            new_status = st.selectbox("Status", ["Idle", "Working", "Maintenance"])
            
            submitted = st.form_submit_button("Update Status", type="primary", use_container_width=True)
            
            if submitted:
                with engine.begin() as conn:
                    conn.execute(text("""
                        UPDATE machine_status 
                        SET current_status = :s, last_updated = CURRENT_TIMESTAMP
                        WHERE machine = :m
                    """), {"s": new_status, "m": sel_machine})
                st.success("✅ Updated")
                st.cache_data.clear()
                st.rerun()
    
    # Tab 3: Add Machine
    with st.expander("➕ Add Machine"):
        with st.form("add_machine_form"):
            new_machine = st.text_input("Machine Name")
            
            submitted = st.form_submit_button("Add Machine", type="primary", use_container_width=True)
            
            if submitted:
                if not new_machine:
                    st.error("Enter machine name")
                else:
                    try:
                        with engine.begin() as conn:
                            conn.execute(text("""
                                INSERT INTO machine_status (machine, current_status)
                                VALUES (:m, 'Idle')
                            """), {"m": new_machine})
                        st.success(f"✅ Machine '{new_machine}' added")
                        st.cache_data.clear()
                        st.rerun()
                    except Exception:
                        st.error("Machine already exists")

# --- Gantt Chart ---
st.subheader("📅 Schedule")
active_bookings = df_bookings[df_bookings['status'] != 'Cancelled']

if not active_bookings.empty:
    color_map = {
        'Scheduled': '#3498db',
        'Working': '#2ecc71',
        'Maintenance': '#e74c3c',
        'Completed': '#95a5a6'
    }
    
    fig = px.timeline(
        active_bookings,
        x_start="start",
        x_end="end",
        y="machine",
        color="status",
        hover_data=["project"],
        color_discrete_map=color_map
    )
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(height=350, margin=dict(l=0, r=0, t=30, b=0))
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No bookings")

# --- Bookings Table ---
st.subheader("📋 Bookings")
if not df_bookings.empty:
    col1, col2 = st.columns([3, 1])
    
    with col1:
        st.dataframe(
            df_bookings[['id', 'machine', 'project', 'start', 'end', 'status']],
            use_container_width=True,
            hide_index=True
        )
    
    with col2:
        booking_id = st.number_input("ID", min_value=1, step=1, label_visibility="collapsed")
        
        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("Cancel", use_container_width=True):
                with engine.begin() as conn:
                    result = conn.execute(
                        text("UPDATE machine_booking SET status = 'Cancelled' WHERE id = :id"),
                        {"id": booking_id}
                    )
                if result.rowcount > 0:
                    st.success("✅ Cancelled")
                    st.cache_data.clear()
                    st.rerun()
                else:
                    st.error("ID not found")
        
        with col_b:
            if st.button("Delete", type="secondary", use_container_width=True):
                with engine.begin() as conn:
                    result = conn.execute(
                        text("DELETE FROM machine_booking WHERE id = :id"),
                        {"id": booking_id}
                    )
                if result.rowcount > 0:
                    st.success("✅ Deleted")
                    st.cache_data.clear()
                    st.rerun()
                else:
                    st.error("ID not found")
else:
    st.info("No bookings")

# --- Statistics ---
if not df_bookings.empty:
    st.subheader("📊 Statistics")
    col1, col2 = st.columns(2)
    
    with col1:
        machine_count = df_bookings['machine'].value_counts().reset_index()
        machine_count.columns = ['machine', 'count']
        fig1 = px.bar(machine_count, x='machine', y='count', color='machine')
        fig1.update_layout(showlegend=False, height=300, margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig1, use_container_width=True)
    
    with col2:
        status_count = df_bookings['status'].value_counts().reset_index()
        status_count.columns = ['status', 'count']
        fig2 = px.pie(status_count, names='status', values='count')
        fig2.update_layout(height=300, margin=dict(l=0, r=0, t=30, b=0))
        st.plotly_chart(fig2, use_container_width=True)