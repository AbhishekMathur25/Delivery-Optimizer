import sqlite3
import pandas as pd
from datetime import datetime

DB_FILE = "delivery.db"

def get_connection():
    """Create a database connection."""
    conn = sqlite3.connect(DB_FILE)
    return conn

def init_db():
    """Initialize the database tables."""
    conn = get_connection()
    c = conn.cursor()
    
    # Drivers Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS drivers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            region TEXT,
            home_address TEXT
        )
    ''')
    
    # Check if home_address exists (for migration)
    try:
        c.execute("SELECT home_address FROM drivers LIMIT 1")
    except sqlite3.OperationalError:
        c.execute("ALTER TABLE drivers ADD COLUMN home_address TEXT")
    
    # Stops Table (Address Book)
    c.execute('''
        CREATE TABLE IF NOT EXISTS stops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            address TEXT NOT NULL,
            lat REAL,
            lon REAL,
            region TEXT,
            notes TEXT
        )
    ''')
    
    # Runs Table (Saved Routes)
    c.execute('''
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            driver_id INTEGER,
            date TEXT,
            name TEXT,
            FOREIGN KEY (driver_id) REFERENCES drivers (id)
        )
    ''')
    
    # Run Stops Table (Linking Runs to Stops with order)
    c.execute('''
        CREATE TABLE IF NOT EXISTS run_stops (
            run_id INTEGER,
            stop_id INTEGER,
            stop_order INTEGER,
            FOREIGN KEY (run_id) REFERENCES runs (id),
            FOREIGN KEY (stop_id) REFERENCES stops (id)
        )
    ''')
    
    conn.commit()
    conn.close()

# --- Driver Functions ---
def add_driver(name, region, home_address=None):
    conn = get_connection()
    c = conn.cursor()
    c.execute("INSERT INTO drivers (name, region, home_address) VALUES (?, ?, ?)", (name, region, home_address))
    conn.commit()
    conn.close()

def get_drivers():
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM drivers", conn)
    conn.close()
    return df

def delete_driver(driver_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM drivers WHERE id = ?", (int(driver_id),))
    conn.commit()
    conn.close()

# --- Stop Functions ---
def add_stop(name, address, lat=None, lon=None, region=None, notes=None):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        INSERT INTO stops (name, address, lat, lon, region, notes)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (name, address, lat, lon, region, notes))
    conn.commit()
    conn.close()

def get_stops(region_filter=None):
    conn = get_connection()
    query = "SELECT * FROM stops"
    params = []
    if region_filter:
        query += " WHERE region = ?"
        params.append(region_filter)
    
    df = pd.read_sql_query(query, conn, params=params)
    conn.close()
    return df

def delete_stop(stop_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM stops WHERE id = ?", (int(stop_id),))
    conn.commit()
    conn.close()

# --- Run Functions ---
def create_run(driver_id, run_name, stop_ids_ordered):
    """
    stop_ids_ordered: List of stop_ids in the optimized order
    """
    conn = get_connection()
    c = conn.cursor()
    
    date_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    c.execute("INSERT INTO runs (driver_id, date, name) VALUES (?, ?, ?)", 
              (driver_id, date_str, run_name))
    run_id = c.lastrowid
    
    for order, stop_id in enumerate(stop_ids_ordered):
        c.execute("INSERT INTO run_stops (run_id, stop_id, stop_order) VALUES (?, ?, ?)",
                  (run_id, stop_id, order))
        
    conn.commit()
    conn.close()
    return run_id

def get_runs():
    conn = get_connection()
    query = '''
        SELECT r.id, r.date, r.name as run_name, d.name as driver_name, COUNT(rs.stop_id) as stop_count
        FROM runs r
        LEFT JOIN drivers d ON r.driver_id = d.id
        LEFT JOIN run_stops rs ON r.id = rs.run_id
        GROUP BY r.id
        ORDER BY r.date DESC
    '''
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df

def get_run_details(run_id):
    conn = get_connection()
    query = '''
        SELECT rs.stop_order, s.name, s.address, s.lat, s.lon, s.notes
        FROM run_stops rs
        JOIN stops s ON rs.stop_id = s.id
        WHERE rs.run_id = ?
        ORDER BY rs.stop_order
    '''
    df = pd.read_sql_query(query, conn, params=(run_id,))
    conn.close()
    return df
