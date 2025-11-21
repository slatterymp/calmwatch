from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import json
import requests

app = FastAPI()

# Dev CORS – honestly not even needed once we serve frontend from same origin,
# but it doesn't hurt to leave it on.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# NYC 311 Service Requests dataset
NYC_311_URL = "https://data.cityofnewyork.us/resource/erm2-nwe9.json"


@app.get("/incidents")
def get_incidents(limit: int = 200):
    params = {
        "$limit": limit,
        "$order": "created_date DESC",
        "$where": "latitude IS NOT NULL AND longitude IS NOT NULL",
    }

    r = requests.get(NYC_311_URL, params=params, timeout=10)
    r.raise_for_status()
    data = r.json()

    cleaned = []
    for row in data:
        try:
            cleaned.append({
                "lat": float(row.get("latitude")),
                "lng": float(row.get("longitude")),
                "type": row.get("complaint_type"),
                "desc": row.get("descriptor"),
                "created": row.get("created_date"),
                "borough": row.get("borough"),
            })
        except (TypeError, ValueError):
            continue

    return {"incidents": cleaned}


import json
import requests


CRASHES_URL = "https://data.cityofnewyork.us/resource/h9gi-nx95.json"  # Motor Vehicle Collisions - Crashes


@app.get("/crashes")
def get_crashes(limit: int = 200):
    params = {
        "$limit": limit,
        # newest first
        "$order": "crash_date DESC, crash_time DESC",
        "$where": "latitude IS NOT NULL AND longitude IS NOT NULL"
    }

    try:
        r = requests.get(CRASHES_URL, params=params, timeout=10)
        print("Crashes status:", r.status_code)

        if r.status_code != 200:
            print("Crashes error text (first 300 chars):", r.text[:300])
            return {"incidents": []}

        data = r.json()
    except Exception as e:
        print("Crashes fetch/parsing failed:", repr(e))
        return {"incidents": []}

    cleaned = []
    for row in data:
        try:
            lat = row.get("latitude")
            lng = row.get("longitude")
            if lat is None or lng is None:
                continue

            injured = int(row.get("number_of_persons_injured") or 0)
            killed = int(row.get("number_of_persons_killed") or 0)

            severity = "Property damage only"
            if injured > 0:
                severity = f"{injured} injured"
            if killed > 0:
                severity = f"{killed} killed"

            cleaned.append({
                "lat": float(lat),
                "lng": float(lng),
                "severity": severity,
                "injured": injured,
                "killed": killed,
                "date": row.get("crash_date"),
                "time": row.get("crash_time"),
                "borough": row.get("borough"),
                "on_street": row.get("on_street_name"),
                "cross_street": row.get("cross_street_name"),
            })
        except Exception as e:
            print("Crashes row error:", repr(e), "row:", row)
            continue

    print("Crashes cleaned count:", len(cleaned))
    return {"incidents": cleaned}


CLOSURES_URL = "https://data.cityofnewyork.us/resource/i6b5-j7bu.json"


@app.get("/closures")
def get_closures(limit: int = 200):
    params = {
        "$limit": limit,
        "$order": "work_start_date DESC"
    }

    try:
        r = requests.get(CLOSURES_URL, params=params, timeout=10)
        print("Closures status:", r.status_code)

        if r.status_code != 200:
            print("Closures error text (first 300 chars):", r.text[:300])
            return {"incidents": []}

        data = r.json()
    except Exception as e:
        print("Closures fetch/parsing failed:", repr(e))
        return {"incidents": []}

    cleaned = []
    for row in data:
        try:
            geom = row.get("the_geom") or {}
            coords = geom.get("coordinates")
            if not coords:
                continue

            # the_geom: { "type": "MultiLineString", "coordinates": [ [ [lon, lat], [lon, lat], ... ] ] }
            first_line = coords[0]
            if not first_line:
                continue

            # average the points along the first line as a rough center
            lons = [pt[0] for pt in first_line]
            lats = [pt[1] for pt in first_line]
            lng = sum(lons) / len(lons)
            lat = sum(lats) / len(lats)

            street = row.get("onstreetname") or ""
            from_cross = row.get("fromstreetname") or ""
            to_cross = row.get("tostreetname") or ""
            borough_code = row.get("borough_code") or ""
            start = row.get("work_start_date") or ""
            end = row.get("work_end_date") or ""
            reason = row.get("purpose") or "Street closure"

            cleaned.append({
                "lat": float(lat),
                "lng": float(lng),
                "reason": reason,
                "status": "",  # dataset doesn't really have a live status
                "borough": borough_code,
                "street": street,
                "from_cross": from_cross,
                "to_cross": to_cross,
                "start": start,
                "end": end,
            })
        except Exception as e:
            print("Closures row error:", repr(e), "row:", row)
            continue

    print("Closures cleaned count:", len(cleaned))
    return {"incidents": cleaned}



# Serve index.html at root
@app.get("/")
def serve_index():
    return FileResponse("backend/static/index.html")


# Static files route if you later add CSS/JS files
app.mount("/static", StaticFiles(directory="backend/static"), name="static")