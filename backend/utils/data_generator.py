"""
DormWise Data Generator
Generates synthetic room, occupancy, and thermal data for all 3 hostels.

Real-world context:
  Location   : Chennai-Tiruvallur, Tamil Nadu, India
  Peak months: April–May (outdoor temp 38–42°C, humidity ~70%)
  H1         : 2nd floor hostel, labs below (non-AC GF, AC 1st floor) → heat rises up
  H2         : Ground floor, open playground behind, no trees → full sun exposure, hottest
  H3         : 1st–4th floor hostel + GF mess, right side has good tree cover,
               left side has canteen (cooking heat source), basketball/volleyball court in front
  Mess       : All ~1,600 students from H1+H2+H3 come to H3 GF mess
  Mess times : Breakfast 7:00–8:30 (weekday), 7:30–9:00 (weekend)
               Lunch 12:00–1:40 | Dinner 19:00–20:30
"""

import json
import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
import os

random.seed(42)
np.random.seed(42)

# ─── Chennai-Tiruvallur Climate (April-May peak) ──────────────────────────────
OUTDOOR_TEMP_APRIL_MAY = 40.0   # °C average peak daytime
OUTDOOR_TEMP_NIGHT     = 30.0   # °C average night
HUMIDITY_PCT           = 72     # % relative humidity

# ─── Environmental heat modifiers per hostel ─────────────────────────────────
# Positive = hotter than baseline, Negative = cooler
ENV_MODIFIERS = {
    "H1": {
        "base_outdoor_add": +1.5,   # 2nd floor, heat rising from AC labs below
        "lab_heat_rising": +2.0,    # AC units on 1st floor exhaust heat upward
        "tree_shade": -1.2,         # decorative trees (partial, cyclone-damaged)
        "academic_block_radiant": +0.8,  # opposite academic block radiates heat
        "note": "Labs below pump heat up; partial tree shade from cyclone-damaged trees"
    },
    "H2": {
        "base_outdoor_add": +3.0,   # ground floor, full sun, no trees
        "playground_radiant": +2.5, # open playground behind = massive heat island
        "no_shade": +1.5,           # zero tree cover
        "dumping_room_side": +0.5,  # store/dump room on right = stagnant air
        "grass_banana_side": -0.8,  # some evapotranspiration from banana/grass on left
        "note": "Hottest hostel — no trees, open playground, ground floor full sun"
    },
    "H3": {
        "base_outdoor_add": +1.0,
        "tree_right_side": -2.5,    # good tree cover on right = significant cooling
        "canteen_left_heat": +3.0,  # canteen cooking heat + foot traffic on left
        "court_front_radiant": +1.0,# basketball/volleyball court concrete radiates
        "mess_gf_cooking": +2.5,    # mess cooking all day at GF
        "upper_floor_heat": +0.8,   # heat accumulates on higher floors
        "note": "Right side cool (trees), left side hot (canteen), GF mess = heat source"
    }
}

# ─── Hostel Configurations ────────────────────────────────────────────────────

HOSTELS = {
    "H1": {
        "name": "First Year Hostel",
        "floors": 1,
        "hostel_actual_floor": 2,   # hostel is on 2nd floor of building
        "students": 500,
        "sharing": 5,
        "layout": "linear_right_branch",
        "has_ac": False,
        "common_areas": ["study_hall"],
        "class_schedule": {"start": 8, "end": 15},
        "free_period_factor": 0.1,
        "weekend_stay_rate": 0.85,  # most stay back
        "env": ENV_MODIFIERS["H1"],
        "description": "2nd floor hostel; non-AC labs on GF, AC labs on 1st floor below"
    },
    "H2": {
        "name": "Second Year Hostel",
        "floors": 1,
        "hostel_actual_floor": 0,
        "students": 500,
        "sharing": 5,
        "layout": "h_shape",
        "has_ac": False,
        "common_areas": [],
        "class_schedule": {"start": 8, "end": 15},
        "free_period_factor": 0.25,
        "weekend_stay_rate": 0.85,
        "env": ENV_MODIFIERS["H2"],
        "description": "Ground floor, H-shape, open playground behind — hottest hostel"
    },
    "H3": {
        "name": "Third Year Hostel",
        "floors": 5,          # GF(mess+rooms) + F1 + F2 + F3 + F4
        "hostel_actual_floor": 1,
        "students": 600,
        "sharing": 5,
        "layout": "multi_floor",
        "has_ac": False,
        "common_areas": ["study_room_f1", "study_room_f2", "study_room_f3",
                         "study_room_f4", "mess_gf"],
        "class_schedule": {"start": 9, "end": 13},
        "free_period_factor": 0.65,
        "weekend_stay_rate": 0.85,
        "env": ENV_MODIFIERS["H3"],
        "description": "GF=mess+10-15 rooms, F1-F4=rooms+study room; all 1600 students eat here"
    }
}

# ─── Mess Traffic Windows ─────────────────────────────────────────────────────
# All 3 hostels' students (~1600) come to H3 GF mess
MESS_WINDOWS = {
    "weekday": [(7, 8.5), (12, 13.67), (19, 20.5)],    # breakfast, lunch, dinner
    "weekend": [(7.5, 9.0), (12, 13.67), (19, 20.5)]
}

def is_mess_time(hour: float, is_weekend: bool) -> bool:
    windows = MESS_WINDOWS["weekend"] if is_weekend else MESS_WINDOWS["weekday"]
    return any(start <= hour < end for start, end in windows)


# ─── Thermal Temperature Calculator ──────────────────────────────────────────

def compute_base_temp(hostel_id: str, floor: int, position: int,
                      rooms_per_floor: int, side: str = "right") -> float:
    """
    Compute realistic base temperature for a room using:
    - Chennai-Tiruvallur April-May outdoor baseline
    - Per-hostel environmental modifiers
    - Floor height effect (heat rises)
    - Position in corridor (end rooms = more exposed)
    - Side of building (canteen side vs tree side for H3)
    """
    env = ENV_MODIFIERS[hostel_id]
    base = OUTDOOR_TEMP_APRIL_MAY

    # Apply hostel-level environmental modifiers
    if hostel_id == "H1":
        base += env["base_outdoor_add"]
        base += env["lab_heat_rising"]
        base += env["tree_shade"]
        base += env["academic_block_radiant"]

    elif hostel_id == "H2":
        base += env["base_outdoor_add"]
        base += env["playground_radiant"]
        base += env["no_shade"]
        # Left side (grass/banana) slightly cooler
        if side == "left":
            base += env["grass_banana_side"]
        else:
            base += env["dumping_room_side"]

    elif hostel_id == "H3":
        base += env["base_outdoor_add"]
        base += env["court_front_radiant"]
        base += env["mess_gf_cooking"] * (1 / (floor + 1))  # diminishes with height
        base += env["upper_floor_heat"] * floor              # heat accumulates upward
        # Right side = trees (cooler), Left side = canteen (hotter)
        if side == "right":
            base += env["tree_right_side"]
        else:
            base += env["canteen_left_heat"] * (1 / (floor + 1))

    # Corner/end rooms more exposed
    position_factor = abs(position - rooms_per_floor // 2) / max(rooms_per_floor // 2, 1)
    base += position_factor * 1.5

    # Small random variation room-to-room
    base += random.uniform(-0.8, 0.8)

    return round(base, 1)


# ─── Room Generator ───────────────────────────────────────────────────────────

def generate_rooms(hostel_id: str) -> list[dict]:
    config = HOSTELS[hostel_id]
    rooms = []
    students = config["students"]
    sharing = config["sharing"]
    num_rooms = students // sharing

    # H3: GF has 10-15 rooms + mess; F1-F4 have ~30 rooms each
    if hostel_id == "H3":
        floor_configs = {
            0: {"n_rooms": 12, "has_mess": True,  "has_study": False},
            1: {"n_rooms": 30, "has_mess": False, "has_study": True},
            2: {"n_rooms": 30, "has_mess": False, "has_study": True},
            3: {"n_rooms": 30, "has_mess": False, "has_study": True},
            4: {"n_rooms": 30, "has_mess": False, "has_study": True},
        }
    else:
        floor_configs = {0: {"n_rooms": num_rooms, "has_mess": False, "has_study": False}}

    for floor, fcfg in floor_configs.items():
        rooms_per_floor = fcfg["n_rooms"]

        for i in range(rooms_per_floor):
            room_num = (floor * 100) + (i + 1)
            room_id = f"{hostel_id}-F{floor}-R{room_num:03d}"

            # Side assignment
            if hostel_id == "H1":
                side = "right"
            elif hostel_id == "H2":
                side = "left" if i % 2 == 0 else "right"
            else:
                # H3: alternate sides, right=trees, left=canteen
                side = "right" if i % 2 == 0 else "left"

            base_temp = compute_base_temp(hostel_id, floor, i, rooms_per_floor, side)

            # H3 higher floors are hotter
            thermal_load = round(
                base_temp * (sharing / 5) * random.uniform(0.85, 1.15), 2
            )

            room = {
                "room_id": room_id,
                "hostel": hostel_id,
                "floor": floor,
                "room_number": room_num,
                "capacity": sharing,
                "current_occupants": random.randint(sharing - 1, sharing),
                "base_temperature": base_temp,
                "fans": 3,
                "position_in_corridor": i,
                "is_corner_room": (i == 0 or i == rooms_per_floor - 1),
                "layout_side": side,
                "thermal_load_index": thermal_load,
                "energy_waste_score": 0.0,
                "env_context": {
                    "outdoor_temp": OUTDOOR_TEMP_APRIL_MAY,
                    "humidity_pct": HUMIDITY_PCT,
                    "side": side,
                    "floor_heat_factor": floor * 0.8 if hostel_id == "H3" else 0
                }
            }
            rooms.append(room)

        # Study rooms for H3 F1-F4
        if hostel_id == "H3" and fcfg["has_study"]:
            study_temp = compute_base_temp("H3", floor, rooms_per_floor, rooms_per_floor, "right")
            study_temp -= 1.0  # slightly cooler, less occupancy heat
            rooms.append({
                "room_id": f"H3-F{floor}-STUDY",
                "hostel": "H3",
                "floor": floor,
                "room_number": 900 + floor,
                "capacity": 25,
                "current_occupants": random.randint(5, 20),
                "base_temperature": round(study_temp, 1),
                "fans": 4,
                "position_in_corridor": rooms_per_floor,
                "is_corner_room": False,
                "layout_side": "end",
                "thermal_load_index": round(study_temp * 0.65 * random.uniform(0.9, 1.1), 2),
                "energy_waste_score": 0.0,
                "env_context": {"outdoor_temp": OUTDOOR_TEMP_APRIL_MAY, "humidity_pct": HUMIDITY_PCT}
            })

        # Mess for H3 GF — all 1600 students come here
        if hostel_id == "H3" and fcfg["has_mess"]:
            # Mess is hottest zone: cooking heat + 1600 people body heat + canteen next door
            mess_temp = OUTDOOR_TEMP_APRIL_MAY + 5.5  # +5.5°C from cooking + body heat
            rooms.append({
                "room_id": "H3-F0-MESS",
                "hostel": "H3",
                "floor": 0,
                "room_number": 999,
                "capacity": 200,   # large mess hall
                "current_occupants": random.randint(50, 150),
                "base_temperature": round(mess_temp, 1),
                "fans": 12,
                "position_in_corridor": -1,
                "is_corner_room": False,
                "layout_side": "left",   # canteen side
                "thermal_load_index": round(mess_temp * 1.4, 2),
                "energy_waste_score": 0.0,
                "env_context": {
                    "outdoor_temp": OUTDOOR_TEMP_APRIL_MAY,
                    "humidity_pct": HUMIDITY_PCT,
                    "note": "All 1600 students (H1+H2+H3) eat here. Peak at 7-8:30, 12-1:40, 19-20:30"
                }
            })

    # H1 study hall
    if hostel_id == "H1":
        # Study hall on 2nd floor, tree-shaded side
        study_temp = compute_base_temp("H1", 0, 50, 100, "right") - 0.5
        rooms.append({
            "room_id": "H1-F0-STUDY",
            "hostel": "H1",
            "floor": 0,
            "room_number": 900,
            "capacity": 30,
            "current_occupants": random.randint(5, 25),
            "base_temperature": round(study_temp, 1),
            "fans": 5,
            "position_in_corridor": -1,
            "is_corner_room": False,
            "layout_side": "end",
            "thermal_load_index": round(study_temp * 0.7, 2),
            "energy_waste_score": 0.0,
            "env_context": {"outdoor_temp": OUTDOOR_TEMP_APRIL_MAY, "humidity_pct": HUMIDITY_PCT}
        })

    return rooms


# ─── Occupancy Schedule Generator ────────────────────────────────────────────

def get_occupancy_rate(hostel_id: str, hour: int, is_weekend: bool) -> float:
    """
    Returns expected occupancy rate (0–1) for a given hour.
    Based on real schedules:
    - Classes 8:20–3:30 for H1/H2, more free for H3
    - Most students stay back on weekends (85%)
    - Mess times pull students OUT of rooms (they walk to H3 GF)
    """
    config = HOSTELS[hostel_id]
    cs = config["class_schedule"]["start"]
    ce = config["class_schedule"]["end"]
    ff = config["free_period_factor"]
    wr = config["weekend_stay_rate"]

    # Base occupancy by time
    if 0 <= hour < 6:
        rate = 0.95       # deep night, everyone sleeping
    elif 6 <= hour < 7:
        rate = 0.80       # early risers waking up
    elif 7 <= hour < 9:
        # Breakfast window — students leave rooms for mess
        rate = 0.55 if not is_weekend else 0.50
    elif 9 <= hour < cs and not is_weekend:
        rate = 0.65       # post-breakfast, pre-class prep
    elif cs <= hour < 12 and not is_weekend:
        rate = ff + random.uniform(-0.04, 0.04)  # class hours
    elif 12 <= hour < 14:
        # Lunch window — students leave rooms for H3 mess
        rate = 0.40 if not is_weekend else 0.55
    elif 14 <= hour < ce and not is_weekend:
        rate = ff + random.uniform(-0.04, 0.04)  # afternoon class
    elif ce <= hour < 19:
        # Post class / evening — most back in rooms
        rate = 0.82 + random.uniform(-0.06, 0.06)
    elif 19 <= hour < 21:
        # Dinner window — students leave for mess again
        rate = 0.50
    elif 21 <= hour < 23:
        rate = 0.90       # back after dinner, studying/relaxing
    else:
        rate = 0.95       # late night

    # Weekends: no classes, most stay back, slightly higher overall
    if is_weekend:
        if 9 <= hour < 19:
            rate = wr * 0.85 + random.uniform(-0.05, 0.05)
        elif 19 <= hour < 21:
            rate = 0.50   # dinner
        else:
            rate = min(1.0, rate * 1.1)

    return round(np.clip(rate, 0.0, 1.0), 3)


def get_mess_occupancy(hour: int, is_weekend: bool) -> float:
    """
    H3 GF Mess gets all ~1600 students during meal windows.
    Returns fraction of mess capacity being used (0–1).
    """
    windows = MESS_WINDOWS["weekend"] if is_weekend else MESS_WINDOWS["weekday"]
    for start, end in windows:
        if start <= hour < end:
            # Peak in middle of window
            mid = (start + end) / 2
            proximity = 1 - abs(hour - mid) / ((end - start) / 2)
            return round(min(1.0, 0.6 + proximity * 0.4), 3)
    return round(random.uniform(0.05, 0.15), 3)   # near-empty outside meal times

def generate_occupancy_timeseries(hostel_id: str, days: int = 7) -> pd.DataFrame:
    """Generate hourly occupancy data for a week with real Chennai schedules."""
    records = []
    base_date = datetime(2024, 4, 15)   # April — peak heat month

    for day in range(days):
        is_weekend = day >= 5
        current_date = base_date + timedelta(days=day)
        # Outdoor temp varies: hotter midday, cooler at night
        for hour in range(24):
            outdoor_t = OUTDOOR_TEMP_NIGHT + (OUTDOOR_TEMP_APRIL_MAY - OUTDOOR_TEMP_NIGHT) * \
                        max(0, np.sin(np.pi * (hour - 6) / 14)) if 6 <= hour <= 20 else OUTDOOR_TEMP_NIGHT

            rate = get_occupancy_rate(hostel_id, hour, is_weekend)

            # Mess occupancy for H3
            mess_rate = get_mess_occupancy(hour, is_weekend) if hostel_id == "H3" else 0

            HOSTEL_FANS = {"H1": 100, "H2": 100, "H3": 125}
            records.append({
                "hostel": hostel_id,
                "datetime": current_date + timedelta(hours=hour),
                "hour": hour,
                "day_of_week": current_date.strftime("%A"),
                "is_weekend": is_weekend,
                "occupancy_rate": rate,
                "mess_occupancy_rate": mess_rate,
                "outdoor_temp_c": round(outdoor_t, 1),
                "estimated_fans_on": int(rate * HOSTEL_FANS.get(hostel_id, 100)),
                "energy_kwh": round(rate * HOSTEL_FANS.get(hostel_id, 100) * 0.075, 2)
            })
    return pd.DataFrame(records)


# ─── Graph Edge Generator ─────────────────────────────────────────────────────

def generate_edges(rooms: list[dict]) -> list[dict]:
    """
    Generate edges between rooms based on:
    - Physical adjacency (corridor neighbors)
    - Thermal similarity (|temp difference|)
    """
    edges = []
    room_map = {r["room_id"]: r for r in rooms}
    room_list = [r for r in rooms if r["position_in_corridor"] >= 0]

    # Sort by floor then position
    room_list.sort(key=lambda x: (x["floor"], x["position_in_corridor"]))

    # Corridor adjacency edges
    for i in range(len(room_list) - 1):
        r1 = room_list[i]
        r2 = room_list[i + 1]

        if r1["floor"] == r2["floor"] and r1["hostel"] == r2["hostel"]:
            temp_diff = abs(r1["base_temperature"] - r2["base_temperature"])
            distance = abs(r1["position_in_corridor"] - r2["position_in_corridor"])
            weight = round(temp_diff * 0.6 + distance * 0.4, 3)
            edges.append({
                "source": r1["room_id"],
                "target": r2["room_id"],
                "weight": weight,
                "temp_diff": round(temp_diff, 2),
                "distance": distance,
                "edge_type": "corridor_adjacent"
            })

    # Cross-floor edges for H3 (stairwell connections)
    if rooms and rooms[0]["hostel"] == "H3":
        by_floor = {}
        for r in room_list:
            by_floor.setdefault(r["floor"], []).append(r)

        for floor in range(3):
            floor_rooms = by_floor.get(floor, [])
            next_floor_rooms = by_floor.get(floor + 1, [])
            if floor_rooms and next_floor_rooms:
                # Connect first room of each floor via stairwell
                r1 = floor_rooms[0]
                r2 = next_floor_rooms[0]
                temp_diff = abs(r1["base_temperature"] - r2["base_temperature"])
                edges.append({
                    "source": r1["room_id"],
                    "target": r2["room_id"],
                    "weight": round(temp_diff * 0.5 + 1.5, 3),
                    "temp_diff": round(temp_diff, 2),
                    "distance": 1,
                    "edge_type": "stairwell"
                })

    return edges


# ─── Main Export ──────────────────────────────────────────────────────────────

def generate_all(output_dir: str = "data/processed"):
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs("data/raw", exist_ok=True)

    all_rooms = []
    all_edges = []
    campus_graph = {"nodes": [], "edges": [], "hostels": {}}

    for hostel_id in HOSTELS:
        print(f"Generating data for {hostel_id}...")

        # Rooms
        rooms = generate_rooms(hostel_id)
        edges = generate_edges(rooms)

        all_rooms.extend(rooms)
        all_edges.extend(edges)

        # Per-hostel JSON
        hostel_data = {
            "hostel_id": hostel_id,
            "config": HOSTELS[hostel_id],
            "rooms": rooms,
            "edges": edges,
            "stats": {
                "total_rooms": len(rooms),
                "total_fans": sum(r["fans"] for r in rooms),
                "avg_thermal_load": round(np.mean([r["thermal_load_index"] for r in rooms]), 2),
                "max_temp_room": max(rooms, key=lambda x: x["base_temperature"])["room_id"],
            }
        }

        with open(f"{output_dir}/{hostel_id}_graph.json", "w") as f:
            json.dump(hostel_data, f, indent=2)

        # Occupancy timeseries
        occ_df = generate_occupancy_timeseries(hostel_id)
        occ_df["datetime"] = occ_df["datetime"].astype(str)
        occ_df.to_csv(f"data/raw/{hostel_id}_occupancy.csv", index=False)

        campus_graph["hostels"][hostel_id] = hostel_data

    # Campus-wide combined graph
    campus_graph["nodes"] = all_rooms
    campus_graph["edges"] = all_edges
    campus_graph["summary"] = {
        "total_rooms": len(all_rooms),
        "total_students": sum(HOSTELS[h]["students"] for h in HOSTELS),
        "total_fans": sum(r["fans"] for r in all_rooms),
        "hostels": list(HOSTELS.keys())
    }

    with open(f"{output_dir}/campus_graph.json", "w") as f:
        json.dump(campus_graph, f, indent=2)

    print(f"\n✅ Data generation complete.")
    print(f"   Rooms: {len(all_rooms)} | Edges: {len(all_edges)}")
    print(f"   Output: {output_dir}/")
    return campus_graph


if __name__ == "__main__":
    generate_all()
