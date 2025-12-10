import streamlit as st
import openrouteservice
from openrouteservice import optimization
import folium
from streamlit_folium import st_folium
import json
import pandas as pd
import db
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Initialize DB
db.init_db()

# Set page config
st.set_page_config(page_title="Delivery Route Optimizer", layout="wide", initial_sidebar_state="expanded")

st.title("🚚 Dynamic Delivery Route Optimizer")

# --- Session State Initialization ---
if 'optimization_result' not in st.session_state:
    st.session_state.optimization_result = None
if 'valid_stops' not in st.session_state:
    st.session_state.valid_stops = None
if 'start_coords' not in st.session_state:
    st.session_state.start_coords = None
if 'end_coords' not in st.session_state:
    st.session_state.end_coords = None

# --- Navigation ---
st.sidebar.title("Navigation")
page = st.sidebar.radio("Go to", ["Route Optimizer", "Address Book", "Driver Management", "History"])

# --- Helper Functions ---
def get_coordinates(address, client):
    """Geocode an address to [lon, lat] using ORS, or parse manual Lat,Lon."""
    # 1. Try to parse manual coordinates (Lat, Lon)
    try:
        parts = [float(p.strip()) for p in address.split(',')]
        if len(parts) == 2:
            # User inputs Lat, Lon -> ORS needs Lon, Lat
            return [parts[1], parts[0]]
    except ValueError:
        pass # Not a coordinate pair, proceed to geocoding

    # 2. Geocode address
    try:
        geocode = client.pelias_search(text=address)
        if geocode['features']:
            return geocode['features'][0]['geometry']['coordinates']
        else:
            return None
    except Exception as e:
        st.error(f"Error geocoding {address}: {e}")
        return None

# --- PAGE: DRIVER MANAGEMENT ---
if page == "Driver Management":
    st.header("👨‍✈️ Driver Management")
    
    with st.form("add_driver_form"):
        st.subheader("Add New Driver")
        d_name = st.text_input("Driver Name")
        d_region = st.text_input("Region (Optional)")
        d_home = st.text_input("Home Address (End Location)")
        submitted = st.form_submit_button("Add Driver")
        if submitted and d_name:
            db.add_driver(d_name, d_region, d_home)
            st.success(f"Driver {d_name} added!")
            st.rerun()
            
    st.subheader("Existing Drivers")
    drivers = db.get_drivers()
    if not drivers.empty:
        st.dataframe(drivers, use_container_width=True)
        
        # Delete Driver
        driver_to_delete = st.selectbox("Select Driver to Delete", drivers['name'].tolist(), index=None, placeholder="Select to delete...")
        if driver_to_delete:
            if st.button(f"Delete {driver_to_delete}"):
                driver_id = drivers[drivers['name'] == driver_to_delete].iloc[0]['id']
                db.delete_driver(driver_id)
                st.success("Driver deleted.")
                st.rerun()
    else:
        st.info("No drivers found.")

# --- PAGE: ADDRESS BOOK ---
elif page == "Address Book":
    st.header("📒 Address Book")
    
    with st.form("add_stop_form"):
        st.subheader("Add New Stop")
        col1, col2 = st.columns(2)
        with col1:
            s_name = st.text_input("Customer Name")
            s_address = st.text_input("Address")
        with col2:
            s_region = st.text_input("Region (e.g., North, South)")
            s_notes = st.text_input("Order Details / Notes")
        
        # Optional Coords
        s_coords = st.text_input("Lat, Lon (Optional - for precise location)")
        
        submitted = st.form_submit_button("Add Stop")
        if submitted and s_name and s_address:
            lat, lon = None, None
            if s_coords:
                try:
                    parts = [float(p.strip()) for p in s_coords.split(',')]
                    if len(parts) == 2:
                        lat, lon = parts[0], parts[1]
                except:
                    st.warning("Invalid coordinates format. Ignored.")
            
            db.add_stop(s_name, s_address, lat, lon, s_region, s_notes)
            st.success(f"Stop {s_name} added!")
            st.rerun()

    st.subheader("Saved Stops")
    stops = db.get_stops()
    if not stops.empty:
        st.dataframe(stops, use_container_width=True)
        
        # Delete Stop
        # Create a mapping of "Name (ID)" -> ID to handle duplicates
        stop_options = {f"{row['name']} (ID: {row['id']})": row['id'] for _, row in stops.iterrows()}
        
        stop_to_delete_label = st.selectbox("Select Stop to Delete", list(stop_options.keys()), index=None, placeholder="Select to delete...")
        
        if stop_to_delete_label:
            if st.button(f"Delete {stop_to_delete_label.split(' (ID:')[0]}"):
                stop_id = stop_options[stop_to_delete_label]
                db.delete_stop(stop_id)
                st.success("Stop deleted.")
                st.rerun()
    else:
        st.info("No stops found.")

# --- PAGE: HISTORY ---
elif page == "History":
    st.header("📜 Run History")
    runs = db.get_runs()
    if not runs.empty:
        st.dataframe(runs, use_container_width=True)
        
        selected_run_id = st.selectbox("Select Run ID to view details", runs['id'].tolist())
        if selected_run_id:
            details = db.get_run_details(selected_run_id)
            st.write(f"**Details for Run #{selected_run_id}**")
            st.dataframe(details, use_container_width=True)
    else:
        st.info("No saved runs yet.")

# --- PAGE: ROUTE OPTIMIZER ---
elif page == "Route Optimizer":
    # --- Sidebar Inputs ---
    with st.sidebar:
        st.header("⚙️ Configuration")
        # Load API Key from environment variable
        api_key = os.getenv("ORS_API_KEY")
        
        start_address = st.text_input("Start Location (Work)", value="19 - 21 park drive, dandenong south, melbourne")
        # Driver Selection
        drivers_df = db.get_drivers()
        driver_options = drivers_df['name'].tolist() if not drivers_df.empty else []
        selected_driver_name = st.selectbox("Assign to Driver", driver_options, index=None, placeholder="Select a driver...")
        
        # Auto-fill End Location if driver selected
        if selected_driver_name and not drivers_df.empty:
            driver_info = drivers_df[drivers_df['name'] == selected_driver_name].iloc[0]
            if driver_info.get('home_address'):
                end_address = st.text_input("End Location (Home)", value=driver_info['home_address'])
            else:
                end_address = st.text_input("End Location (Home)", value="8 Dirigo Drive, Wheelers Hill, Melbourne")
        else:
            end_address = st.text_input("End Location (Home)", value="8 Dirigo Drive, Wheelers Hill, Melbourne")
        
        # Region Filter
        stops_df = db.get_stops()
        if not stops_df.empty:
            regions = stops_df['region'].unique().tolist()
            # Filter out None/Empty
            regions = [r for r in regions if r]
            selected_region = st.selectbox("Filter by Region", ["All"] + regions)
            
            if selected_region != "All":
                filtered_stops = stops_df[stops_df['region'] == selected_region]
            else:
                filtered_stops = stops_df
        else:
            filtered_stops = pd.DataFrame()

    # --- Main Content ---
    st.subheader("✅ Select Stops for Today")
    
    if not filtered_stops.empty:
        # Add "Include" column for checkbox
        filtered_stops.insert(0, "Include", True)
        
        edited_df = st.data_editor(
            filtered_stops,
            column_config={
                "Include": st.column_config.CheckboxColumn("Deliver?", default=True),
                "name": "Customer",
                "address": "Address",
                "region": "Region",
                "notes": "Order Details",
                "lat": None, "lon": None, "id": None # Hide technical cols
            },
            disabled=["name", "address", "region", "notes"],
            hide_index=True,
            use_container_width=True
        )
        
        selected_stops_data = edited_df[edited_df["Include"] == True].to_dict('records')
    else:
        st.info("No stops found in Address Book. Go to 'Address Book' to add some.")
        selected_stops_data = []
        
    # Manual Input Fallback (Optional - keeping it for flexibility or removing? User asked to use DB)
    # Let's keep a small expander for "Quick Add" if needed, or just rely on DB.
    # User said "saved in an sql file so that we dont have to enter all the addresses again", implies primary source is DB.
    
    if st.button("Optimize & Save Run", type="primary", use_container_width=True):
        if not api_key:
            st.error("API Key missing.")
        elif not selected_driver_name:
            st.error("Please select a driver to assign this run to.")
        elif not selected_stops_data:
            st.error("Please select at least one stop.")
        else:
            try:
                client = openrouteservice.Client(key=api_key)
                
                with st.spinner("Geocoding locations..."):
                    start_coords = get_coordinates(start_address, client)
                    end_coords = get_coordinates(end_address, client)
                    
                    if not start_coords or not end_coords:
                        st.error("Could not find Start or End location.")
                        st.stop()
                    
                    jobs = []
                    valid_stops = []
                    
                    for idx, stop in enumerate(selected_stops_data):
                        # Use stored coords if available, else geocode
                        if stop.get('lat') and stop.get('lon') and not pd.isna(stop['lat']):
                            coords = [stop['lon'], stop['lat']] # ORS needs Lon, Lat
                        else:
                            coords = get_coordinates(stop['address'], client)
                        
                        if coords:
                            jobs.append(
                                optimization.Job(
                                    id=idx,
                                    location=coords,
                                    service=300 
                                )
                            )
                            # Store full details
                            valid_stops.append({
                                "id": idx,
                                "db_id": stop['id'], # Keep DB ID for saving run
                                "coords": coords,
                                "name": stop['name'],
                                "address": stop['address'],
                                "order": stop['notes']
                            })
                        else:
                            st.warning(f"Could not find location for: {stop['address']}")
                
                if not jobs:
                    st.error("No valid stops found.")
                    st.stop()

                with st.spinner("Optimizing route..."):
                    vehicle = optimization.Vehicle(
                        id=1,
                        profile='driving-car',
                        start=start_coords,
                        end=end_coords,
                        capacity=[len(jobs)]
                    )
                    
                    response = client.optimization(
                        jobs=jobs,
                        vehicles=[vehicle],
                        geometry=True
                    )
                    
                    # Store results in session state
                    st.session_state.optimization_result = response
                    st.session_state.valid_stops = valid_stops
                    st.session_state.start_coords = start_coords
                    st.session_state.end_coords = end_coords
                    
                    # --- SAVE TO DB ---
                    # Get driver ID
                    driver_id = drivers_df[drivers_df['name'] == selected_driver_name].iloc[0]['id']
                    
                    # Get ordered stop IDs
                    route = response['routes'][0]
                    steps = route['steps']
                    ordered_db_ids = []
                    for step in steps:
                        if step['type'] == 'job':
                            stop_idx = step['id']
                            # Find the stop in valid_stops
                            s = next((vs for vs in valid_stops if vs['id'] == stop_idx), None)
                            if s:
                                ordered_db_ids.append(s['db_id'])
                    
                    run_name = f"Run for {selected_driver_name} - {len(ordered_db_ids)} stops"
                    db.create_run(driver_id, run_name, ordered_db_ids)
                    st.success(f"Run saved successfully for {selected_driver_name}!")
                    
            except Exception as e:
                st.error(f"An error occurred: {e}")

    # --- Display Results from Session State ---
    if st.session_state.optimization_result:
        response = st.session_state.optimization_result
        valid_stops = st.session_state.valid_stops
        start_coords = st.session_state.start_coords
        end_coords = st.session_state.end_coords
        
        route = response['routes'][0]
        steps = route['steps']
        geometry = route['geometry']
        
        st.success(f"Optimization Complete! Duration: {route['duration'] / 60:.1f} mins")
        
        # --- TABS LAYOUT ---
        tab1, tab2 = st.tabs(["🗺️ Map View", "📋 Delivery List"])
        
        with tab1:
            m = folium.Map(location=[start_coords[1], start_coords[0]], zoom_start=11)
            decoded = openrouteservice.convert.decode_polyline(geometry)
            folium.GeoJson(decoded, name='Route').add_to(m)
            
            # Markers
            folium.Marker(
                location=[start_coords[1], start_coords[0]],
                popup=f"Start: {start_address}",
                icon=folium.Icon(color='green', icon='play')
            ).add_to(m)
            
            folium.Marker(
                location=[end_coords[1], end_coords[0]],
                popup=f"End: {end_address}",
                icon=folium.Icon(color='red', icon='stop')
            ).add_to(m)
            
            for stop in valid_stops:
                popup_content = f"<b>{stop['name']}</b><br>{stop['address']}<br><i>{stop['order']}</i>"
                folium.Marker(
                    location=[stop['coords'][1], stop['coords'][0]],
                    popup=folium.Popup(popup_content, max_width=300),
                    icon=folium.Icon(color='blue', icon='user')
                ).add_to(m)
            
            st_folium(m, width=700, height=500)

        with tab2:
            st.subheader("🛑 Delivery Itinerary")
            
            # Create an ordered list based on the optimization steps
            ordered_stops = []
            for step in steps:
                if step['type'] == 'job':
                    stop_id = step['id']
                    stop_info = next((s for s in valid_stops if s['id'] == stop_id), None)
                    if stop_info:
                        ordered_stops.append(stop_info)
            
            # Display as cards
            for i, stop in enumerate(ordered_stops):
                with st.container():
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.markdown(f"""
                        **{i+1}. {stop['name']}**  
                        📍 {stop['address']}  
                        📦 *{stop['order']}*
                        """)
                    with col2:
                        st.caption("Coordinates")
                        st.code(f"{stop['coords']}", language="json")
                    st.divider()
