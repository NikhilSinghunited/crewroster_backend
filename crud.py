# crud.py
from db import fetch_all, fetch_one, execute
from datetime import datetime
from typing import Optional, List, Dict, Any
import rules
import json

# ---------- Crew ----------
async def get_crew_list(search: Optional[str]=None, base: Optional[str]=None, role: Optional[str]=None, page:int=1, limit:int=50):
    q = "SELECT * FROM crew_members WHERE 1=1"
    params = []
    if search:
        q += " AND (full_name LIKE %s OR crew_code LIKE %s OR qualifications LIKE %s)"
        like = f"%{search}%"
        params += [like, like, like]
    if base:
        q += " AND base_airport = %s"
        params.append(base)
    if role:
        q += " AND role = %s"
        params.append(role)
    offset = (page-1)*limit
    q += " ORDER BY full_name LIMIT %s OFFSET %s"
    params += [limit, offset]
    return await fetch_all(q, tuple(params))

async def get_crew_by_id(crew_id: int):
    return await fetch_one("SELECT * FROM crew_members WHERE id=%s", (crew_id,))

async def create_crew(data: dict):
    q = """
    INSERT INTO crew_members (crew_code, full_name, role, `rank`, base_airport, qualifications, phone, email, passport_no, medical_valid_until)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """
    params = (
        data.get("crew_code"),
        data.get("full_name"),
        data.get("role"),
        data.get("rank"),
        data.get("base_airport"),
        data.get("qualifications"),
        data.get("phone"),
        data.get("email"),
        data.get("passport_no"),
        data.get("medical_valid_until"),
    )
    new_id = await execute(q, params)
    return await get_crew_by_id(new_id)

async def update_crew(crew_id: int, updates: dict):
    parts = []
    params = []
    for k, v in updates.items():
        parts.append(f"{k}=%s")
        params.append(v)
    if not parts:
        return await get_crew_by_id(crew_id)
    params.append(crew_id)
    q = "UPDATE crew_members SET " + ", ".join(parts) + " WHERE id=%s"
    await execute(q, tuple(params))
    return await get_crew_by_id(crew_id)

async def toggle_crew_status(crew_id:int):
    row = await get_crew_by_id(crew_id)
    if not row:
        return None
    new_status = 'inactive' if row.get('status') == 'active' else 'active'
    await execute("UPDATE crew_members SET status=%s WHERE id=%s", (new_status, crew_id))
    await execute("INSERT INTO audit_logs (actor, action, details) VALUES (%s,%s,%s)", ('system','toggle_crew', json.dumps({'crew_id': crew_id, 'status': new_status})))
    return await get_crew_by_id(crew_id)

# ---------- Flights ----------
async def get_flights(date_from: Optional[str] = None, date_to: Optional[str] = None, page:int=1, limit:int=100):
    q = "SELECT * FROM flights WHERE 1=1"
    params = []
    if date_from:
        q += " AND flight_date >= %s"; params.append(date_from)
    if date_to:
        q += " AND flight_date <= %s"; params.append(date_to)
    offset = (page-1)*limit
    q += " ORDER BY dep_time LIMIT %s OFFSET %s"; params += [limit, offset]
    return await fetch_all(q, tuple(params))

async def get_flight_by_id(flight_id:int):
    return await fetch_one("SELECT * FROM flights WHERE id=%s", (flight_id,))

async def create_flight(data:dict):
    q = """INSERT INTO flights (flight_no, flight_date, dep_airport, arr_airport, dep_time, arr_time, aircraft_type, seats, required_pilots, required_cabin, status)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)"""
    params = (data['flight_no'], data['flight_date'], data['dep_airport'], data['arr_airport'], data['dep_time'], data['arr_time'], data['aircraft_type'], data['seats'], data.get('required_pilots',2), data.get('required_cabin',0), data.get('status','scheduled'))
    new_id = await execute(q, params)
    return await get_flight_by_id(new_id)

# ---------- Rosters ----------
async def get_roster_for_flight(flight_id:int):
    q = """
    SELECT r.*, c.full_name, c.role AS crew_role, f.flight_no, f.dep_time, f.arr_time
    FROM rosters r
    JOIN crew_members c ON r.crew_id = c.id
    JOIN flights f ON r.flight_id = f.id
    WHERE r.flight_id = %s
    ORDER BY r.role_on_flight, c.full_name
    """
    return await fetch_all(q, (flight_id,))

async def get_rosters(search: Optional[str] = None, page:int=1, limit:int=100):
    q = """
    SELECT r.*, f.flight_no, f.dep_time, f.arr_time, c.full_name
    FROM rosters r
    JOIN flights f ON r.flight_id=f.id
    JOIN crew_members c ON r.crew_id=c.id
    WHERE 1=1
    """
    params = []
    if search:
        q += " AND (f.flight_no LIKE %s OR c.full_name LIKE %s)"
        like = f"%{search}%"
        params += [like, like]
    offset = (page-1)*limit
    q += " ORDER BY f.dep_time DESC LIMIT %s OFFSET %s"
    params += [limit, offset]
    return await fetch_all(q, tuple(params))

async def assign_crew_to_flight(flight_id:int, crew_id:int, role_on_flight:str = None, assigned_by:str="system"):
    exists = await fetch_one("SELECT id FROM rosters WHERE flight_id=%s AND crew_id=%s", (flight_id, crew_id))
    if exists:
        await execute("UPDATE rosters SET role_on_flight=%s, status='assigned', assigned_at=NOW() WHERE id=%s", (role_on_flight, exists['id']))
        roster_id = exists['id']
    else:
        roster_id = await execute("INSERT INTO rosters (flight_id, crew_id, role_on_flight, status, created_by) VALUES (%s,%s,%s,%s,%s)", (flight_id, crew_id, role_on_flight or '', 'assigned', assigned_by))
    await execute("INSERT INTO audit_logs (actor, action, details) VALUES (%s,%s,%s)", (assigned_by,'assign_roster', json.dumps({'flight_id': flight_id, 'crew_id': crew_id, 'role': role_on_flight})))
    return roster_id

async def unassign_crew_from_flight(flight_id:int, crew_id:int):
    await execute("UPDATE rosters SET status='released' WHERE flight_id=%s AND crew_id=%s", (flight_id, crew_id))
    await execute("INSERT INTO audit_logs (actor, action, details) VALUES (%s,%s,%s)", ('system','unassign_roster', json.dumps({'flight_id': flight_id, 'crew_id': crew_id})))
    return True

async def release_rosters_for_flight(flight_id:int, actor:str="system"):
    await execute("UPDATE rosters SET status='released' WHERE flight_id=%s", (flight_id,))
    await execute("INSERT INTO audit_logs (actor, action, details) VALUES (%s,%s,%s)", (actor, 'release_rosters', json.dumps({'flight_id': flight_id})))

# ---------- Approvals / Requests ----------
async def get_approvals(status: Optional[str] = None, search: Optional[str] = None, page:int=1, limit:int=100):
    q = "SELECT cr.*, c.full_name FROM crew_requests cr JOIN crew_members c ON cr.crew_id=c.id WHERE 1=1"
    params=[]
    if status:
        q += " AND cr.status = %s"; params.append(status)
    if search:
        like=f"%{search}%"; q += " AND (c.full_name LIKE %s OR cr.request_data LIKE %s)"; params += [like, like]
    offset = (page-1)*limit
    q += " ORDER BY cr.requested_at DESC LIMIT %s OFFSET %s"; params += [limit, offset]
    return await fetch_all(q, tuple(params))

async def set_approval_status(request_id:int, new_status:str, actor:str="system"):
    await execute("UPDATE crew_requests SET status=%s WHERE id=%s", (new_status, request_id))
    await execute("INSERT INTO audit_logs (actor, action, details) VALUES (%s,%s,%s)", (actor, f"request_{new_status}", json.dumps({'id': request_id})))
    return await fetch_one("SELECT * FROM crew_requests WHERE id=%s", (request_id,))

# ---------- Disruptions ----------
async def create_disruption(flight_id:int, type_:str, reason:Optional[str]=None, est_resumption:Optional[str]=None):
    await execute("INSERT INTO disruptions (flight_id, type, reported_at, reason, est_resumption) VALUES (%s,%s,NOW(),%s,%s)", (flight_id, type_, reason, est_resumption))
    await execute("INSERT INTO audit_logs (actor, action, details) VALUES (%s,%s,%s)", ('system', 'create_disruption', json.dumps({'flight_id': flight_id, 'type': type_, 'reason': reason})))

# ---------- Notifications ----------
async def create_notification(recipient_crew_id: Optional[int], message: str):
    await execute("INSERT INTO notifications (recipient_crew_id, message) VALUES (%s,%s)", (recipient_crew_id, message))

async def list_notifications(crew_id: Optional[int] = None, unread_only: bool = False):
    q = "SELECT * FROM notifications WHERE 1=1"
    params=[]
    if crew_id is not None:
        q += " AND recipient_crew_id=%s"; params.append(crew_id)
    if unread_only:
        q += " AND read_flag=0"
    q += " ORDER BY created_at DESC"
    return await fetch_all(q, tuple(params))

# ---------- Helper funcs used by auto roster ----------
async def get_crew_duty_blocks(crew_id:int, ws, we):
    q = "SELECT start_time, end_time FROM duty_blocks WHERE crew_id=%s AND NOT (end_time <= %s OR start_time >= %s)"
    return await fetch_all(q, (crew_id, ws, we))

async def get_crew_rosters_in_window(crew_id:int, ws, we):
    q = """
    SELECT f.dep_time, f.arr_time FROM rosters r
    JOIN flights f ON r.flight_id = f.id
    WHERE r.crew_id=%s AND NOT (f.arr_time <= %s OR f.dep_time >= %s)
    """
    return await fetch_all(q, (crew_id, ws, we))

async def find_eligible_crew_for_flight(flight: Dict[str,Any], role: str, limit:int=10) -> List[Dict[str,Any]]:
    base = flight['dep_airport']
    aircraft = flight['aircraft_type']
    dep_time = flight['dep_time']
    arr_time = flight['arr_time']
    window_start, window_end = rules.flight_window(dep_time, arr_time)

    # get candidate pool ordered by base match then name
    q = "SELECT id, crew_code, full_name, role, base_airport, qualifications, status FROM crew_members WHERE role=%s AND status='active' ORDER BY (base_airport = %s) DESC, full_name ASC"
    candidates = await fetch_all(q, (role, base))
    eligible = []
    for c in candidates:
        # leave check
        leave_q = "SELECT 1 FROM crew_leaves WHERE crew_id=%s AND NOT (end_date < %s OR start_date > %s) LIMIT 1"
        leave = await fetch_one(leave_q, (c['id'], window_start.date(), window_end.date()))
        if leave:
            continue
        # duty/assignment overlap
        duty_blocks = await get_crew_duty_blocks(c['id'], window_start, window_end)
        rosters = await get_crew_rosters_in_window(c['id'], window_start, window_end)
        # convert rows if necessary - aiomysql returns datetimes already
        if not rules.crew_is_available_for_window(duty_blocks, rosters, window_start, window_end):
            continue
        # qualification check for pilots
        if role == 'pilot':
            if not rules.crew_qualified_for_aircraft(c.get('qualifications'), aircraft):
                pe = await fetch_one("SELECT license_type FROM pilots_extra WHERE crew_id=%s", (c['id'],))
                if not pe:
                    continue
        eligible.append(c)
        if len(eligible) >= limit:
            break
    return eligible

async def auto_generate_roster_for_flight(flight_id:int, actor:str='system'):
    flight = await get_flight_by_id(flight_id)
    if not flight:
        return {"error":"flight not found"}
    required_pilots = int(flight.get('required_pilots') or 2)
    required_cabin = int(flight.get('required_cabin') or 0)
    # existing assigned
    existing = await fetch_all("SELECT r.id, r.crew_id, c.role as crew_role FROM rosters r JOIN crew_members c ON r.crew_id=c.id WHERE r.flight_id=%s AND r.status='assigned'", (flight_id,))
    assigned_pilots = [e for e in existing if e['crew_role']=='pilot']
    assigned_cabin = [e for e in existing if e['crew_role']=='cabin']

    # assign pilots
    num_needed_pilots = max(0, required_pilots - len(assigned_pilots))
    if num_needed_pilots > 0:
        candidates = await find_eligible_crew_for_flight(flight, 'pilot', limit=50)
        assigned_ids = {e['crew_id'] for e in existing}
        for c in candidates:
            if c['id'] in assigned_ids:
                continue
            await assign_crew_to_flight(flight_id, c['id'], 'Pilot', actor)
            assigned_ids.add(c['id'])
            num_needed_pilots -= 1
            if num_needed_pilots <= 0:
                break

    # assign cabin
    num_needed_cabin = max(0, required_cabin - len(assigned_cabin))
    if num_needed_cabin > 0:
        candidates = await find_eligible_crew_for_flight(flight, 'cabin', limit=100)
        assigned_ids = {e['crew_id'] for e in existing}
        for c in candidates:
            if c['id'] in assigned_ids:
                continue
            await assign_crew_to_flight(flight_id, c['id'], 'Cabin', actor)
            assigned_ids.add(c['id'])
            num_needed_cabin -= 1
            if num_needed_cabin <= 0:
                break

    # final check
    final = await fetch_all("SELECT c.id, c.full_name, c.role FROM rosters r JOIN crew_members c ON r.crew_id=c.id WHERE r.flight_id=%s AND r.status='assigned'", (flight_id,))
    pilots_assigned = len([x for x in final if x['role']=='pilot'])
    cabin_assigned = len([x for x in final if x['role']=='cabin'])
    unfilled = []
    if pilots_assigned < required_pilots:
        unfilled.append({"role":"pilot","needed": required_pilots - pilots_assigned})
    if cabin_assigned < required_cabin:
        unfilled.append({"role":"cabin","needed": required_cabin - cabin_assigned})
    if unfilled:
        await execute("INSERT INTO audit_logs (actor, action, details) VALUES (%s,%s,%s)", (actor, 'incomplete_roster', json.dumps({'flight_id': flight_id, 'unfilled': unfilled})))
        return {"status":"partial","unfilled":unfilled}
    return {"status":"ok"}


async def get_required_crew_for_flight(flight_id: int):
    """Get required crew composition for a flight"""
    flight = await fetch_one("""
        SELECT aircraft_type, required_pilots, required_cabin, dep_airport, arr_airport 
        FROM flights WHERE id = %s
    """, (flight_id,))
    
    if not flight:
        return None
    
    # Define role requirements based on aircraft type
    role_requirements = {
        'pilot': flight['required_pilots'],
        'cabin': flight['required_cabin']
    }
    
    return {
        'aircraft_type': flight['aircraft_type'],
        'dep_airport': flight['dep_airport'],
        'arr_airport': flight['arr_airport'],
        'role_requirements': role_requirements
    }

async def is_crew_available(crew_id: int, dep_time: datetime, arr_time: datetime):
    """Check if crew member is available during flight time"""
    # Check for overlapping rosters
    overlapping_rosters = await fetch_all("""
        SELECT r.id FROM rosters r 
        JOIN flights f ON r.flight_id = f.id 
        WHERE r.crew_id = %s 
        AND r.status = 'assigned'
        AND (
            (f.dep_time <= %s AND f.arr_time >= %s) OR
            (f.dep_time <= %s AND f.arr_time >= %s) OR
            (f.dep_time >= %s AND f.arr_time <= %s)
        )
    """, (crew_id, dep_time, dep_time, arr_time, arr_time, dep_time, arr_time))
    
    if overlapping_rosters:
        return False
    
    # Check for duty time violations (max 14 hours duty)
    previous_duty = await fetch_one("""
        SELECT SUM(total_minutes) as total_minutes 
        FROM duty_blocks 
        WHERE crew_id = %s 
        AND DATE(start_time) = DATE(%s)
    """, (crew_id, dep_time))
    
    # crud.py (inside is_crew_available)
# replace the problematic check with:
    if previous_duty and previous_duty.get('total_minutes') is not None:
        total_minutes = previous_duty['total_minutes']
        try:
            total_minutes = int(total_minutes)
        except (TypeError, ValueError):
        # unexpected value: treat as not blocking (or decide policy)
            total_minutes = 0

        if total_minutes > (14 * 60 - 60):  # Leave 1 hour buffer
            return False

    
    # Check for leaves
    on_leave = await fetch_one("""
        SELECT id FROM crew_leaves 
        WHERE crew_id = %s 
        AND %s BETWEEN start_date AND end_date
        AND status = 'approved'
    """, (crew_id, dep_time.date()))
    
    if on_leave:
        return False
    
    return True

async def get_qualified_crew(flight_requirements: dict, role: str, base_airport: str):
    """Get crew qualified for specific aircraft and role"""
    if role == 'pilot':
        query = """
            SELECT cm.*, pe.license_type, pe.total_flight_hours 
            FROM crew_members cm 
            LEFT JOIN pilots_extra pe ON cm.id = pe.crew_id 
            WHERE cm.role = 'pilot' 
            AND cm.base_airport = %s
            AND cm.status = 'active'
            AND JSON_CONTAINS(cm.qualifications, JSON_QUOTE(%s))
        """
    else:  # cabin crew
        query = """
            SELECT cm.* 
            FROM crew_members cm 
            WHERE cm.role = 'cabin' 
            AND cm.base_airport = %s
            AND cm.status = 'active'
            AND JSON_CONTAINS(cm.qualifications, JSON_QUOTE(%s))
        """
    
    return await fetch_all(query, (base_airport, flight_requirements['aircraft_type']))


async def assign_crew_to_flight(flight_id: int, crew_id: int, role_on_flight: str = None, assigned_by: str = "system"):
    """Assign crew to flight with validation and duty tracking"""
    # Check if crew is qualified for this flight
    flight = await get_flight_by_id(flight_id)
    crew = await get_crew_by_id(crew_id)
    
    if not flight or not crew:
        return None
    
    # Verify qualifications
    if crew['role'] == 'pilot':
        qualifications = json.loads(crew.get('qualifications', '[]'))
        if flight['aircraft_type'] not in qualifications:
            # Create notification about qualification mismatch
            await create_notification(crew_id, 
                f"Cannot assign to flight {flight['flight_no']}: Not qualified for {flight['aircraft_type']}")
            return None
    
    # Check availability
    if not await is_crew_available(crew_id, flight['dep_time'], flight['arr_time']):
        await create_notification(crew_id, 
            f"Cannot assign to flight {flight['flight_no']}: Not available during flight time")
        return None
    
    # Perform assignment
    exists = await fetch_one("SELECT id FROM rosters WHERE flight_id=%s AND crew_id=%s", (flight_id, crew_id))
    if exists:
        await execute("UPDATE rosters SET role_on_flight=%s, status='assigned', assigned_at=NOW() WHERE id=%s", 
                     (role_on_flight, exists['id']))
        roster_id = exists['id']
    else:
        roster_id = await execute("""
            INSERT INTO rosters (flight_id, crew_id, role_on_flight, status, created_by) 
            VALUES (%s,%s,%s,%s,%s)
        """, (flight_id, crew_id, role_on_flight or '', 'assigned', assigned_by))
    
    # Create duty block for tracking
    duty_minutes = int((flight['arr_time'] - flight['dep_time']).total_seconds() / 60)
    await execute("""
        INSERT INTO duty_blocks (crew_id, start_time, end_time, total_minutes, notes)
        VALUES (%s, %s, %s, %s, %s)
    """, (crew_id, flight['dep_time'], flight['arr_time'], duty_minutes, 
          f"Flight {flight['flight_no']} {flight['dep_airport']}-{flight['arr_airport']}"))
    
    # Log the assignment
    await execute("""
        INSERT INTO audit_logs (actor, action, details)
        VALUES (%s, %s, %s)
    """, (assigned_by, 'assign_roster', 
         json.dumps({
             'flight_id': flight_id, 
             'crew_id': crew_id, 
             'role': role_on_flight,
             'flight_no': flight['flight_no']
         })))
    
    return roster_id

async def check_flight_crew_availability(flight_id: int):
    """Check available crew for a specific flight with detailed information"""
    flight = await get_flight_by_id(flight_id)
    if not flight:
        return None
    
    requirements = await get_required_crew_for_flight(flight_id)
    result = {
        'flight': flight,
        'requirements': requirements,
        'available_crew': {
            'pilot': {'captains': [], 'first_officers': []},
            'cabin': {'senior': [], 'regular': []}
        },
        'unavailable_crew': {
            'pilot': [],
            'cabin': []
        }
    }
    
    # Check available pilots
    qualified_pilots = await get_qualified_crew(requirements, 'pilot', flight['dep_airport'])
    for pilot in qualified_pilots:
        availability = await is_crew_available(pilot['id'], flight['dep_time'], flight['arr_time'])
        crew_info = {
            **pilot,
            'available': availability,
            'reason': 'Available' if availability else 'Conflict or unavailable'
        }
        
        if availability:
            if pilot.get('rank') == 'Captain':
                result['available_crew']['pilot']['captains'].append(crew_info)
            else:
                result['available_crew']['pilot']['first_officers'].append(crew_info)
        else:
            result['unavailable_crew']['pilot'].append(crew_info)
    
    # Check available cabin crew
    qualified_cabin = await get_qualified_crew(requirements, 'cabin', flight['dep_airport'])
    for crew in qualified_cabin:
        availability = await is_crew_available(crew['id'], flight['dep_time'], flight['arr_time'])
        crew_info = {
            **crew,
            'available': availability,
            'reason': 'Available' if availability else 'Conflict or unavailable'
        }
        
        if availability:
            if crew.get('rank') == 'Senior Attendant':
                result['available_crew']['cabin']['senior'].append(crew_info)
            else:
                result['available_crew']['cabin']['regular'].append(crew_info)
        else:
            result['unavailable_crew']['cabin'].append(crew_info)
    
    return result

async def get_crew_current_location(crew_id: int, date: str):
    """Determine crew's current location based on assignments"""
    # Get most recent flight assignment that ended before now
    current_assignment = await fetch_one("""
        SELECT f.arr_airport, f.arr_time 
        FROM rosters r 
        JOIN flights f ON r.flight_id = f.id 
        WHERE r.crew_id = %s 
        AND DATE(f.arr_time) = %s 
        AND f.arr_time <= NOW()
        ORDER BY f.arr_time DESC 
        LIMIT 1
    """, (crew_id, date))
    
    if current_assignment:
        return {
            "airport": current_assignment['arr_airport'],
            "since": current_assignment['arr_time'],
            "type": "post-flight"
        }
    
    # If no recent flight, check if at base
    crew = await get_crew_by_id(crew_id)
    if crew and crew['base_airport']:
        return {
            "airport": crew['base_airport'],
            "since": "base_assignment",
            "type": "at_base"
        }
    
    return {"airport": "unknown", "type": "unknown"}

async def is_crew_available_at_airport(crew_id: int, airport_code: str, date: str):
    """Check if crew is available at a specific airport"""
    # Check if crew is at this airport and available
    current_location = await get_crew_current_location(crew_id, date)
    
    if current_location['airport'] != airport_code:
        return False
    
    # Check if crew has any assignments that would make them unavailable
    has_assignments = await fetch_one("""
        SELECT 1 FROM rosters r 
        JOIN flights f ON r.flight_id = f.id 
        WHERE r.crew_id = %s 
        AND DATE(f.dep_time) = %s 
        AND r.status = 'assigned'
        LIMIT 1
    """, (crew_id, date))
    
    return not has_assignments

async def get_crew_availability_details(crew_id: int, date: str):
    """Get detailed availability information for crew"""
    details = {
        "assignments": await fetch_all("""
            SELECT f.*, r.role_on_flight 
            FROM rosters r 
            JOIN flights f ON r.flight_id = f.id 
            WHERE r.crew_id = %s 
            AND DATE(f.dep_time) = %s
            ORDER BY f.dep_time
        """, (crew_id, date)),
        "duty_blocks": await fetch_all("""
            SELECT * FROM duty_blocks 
            WHERE crew_id = %s 
            AND DATE(start_time) = %s
            ORDER BY start_time
        """, (crew_id, date)),
        "on_leave": await fetch_one("""
            SELECT * FROM crew_leaves 
            WHERE crew_id = %s 
            AND %s BETWEEN start_date AND end_date
            AND status = 'approved'
        """, (crew_id, date)),
        "standby": await fetch_one("""
            SELECT * FROM standby_assignments 
            WHERE crew_id = %s 
            AND standby_date = %s
        """, (crew_id, date))
    }
    
    return details

async def is_crew_available_at_airport(crew_id: int, airport_code: str, date: str):
    """Check if crew is available at a specific airport"""
    try:
        # Check if crew is at this airport and available
        current_location = await get_crew_current_location(crew_id, date)
        
        if current_location.get('airport') != airport_code:
            return False
        
        # Check if crew has any assignments that would make them unavailable
        has_assignments = await fetch_one("""
            SELECT 1 FROM rosters r 
            JOIN flights f ON r.flight_id = f.id 
            WHERE r.crew_id = %s 
            AND DATE(f.dep_time) = %s 
            AND r.status = 'assigned'
            LIMIT 1
        """, (crew_id, date))
        
        return not has_assignments
        
    except Exception as e:
        print(f"Error checking airport availability: {str(e)}")
        return False

async def get_crew_current_location(crew_id: int, date: str):
    """Determine crew's current location based on assignments"""
    try:
        # Get most recent flight assignment that ended
        current_assignment = await fetch_one("""
            SELECT f.arr_airport, f.arr_time 
            FROM rosters r 
            JOIN flights f ON r.flight_id = f.id 
            WHERE r.crew_id = %s 
            AND DATE(f.arr_time) = %s 
            ORDER BY f.arr_time DESC 
            LIMIT 1
        """, (crew_id, date))
        
        if current_assignment:
            return {
                "airport": current_assignment['arr_airport'],
                "since": current_assignment['arr_time'],
                "status": "completed",
                "type": "post-flight"
            }
        
        # If no recent flight, check if at base
        crew = await get_crew_by_id(crew_id)
        if crew and crew.get('base_airport'):
            return {
                "airport": crew['base_airport'],
                "since": "base_assignment",
                "type": "at_base"
            }
        
        return {"airport": "unknown", "type": "unknown"}
        
    except Exception as e:
        print(f"Error getting crew location: {str(e)}")
        return {"airport": "error", "type": "error"}

async def get_crew_availability_details(crew_id: int, date: str):
    """Get detailed availability information for crew"""
    try:
        # Ensure we return lists, not tuples
        assignments = await fetch_all("""
            SELECT f.*, r.role_on_flight 
            FROM rosters r 
            JOIN flights f ON r.flight_id = f.id 
            WHERE r.crew_id = %s 
            AND DATE(f.dep_time) = %s
            ORDER BY f.dep_time
        """, (crew_id, date))
        
        duty_blocks = await fetch_all("""
            SELECT * FROM duty_blocks 
            WHERE crew_id = %s 
            AND DATE(start_time) = %s
            ORDER BY start_time
        """, (crew_id, date))
        
        on_leave = await fetch_one("""
            SELECT * FROM crew_leaves 
            WHERE crew_id = %s 
            AND %s BETWEEN start_date AND end_date
            AND status = 'approved'
        """, (crew_id, date))
        
        standby = await fetch_one("""
            SELECT * FROM standby_assignments 
            WHERE crew_id = %s 
            AND standby_date = %s
        """, (crew_id, date))
        
        # Convert tuples to lists if necessary
        assignments_list = list(assignments) if isinstance(assignments, tuple) else assignments
        duty_blocks_list = list(duty_blocks) if isinstance(duty_blocks, tuple) else duty_blocks
        
        return {
            "assignments": assignments_list,
            "duty_blocks": duty_blocks_list,
            "on_leave": on_leave,
            "standby": standby
        }
        
    except Exception as e:
        print(f"Error getting availability details: {str(e)}")
        return {
            "assignments": [],
            "duty_blocks": [],
            "on_leave": None,
            "standby": None,
            "error": str(e)
        }
# ---------- Utility exposed for main.py convenience ----------
# Re-export functions for main.py to call:
# get_crew_list, get_crew_by_id, create_crew, update_crew, toggle_crew_status
# get_flights, get_flight_by_id, create_flight
# get_roster_for_flight, get_rosters, assign_crew_to_flight, unassign_crew_from_flight, release_rosters_for_flight
# get_approvals, set_approval_status, create_disruption, create_notification, list_notifications, auto_generate_roster_for_flight
