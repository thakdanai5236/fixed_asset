# Home.py

import streamlit as st

st.set_page_config(
    page_title="Machine Management System",
    page_icon="🏭",
    layout="wide"
)

# Define pages
dashboard_page = st.Page("pages/dashboard.py", title="Dashboard", icon="🏠", default=True)
booking_page = st.Page("pages/machine_booking.py", title="Machine Booking", icon="📅")
workhours_page = st.Page("pages/work_hours_tracking.py", title="Work Hours Tracking", icon="⏱️")

# Run navigation
pg = st.navigation([dashboard_page, booking_page, workhours_page])
pg.run()