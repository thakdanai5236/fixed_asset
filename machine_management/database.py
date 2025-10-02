# database.py

import streamlit as st
from sqlalchemy import create_engine, text

# Database Configuration
DATABASE_URL = "postgresql://neondb_owner:npg_9BIw2ktjeUxA@ep-silent-pine-ad9fv6rp-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require"

@st.cache_resource
def get_engine():
    """Create and cache database engine"""
    return create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10
    )

def init_tables():
    """Initialize only tables that don't exist yet"""
    engine = get_engine()
    
    with engine.begin() as conn:
        # Machine Status Table (ใช้โครงสร้างเดิมที่มีอยู่)
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS machine_status (
                id SERIAL PRIMARY KEY,
                machine VARCHAR(255) UNIQUE NOT NULL,
                current_status VARCHAR(50) DEFAULT 'Idle',
                last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        
        # Machine Booking Table (ใช้โครงสร้างเดิมที่มีอยู่)
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS machine_booking (
                id SERIAL PRIMARY KEY,
                asset_code VARCHAR(255) NOT NULL,
                project VARCHAR(255) NOT NULL,
                start_time TIMESTAMP NOT NULL,
                end_time TIMESTAMP NOT NULL,
                status VARCHAR(50) DEFAULT 'Scheduled',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        
        # ตารางอื่นๆ มีอยู่แล้วใน database ไม่ต้อง CREATE ใหม่
        # - asset_master
        # - asset_location  
        # - asset_usage_log
        # - asset_additional
        # - asset_maintenance_log
        # - asset_purchase
        # - asset_value
        # - project_priority
        
        # Initialize default machines (only if not exist)
        default_machines = [
            ("Excavator", "EXCAV"),
            ("Crane", "CRANE"),
            ("Bulldozer", "BULLD"),
            ("Truck", "TRUCK")
        ]
        
        for machine_name, asset_code in default_machines:
            # Add to machine_status
            conn.execute(text("""
                INSERT INTO machine_status (machine, current_status)
                VALUES (:m, 'Idle')
                ON CONFLICT (machine) DO NOTHING
            """), {"m": machine_name})
            
            # Add to asset_master (ถ้ายังไม่มี)
            conn.execute(text("""
                INSERT INTO asset_master (asset_code, asset_name, asset_type, ownership_type, qty, unit)
                VALUES (:code, :name, 'Heavy Equipment', 'Own', 1, 'Unit')
                ON CONFLICT (asset_code) DO NOTHING
            """), {"code": asset_code, "name": machine_name})

# Initialize tables when module is imported
init_tables()