# rules.py
from datetime import timedelta

def intervals_overlap(a_start, a_end, b_start, b_end):
    return not (a_end <= b_start or b_end <= a_start)

def flight_window(dep_time, arr_time, buffer_before_minutes=60, buffer_after_minutes=30):
    start = dep_time - timedelta(minutes=buffer_before_minutes)
    end = arr_time + timedelta(minutes=buffer_after_minutes)
    return start, end

def crew_is_available_for_window(duty_blocks, rosters, window_start, window_end):
    for d in duty_blocks:
        # db rows should have 'start_time' and 'end_time' as datetimes
        if intervals_overlap(d['start_time'], d['end_time'], window_start, window_end):
            return False
    for r in rosters:
        if intervals_overlap(r['dep_time'], r['arr_time'], window_start, window_end):
            return False
    return True

def crew_qualified_for_aircraft(qualifications, aircraft_type):
    if not qualifications:
        return False
    q = qualifications.strip()
    try:
        import json
        parsed = json.loads(q)
        if isinstance(parsed, list):
            return aircraft_type in parsed
    except Exception:
        pass
    return aircraft_type.lower() in q.lower()
