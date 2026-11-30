"""Convert running workouts from an Apple Health export into FIT files for load_runs.py.

Usage (from the repo root):
    .venv/bin/python pipeline/convert_apple_health.py <export_dir> [--out data/raw/fit] [--overwrite]

<export_dir> is the folder unzipped from Health app > profile > Export All Health Data. It must
contain export.xml. Routes come from workout-routes/*.gpx when present.

Each running workout becomes one FIT file named like the watch files (YYYY-MM-DD-HHMMSS-...),
so load_runs.py reads it unchanged. The run ID is the start time, so a workout that is also
imported from another app with the same start time replaces that run instead of duplicating it.
"""

import argparse
import bisect
import math
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from garmin_fit_sdk import Encoder

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "data" / "raw" / "fit"

RUNNING = "HKWorkoutActivityTypeRunning"
HEART_RATE = "HKQuantityTypeIdentifierHeartRate"
INDOOR_KEY = "HKIndoorWorkout"

# FIT global message numbers (from the FIT profile)
MESG_SPORT, MESG_FILE_ID, MESG_SESSION, MESG_LAP, MESG_RECORD, MESG_ACTIVITY = 12, 0, 18, 19, 20, 34

METERS_PER_UNIT = {"m": 1.0, "km": 1000.0, "mi": 1609.344, "ft": 0.3048}
SECONDS_PER_UNIT = {"s": 1.0, "min": 60.0, "hr": 3600.0}
EARTH_RADIUS_M = 6371008.8
SEMICIRCLES_PER_DEGREE = 2**31 / 180


@dataclass
class Workout:
    start: datetime  # aware, offset from the export (local wall clock is start.replace(tzinfo=None))
    end: datetime
    timer_seconds: float
    distance_m: float | None
    energy_kcal: float | None
    indoor: bool
    route_path: str | None  # relative to the export folder


@dataclass
class Point:
    time: datetime  # aware UTC
    lat: float
    lon: float
    ele: float | None


def parse_apple_date(text):
    """Apple dates look like '2026-05-02 06:30:00 -0700'."""
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S %z")


def _as_utc(value):
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def read_workouts(export_xml):
    """Return every running workout. Records are discarded as the file is streamed."""
    workouts = []
    for _, elem in ET.iterparse(export_xml, events=("end",)):
        if elem.tag == "Workout" and elem.get("workoutActivityType") == RUNNING:
            workouts.append(_workout_from_element(elem))
            elem.clear()
        elif elem.tag == "Record":
            elem.clear()
    return workouts


def _workout_from_element(elem):
    start = parse_apple_date(elem.get("startDate"))
    end = parse_apple_date(elem.get("endDate"))

    duration = elem.get("duration")
    if duration:
        timer = float(duration) * SECONDS_PER_UNIT[elem.get("durationUnit", "min")]
    else:
        timer = (end - start).total_seconds()

    distance = None
    if elem.get("totalDistance"):
        unit = elem.get("totalDistanceUnit", "km")
        distance = float(elem.get("totalDistance")) * METERS_PER_UNIT[unit]

    energy = None
    if elem.get("totalEnergyBurned") and elem.get("totalEnergyBurnedUnit", "kcal") == "kcal":
        energy = float(elem.get("totalEnergyBurned"))

    indoor = any(
        entry.get("key") == INDOOR_KEY and entry.get("value") == "1"
        for entry in elem.findall("MetadataEntry")
    )
    route = elem.find("WorkoutRoute/FileReference")
    route_path = route.get("path").lstrip("/") if route is not None and route.get("path") else None

    return Workout(start, end, timer, distance, energy, indoor, route_path)


def read_heart_rates(export_xml, first, last):
    """Return sorted (time, bpm) heart-rate samples between first and last."""
    samples = []
    for _, elem in ET.iterparse(export_xml, events=("end",)):
        if elem.tag == "Record" and elem.get("type") == HEART_RATE:
            when = parse_apple_date(elem.get("startDate"))
            if first <= when <= last:
                samples.append((when, float(elem.get("value"))))
        if elem.tag in ("Record", "Workout"):
            elem.clear()
    samples.sort()
    return samples


def read_route(gpx_path):
    """Return the track points of a GPX route, in order."""
    points = []
    for el in ET.parse(gpx_path).getroot().iter():
        if not el.tag.endswith("trkpt"):
            continue
        children = {child.tag.rsplit("}", 1)[-1]: child for child in el}
        if "time" not in children:
            continue
        ele = children.get("ele")
        points.append(
            Point(
                time=_as_utc(datetime.fromisoformat(children["time"].text.strip())),
                lat=float(el.get("lat")),
                lon=float(el.get("lon")),
                ele=float(ele.text) if ele is not None else None,
            )
        )
    return points


def haversine_m(a, b):
    """Great-circle distance in meters between two Points."""
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    dlat = lat2 - lat1
    dlon = math.radians(b.lon - a.lon)
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


def _drop_empty(mesg):
    return {key: value for key, value in mesg.items() if value is not None}


def encode_workout(workout, heart_rates, route):
    """Build the FIT bytes for one workout.

    heart_rates: sorted [(time, bpm)] inside the workout window.
    route: [Point] in order, possibly empty.
    """
    start_utc = _as_utc(workout.start)
    end_utc = _as_utc(workout.end)
    hr_times = [t for t, _ in heart_rates]
    bpm_values = [bpm for _, bpm in heart_rates]

    encoder = Encoder()
    encoder.write_mesg(
        {
            "mesg_num": MESG_FILE_ID,
            "type": "activity",
            "manufacturer": "development",
            "product": 0,
            "serial_number": 1,
            "time_created": start_utc,
        }
    )

    # Records: one per GPS point when a route exists, otherwise one per heart-rate sample.
    if route:
        times = [p.time for p in route]
    else:
        times = hr_times

    distance_total = 0.0
    previous = None
    for index, when in enumerate(times):
        record = {"mesg_num": MESG_RECORD, "timestamp": when}
        if route:
            point = route[index]
            record["position_lat"] = round(point.lat * SEMICIRCLES_PER_DEGREE)
            record["position_long"] = round(point.lon * SEMICIRCLES_PER_DEGREE)
            record["altitude"] = point.ele
            if previous is not None:
                step = haversine_m(previous, point)
                elapsed = (point.time - previous.time).total_seconds()
                distance_total += step
                if elapsed > 0:
                    record["speed"] = step / elapsed
            record["distance"] = distance_total
            previous = point
        pos = bisect.bisect_right(hr_times, when) - 1
        if pos >= 0:
            record["heart_rate"] = round(bpm_values[pos])
        encoder.write_mesg(_drop_empty(record))

    distance = workout.distance_m
    if distance is None and route:
        distance = distance_total
    ascent = None
    elevations = [p.ele for p in route if p.ele is not None]
    if elevations:
        ascent = sum(max(b - a, 0.0) for a, b in zip(elevations, elevations[1:]))
    elapsed = (end_utc - start_utc).total_seconds()
    sub_sport = "treadmill" if workout.indoor else "generic"
    avg_hr = round(sum(bpm_values) / len(bpm_values)) if bpm_values else None
    max_hr = round(max(bpm_values)) if bpm_values else None
    summary = {
        "start_time": start_utc,
        "timestamp": end_utc,
        "total_elapsed_time": elapsed,
        "total_timer_time": workout.timer_seconds,
        "total_distance": distance,
        "total_calories": round(workout.energy_kcal) if workout.energy_kcal else None,
        "avg_heart_rate": avg_hr,
        "max_heart_rate": max_hr,
        "total_ascent": ascent,
        "avg_speed": distance / workout.timer_seconds if distance and workout.timer_seconds else None,
        "sport": "running",
        "sub_sport": sub_sport,
        "first_lap_index": 0,
        "num_laps": 1,
    }
    encoder.write_mesg({"mesg_num": MESG_SESSION, **_drop_empty(summary)})
    encoder.write_mesg(
        _drop_empty(
            {
                "mesg_num": MESG_LAP,
                "message_index": 0,
                "start_time": start_utc,
                "timestamp": end_utc,
                "total_elapsed_time": elapsed,
                "total_timer_time": workout.timer_seconds,
                "total_distance": distance,
            }
        )
    )
    encoder.write_mesg({"mesg_num": MESG_SPORT, "sport": "running", "sub_sport": sub_sport})
    encoder.write_mesg(
        {
            "mesg_num": MESG_ACTIVITY,
            "timestamp": end_utc,
            "num_sessions": 1,
            "type": "manual",
            "event": "activity",
            "event_type": "stop",
            # The loader subtracts timestamp from local_timestamp to get the time zone, so the
            # wall-clock time is stored as if it were UTC.
            "local_timestamp": workout.start.replace(tzinfo=timezone.utc),
        }
    )
    return encoder.close()


def output_name(workout):
    """YYYY-MM-DD-HHMMSS-<Indoor|Outdoor> Running-Apple Health.fit, using the local start time."""
    place = "Indoor" if workout.indoor else "Outdoor"
    return f"{workout.start:%Y-%m-%d-%H%M%S}-{place} Running-Apple Health.fit"


def convert_export(export_dir, out_dir=DEFAULT_OUT, overwrite=False):
    """Write one FIT file per running workout. Returns the paths written."""
    export_dir = Path(export_dir)
    out_dir = Path(out_dir)
    export_xml = export_dir / "export.xml"
    workouts = read_workouts(export_xml)
    if not workouts:
        return []

    heart_rates = read_heart_rates(
        export_xml,
        min(w.start for w in workouts),
        max(w.end for w in workouts),
    )
    hr_times = [t for t, _ in heart_rates]

    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    seen_names = set()
    for workout in workouts:
        name = output_name(workout)
        # Two workouts with the same start time share a run ID. Keep the first one, so an export
        # can't produce two files (or two database documents) for the same run.
        if name in seen_names:
            continue
        seen_names.add(name)
        target = out_dir / name
        if target.exists() and not overwrite:
            continue
        lo = bisect.bisect_left(hr_times, workout.start)
        hi = bisect.bisect_right(hr_times, workout.end)
        route = []
        if workout.route_path and (export_dir / workout.route_path).exists():
            route = read_route(export_dir / workout.route_path)
        target.write_bytes(encode_workout(workout, heart_rates[lo:hi], route))
        written.append(target)
    return written


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("export_dir", help="folder containing export.xml from the Apple Health export")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="where to write FIT files")
    parser.add_argument("--overwrite", action="store_true", help="replace FIT files that already exist")
    args = parser.parse_args()

    written = convert_export(args.export_dir, args.out, args.overwrite)
    print(f"Wrote {len(written)} running workout(s) to {args.out}")
    for path in written:
        print(f"  {path.name}")


if __name__ == "__main__":
    main()
