import openrouteservice
from openrouteservice import optimization
import folium
import json
import os
from dotenv import load_dotenv

load_dotenv()

# 1. SETUP
# Replace with your FREE API Key
client = openrouteservice.Client(key=os.getenv("ORS_API_KEY")) 

# Define locations as [Longitude, Latitude] <- Note: ORS uses Lon, Lat!
# You can use Google Maps to right-click a place and get these numbers.
# Just remember to swap them: Google gives (Lat, Lon), you need (Lon, Lat).

coordinates = {
    "work": [144.9631, -37.8081],   # Start: RMIT University (Lon, Lat)
    "home": [145.1901, -37.9150],   # End: Wheelers Hill (Lon, Lat)
    "drops": [
        [144.9714, -37.8640],       # Drop 1: St Kilda
        [145.0827, -37.8864],       # Drop 2: Chadstone
        [144.9976, -37.8288]        # Drop 3: Richmond
    ]
}

# 2. DEFINE THE PROBLEM
# In this API, drops are called "Jobs" and you are the "Vehicle".

# Create Jobs (The stops you need to make)
jobs = []
for index, coord in enumerate(coordinates["drops"]):
    jobs.append(
        optimization.Job(
            id=index, 
            location=coord, 
            service=300  # Time you spend at each stop (in seconds). E.g., 5 mins.
        )
    )

# Create Vehicle (You)
# strictly setting start at Work and end at Home
vehicle = optimization.Vehicle(
    id=1,
    profile='driving-car',
    start=coordinates["work"],
    end=coordinates["home"],
    capacity=[5]  # Arbitrary capacity, needed for syntax
)

# 3. ASK THE API TO SOLVE IT
print("🚀 Sending to OpenRouteService Optimization API...")
response = client.optimization(
    jobs=jobs, 
    vehicles=[vehicle], 
    geometry=True  # Ask for the map lines back
)

# 4. VISUALIZE THE RESULT
# The API returns a 'step' list telling you the order.
route_steps = response['routes'][0]['steps']
route_geometry = response['routes'][0]['geometry']

print("✅ Optimization Complete!")
print("   Order of stops:")
for step in route_steps:
    print(f"   -> {step['type']} (Location Index: {step.get('id', 'N/A')})")

# Create Map
# Note: Folium needs [Lat, Lon], so we flip the coordinates
m = folium.Map(location=[coordinates["work"][1], coordinates["work"][0]], zoom_start=11)

# Decode the polyline (the squiggly road line) and add to map
decoded_geometry = openrouteservice.convert.decode_polyline(route_geometry)
folium.GeoJson(decoded_geometry, name='Route').add_to(m)

# Add Markers for each step
for step in route_steps:
    # Color logic: Red for Start/End, Blue for Drops
    color = 'red' if step['type'] in ['start', 'end'] else 'blue'
    
    folium.Marker(
        location=[step['location'][1], step['location'][0]], # Flip to Lat,Lon
        popup=f"Stop: {step['type']}",
        icon=folium.Icon(color=color)
    ).add_to(m)

m.save("optimized_route_v2.html")
print("🎉 Map saved as 'optimized_route_v2.html'")