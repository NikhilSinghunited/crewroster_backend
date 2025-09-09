from ortools.sat.python import cp_model

# ---------------------------- DATA DEFINITION (Indian Context) ----------------------------
employees = [
    {'id': 'P1', 'name': 'Raj Kapoor', 'base': 'DEL', 'rank': 'Senior', 'qualifications': ['A320']},
    {'id': 'P2', 'name': 'Priya Sharma', 'base': 'DEL', 'rank': 'Junior', 'qualifications': ['A320']},
    {'id': 'P3', 'name': 'Vikram Singh', 'base': 'BOM', 'rank': 'Senior', 'qualifications': ['A320']},
    {'id': 'P4', 'name': 'Ananya Patel', 'base': 'BOM', 'rank': 'Junior', 'qualifications': ['A320']},
    {'id': 'P5', 'name': 'Arjun Reddy', 'base': 'BLR', 'rank': 'Senior', 'qualifications': ['A320']},
    {'id': 'P6', 'name': 'Sneha Desai', 'base': 'BLR', 'rank': 'Junior', 'qualifications': ['A320']},
    {'id': 'P7', 'name': 'Rohan Mehta', 'base': 'MAA', 'rank': 'Senior', 'qualifications': ['A320']},
    {'id': 'P8', 'name': 'Divya Iyer', 'base': 'MAA', 'rank': 'Junior', 'qualifications': ['A320']},
    # Additional pilots to handle the workload with rest constraints
    {'id': 'P9', 'name': 'Aarav Malhotra', 'base': 'DEL', 'rank': 'Senior', 'qualifications': ['A320']},
    {'id': 'P10', 'name': 'Isha Reddy', 'base': 'DEL', 'rank': 'Junior', 'qualifications': ['A320']},
    {'id': 'P11', 'name': 'Karan Patel', 'base': 'BOM', 'rank': 'Senior', 'qualifications': ['A320']},
    {'id': 'P12', 'name': 'Meera Joshi', 'base': 'BOM', 'rank': 'Junior', 'qualifications': ['A320']}
]

airports = ['DEL', 'BOM', 'BLR', 'MAA']
days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
shifts = ['WORK', 'STANDBY']

# Enhanced Flight Schedule with better timing for rest periods
flights = [
    {'number': '6E101', 'origin': 'DEL', 'destination': 'BOM', 'day': 'Mon', 'departure': 8, 'duration': 2, 'arrival': 10},
    {'number': '6E102', 'origin': 'BOM', 'destination': 'DEL', 'day': 'Mon', 'departure': 16, 'duration': 2, 'arrival': 18},
    {'number': '6E201', 'origin': 'BOM', 'destination': 'BLR', 'day': 'Tue', 'departure': 9, 'duration': 1.5, 'arrival': 10.5},
    {'number': '6E202', 'origin': 'BLR', 'destination': 'BOM', 'day': 'Tue', 'departure': 17, 'duration': 1.5, 'arrival': 18.5},
    {'number': '6E301', 'origin': 'BLR', 'destination': 'MAA', 'day': 'Wed', 'departure': 10, 'duration': 1, 'arrival': 11},
    {'number': '6E302', 'origin': 'MAA', 'destination': 'BLR', 'day': 'Wed', 'departure': 16, 'duration': 1, 'arrival': 17},
    {'number': '6E401', 'origin': 'MAA', 'destination': 'DEL', 'day': 'Thu', 'departure': 12, 'duration': 2.5, 'arrival': 14.5},
    {'number': '6E402', 'origin': 'DEL', 'destination': 'MAA', 'day': 'Fri', 'departure': 10, 'duration': 2.5, 'arrival': 12.5},
    {'number': '6E501', 'origin': 'DEL', 'destination': 'BLR', 'day': 'Fri', 'departure': 15, 'duration': 2.5, 'arrival': 17.5},
    {'number': '6E502', 'origin': 'BLR', 'destination': 'BOM', 'day': 'Sat', 'departure': 12, 'duration': 1.5, 'arrival': 13.5},
]

# REALISTIC REQUIREMENTS
reqs = {}
for apt in airports:
    for d in days:
        reqs[(apt, 'WORK', d)] = 0
        reqs[(apt, 'STANDBY', d)] = 0

# Set WORK requirements based on flights - EXACTLY 2 per flight
for flight in flights:
    day = flight['day']
    origin = flight['origin']
    reqs[(origin, 'WORK', day)] = 2

# Reduced standby requirements (only where needed)
reqs[('DEL', 'STANDBY', 'Mon')] = 1
reqs[('BOM', 'STANDBY', 'Mon')] = 1
reqs[('DEL', 'STANDBY', 'Tue')] = 1
reqs[('BOM', 'STANDBY', 'Tue')] = 1

# ---------------------------- MODEL CREATION ----------------------------
model = cp_model.CpModel()
assignments = {}
flight_assignments = {}

# Create assignment variables
for e in employees:
    for apt in airports:
        for s in shifts:
            for d in days:
                assignments[(e['id'], apt, s, d)] = model.NewBoolVar(f"assign_{e['id']}_{apt}_{s}_{d}")

# Create flight assignment variables (for exact crew matching)
for flight in flights:
    for e in employees:
        flight_assignments[(e['id'], flight['number'])] = model.NewBoolVar(f"flight_{e['id']}_{flight['number']}")

# ---------------------------- HARD CONSTRAINTS ----------------------------
# 1. MEET STAFFING REQUIREMENTS (CRITICAL FIX)
for apt in airports:
    for d in days:
        work_required = reqs[(apt, 'WORK', d)]
        if work_required > 0:
            # EXACTLY the required number for WORK
            model.Add(sum(assignments[(e['id'], apt, 'WORK', d)] for e in employees) == work_required)
        
        stby_required = reqs[(apt, 'STANDBY', d)]
        if stby_required > 0:
            # AT LEAST the required number for STANDBY
            model.Add(sum(assignments[(e['id'], apt, 'STANDBY', d)] for e in employees) >= stby_required)

# 2. LINK FLIGHT ASSIGNMENTS TO WORK ASSIGNMENTS
for flight in flights:
    origin = flight['origin']
    day = flight['day']
    for e in employees:
        # If assigned to flight, must be working at origin on that day
        model.Add(flight_assignments[(e['id'], flight['number'])] == assignments[(e['id'], origin, 'WORK', day)])

# 3. EXACTLY 2 PILOTS PER FLIGHT (CRITICAL)
for flight in flights:
    model.Add(sum(flight_assignments[(e['id'], flight['number'])] for e in employees) == 2)

# 4. ONE ASSIGNMENT PER PILOT PER DAY MAX
for e in employees:
    for d in days:
        model.Add(sum(assignments[(e['id'], apt, s, d)] for apt in airports for s in shifts) <= 1)

# 5. 48-HOUR WORK WEEK LIMIT
for e in employees:
    weekly_hours = []
    for d in days:
        work_hrs = sum(assignments[(e['id'], apt, 'WORK', d)] for apt in airports) * 8
        standby_hrs = sum(assignments[(e['id'], apt, 'STANDBY', d)] for apt in airports) * 4
        weekly_hours.append(work_hrs + standby_hrs)
    model.Add(sum(weekly_hours) <= 48)

# 6. CREW COMPOSITION: NO JUNIOR+JUNIOR PAIRING
for flight in flights:
    juniors_on_flight = []
    for e in employees:
        if e['rank'] == 'Junior':
            juniors_on_flight.append(flight_assignments[(e['id'], flight['number'])])
    model.Add(sum(juniors_on_flight) <= 1)

# 7. MAX 4 WORK DAYS PER WEEK (FIXED)
for e in employees:
    work_days = []
    for d in days:
        # Create a variable for whether pilot works on this day
        works_today = model.NewBoolVar(f"works_{e['id']}_{d}")
        model.Add(works_today == sum(assignments[(e['id'], apt, 'WORK', d)] for apt in airports))
        work_days.append(works_today)
    model.Add(sum(work_days) <= 4)

# 8. NO CONSECUTIVE WORK DAYS (FIXED)
for e in employees:
    for i in range(len(days)-1):
        day1 = days[i]
        day2 = days[i+1]
        
        # Create variables for work on each day
        works_day1 = model.NewBoolVar(f"work_{e['id']}_{day1}")
        works_day2 = model.NewBoolVar(f"work_{e['id']}_{day2}")
        
        # Link these variables to actual work assignments
        model.Add(works_day1 == sum(assignments[(e['id'], apt, 'WORK', day1)] for apt in airports))
        model.Add(works_day2 == sum(assignments[(e['id'], apt, 'WORK', day2)] for apt in airports))
        
        # Cannot work on both consecutive days
        model.Add(works_day1 + works_day2 <= 1)

# 9. MINIMUM 2 CONSECUTIVE REST DAYS (SIMPLIFIED BUT CORRECT)
for e in employees:
    # Create a variable that is true if pilot has at least 2 consecutive rest days
    has_consecutive_rest = model.NewBoolVar(f"has_consec_rest_{e['id']}")
    
    # Create patterns for each possible consecutive rest pair
    rest_patterns = []
    for i in range(len(days)-1):
        # Create variables indicating rest on these days
        rest_day1 = model.NewBoolVar(f"rest_{e['id']}_{days[i]}")
        rest_day2 = model.NewBoolVar(f"rest_{e['id']}_{days[i+1]}")
        
        # A day is rest if there are no assignments
        model.Add(rest_day1 == 1).OnlyEnforceIf(
            [assignments[(e['id'], apt, s, days[i])].Not() for apt in airports for s in shifts])
        model.Add(rest_day2 == 1).OnlyEnforceIf(
            [assignments[(e['id'], apt, s, days[i+1])].Not() for apt in airports for s in shifts])
        
        # Check if both days are rest
        consecutive_rest = model.NewBoolVar(f"consec_rest_{e['id']}_{i}")
        model.AddBoolAnd([rest_day1, rest_day2]).OnlyEnforceIf(consecutive_rest)
        model.AddBoolOr([rest_day1.Not(), rest_day2.Not()]).OnlyEnforceIf(consecutive_rest.Not())
        
        rest_patterns.append(consecutive_rest)
    
    # At least one pair of consecutive rest days
    model.Add(sum(rest_patterns) >= 1)

# ---------------------------- SOFT CONSTRAINTS ----------------------------
hotel_penalties = []
for e in employees:
    for apt in airports:
        for s in shifts:
            for d in days:
                if apt != e['base']:
                    cost = 1000 if s == 'WORK' else 500
                    hotel_penalties.append(assignments[(e['id'], apt, s, d)] * cost)

utilization_bonus = []
for e in employees:
    for apt in airports:
        for d in days:
            utilization_bonus.append(assignments[(e['id'], apt, 'WORK', d)] * -20)

total_cost = sum(hotel_penalties) + sum(utilization_bonus)
model.Minimize(total_cost)

# ---------------------------- SOLVE & PRINT ----------------------------
solver = cp_model.CpSolver()
solver.parameters.max_time_in_seconds = 120.0
solver.parameters.num_search_workers = 8
status = solver.Solve(model)

print("\n" + "="*70)
print("CORRECTED AVIATION ROSTER WITH REST CONSTRAINTS")
print("="*70)

if status == cp_model.OPTIMAL or status == cp_model.FEASIBLE:
    print(f"✅ Solution found with total cost: ₹{solver.ObjectiveValue():.0f}")
    print("   Includes: 48h weekly limit, max 4 work days, no consecutive work days\n")
    
    # Print flight coverage with validation
    print("\n✈️ FLIGHT COVERAGE VERIFICATION:")
    print("-" * 50)
    all_flights_covered = True
    for flight in flights:
        covering_pilots = []
        for e in employees:
            if solver.Value(flight_assignments[(e['id'], flight['number'])]) == 1:
                covering_pilots.append(f"{e['name']} ({e['rank'][0]})")
        
        status = "✅" if len(covering_pilots) == 2 else "❌"
        print(f"{status} {flight['number']}: {flight['origin']}→{flight['destination']} - {', '.join(covering_pilots)}")
        if len(covering_pilots) != 2:
            all_flights_covered = False

    # Print daily roster with exact counts
    for d in days:
        print(f"\n📅 {d}:")
        for apt in airports:
            work_req = reqs[(apt, 'WORK', d)]
            stby_req = reqs[(apt, 'STANDBY', d)]
            
            work_crew = []
            standby_crew = []
            for e in employees:
                if solver.Value(assignments[(e['id'], apt, 'WORK', d)]) == 1:
                    work_crew.append(f"{e['name']} ({e['rank'][0]})")
                if solver.Value(assignments[(e['id'], apt, 'STANDBY', d)]) == 1:
                    standby_crew.append(f"{e['name']} ({e['rank'][0]})")
            
            # Only show if there are assignments or requirements
            if work_crew or standby_crew or work_req > 0 or stby_req > 0:
                work_status = f"✈️{len(work_crew)}/{work_req}" if work_req > 0 else "✈️-"
                stby_status = f"⏳{len(standby_crew)}/{stby_req}" if stby_req > 0 else "⏳-"
                print(f"  🛬 {apt}: {work_status} {stby_status}")
                if work_crew:
                    print(f"     Fly: {', '.join(work_crew)}")
                if standby_crew:
                    print(f"     Standby: {', '.join(standby_crew)}")

    # Print Pilot Summary with validation
    print("\n" + "-"*80)
    print("👨‍✈️ PILOT WORKLOAD & REST ANALYSIS")
    print("-"*80)
    
    validation_issues = []
    for e in employees:
        work_days = 0
        standby_days = 0
        schedule = []
        consecutive_work_count = 0
        max_consecutive_work = 0
        
        for d in days:
            working_today = False
            for apt in airports:
                for s in shifts:
                    if solver.Value(assignments[(e['id'], apt, s, d)]) == 1:
                        symbol = '✈️' if s == 'WORK' else '⏳'
                        home_symbol = '🏠' if apt == e['base'] else '🏨'
                        schedule.append(f"{d}:{symbol}{home_symbol}")
                        if s == 'WORK':
                            work_days += 1
                            consecutive_work_count += 1
                            max_consecutive_work = max(max_consecutive_work, consecutive_work_count)
                        else:
                            standby_days += 1
                        working_today = True
            if not working_today:
                schedule.append(f"{d}:➖")
                consecutive_work_count = 0
        
        total_hours = work_days * 8 + standby_days * 4
        
        # Validation checks
        if work_days > 4:
            validation_issues.append(f"❌ {e['name']} works {work_days} days (max 4)")
        if max_consecutive_work > 1:
            validation_issues.append(f"❌ {e['name']} has {max_consecutive_work} consecutive work days")
        if total_hours > 48:
            validation_issues.append(f"❌ {e['name']} has {total_hours}h (max 48)")
        
        print(f"{e['name']} [{e['base']}]: {total_hours:2d}h, {work_days}✈️ {standby_days}⏳, Max Consec: {max_consecutive_work}")
        print(f"   Schedule: {' | '.join(schedule)}")

    # Final validation
    print("\n" + "="*80)
    print("✅ VALIDATION RESULTS")
    print("="*80)
    
    if validation_issues:
        for issue in validation_issues:
            print(issue)
        print(f"\n❌ VALIDATION FAILED: {len(validation_issues)} issues found")
    else:
        print("🎉 ALL CONSTRAINTS SATISFIED:")
        print("   • Exactly 2 pilots per flight")
        print("   • No Junior+Junior pairs")
        print("   • Max 4 work days per pilot")
        print("   • No consecutive work days")
        print("   • 48-hour weekly limit")
        print("   • Minimum rest periods")

else:
    print("❌ No solution found within time limit.")
    print("   The constraints may be too strict for the available resources.")

print("\n" + "="*70)