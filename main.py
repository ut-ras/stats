#!/usr/bin/env python3
"""
Main script for attendance analysis and member filtering.
"""

from datetime import date, datetime
from typing import Set, Optional, Dict, Tuple
from sheets_client import GoogleSheetsClient
from data_models import MembershipRecord, AttendanceRecord
from new_format import NewFormatParser
from old_format import OldFormatParser


def find_members_for_activity(
    system: NewFormatParser,
    activity: Optional[str] = None,
    subactivity: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> Set[str]:
    """
    Find members (EIDs) who attended based on activity criteria and date filters.
    
    Args:
        system: Initialized NewFormatParser with loaded data
        activity: Filter by activity name (e.g., "VexU", "RoboMaster"). None = all activities
        subactivity: Filter by subactivity name. None = all subactivities
        start_date: Only include attendance on or after this date. None = no start limit
        end_date: Only include attendance on or before this date. None = no end limit
        
    Returns:
        Set of EIDs that match the criteria
    """
    matching_eids: Set[str] = set()
    
    # Iterate through unique attendance tuples
    for attendance_date, eid, att_activity, att_subactivity in system.unique_attendance:
        # Apply activity filter
        if activity is not None and att_activity.lower() != activity.lower():
            continue
            
        # Apply subactivity filter
        if subactivity is not None and att_subactivity.lower() != subactivity.lower():
            continue
            
        # Apply date filters
        if start_date is not None and attendance_date < start_date:
            continue
            
        if end_date is not None and attendance_date > end_date:
            continue
            
        # All filters passed, add this EID
        matching_eids.add(eid)
    
    # Log the count
    print(f"Found {len(matching_eids)} members matching criteria:")
    if activity:
        print(f"  Activity: {activity}")
    if subactivity:
        print(f"  Subactivity: {subactivity}")
    if start_date:
        print(f"  Start date: {start_date}")
    if end_date:
        print(f"  End date: {end_date}")
    
    return matching_eids


def main() -> None:
    """Main function."""
    # Initialize shared client
    client = GoogleSheetsClient()
    
    print("Authenticating with Google Sheets...")
    client.authenticate()
    print("✓ Authentication successful\n")
    
    # Initialize system with shared client
    system = NewFormatParser(client)
    
    # Also load old format data
    old_parser = OldFormatParser(client)
    
    # Load all data using the new format
    print("=" * 60)
    print("Loading NEW FORMAT data")
    print("=" * 60)
    print("Loading membership data...")
    membership_records = system.get_membership_records()
    print(f"✓ Loaded {len(membership_records)} membership records")
    print(f"✓ Stored {len(system.members_by_eid)} members in dictionary\n")
    
    print("Loading attendance data...")
    attendance_records = system.get_attendance_records()
    print(f"✓ Loaded {len(attendance_records)} attendance records")
    print(f"✓ Stored {len(system.unique_attendance)} unique attendance entries\n")
    
    # Load old format data
    print("=" * 60)
    print("Loading OLD FORMAT data")
    print("=" * 60)
    old_memberships, old_attendances = old_parser.load_data()
    
    # Merge old format into system's data structures
    print("\nMerging old format data into system...")
    for eid, member in old_parser.members_by_eid.items():
        if eid not in system.members_by_eid:
            system.members_by_eid[eid] = member
    
    for attendance_tuple in old_parser.unique_attendance:
        system.unique_attendance.add(attendance_tuple)
    
    print(f"✓ Combined members: {len(system.members_by_eid)}")
    print(f"✓ Combined unique attendance: {len(system.unique_attendance)}\n")
    
    # Example usage: Find members for VexU
    print("=" * 60)
    print("Example 1: Find all VexU members")
    print("=" * 60)
    vexu_members = find_members_for_activity(system, activity="VexU")
    print(f"EIDs: {sorted(vexu_members)}\n")
    
    # Example 2: Find members for specific date range
    print("=" * 60)
    print("Example 2: Find members active in October 2025")
    print("=" * 60)
    october_members = find_members_for_activity(
        system,
        start_date=date(2025, 10, 1),
        end_date=date(2025, 10, 31)
    )
    print(f"EIDs: {sorted(october_members)}\n")
    
    # Example 3: Specific activity and subactivity
    print("=" * 60)
    print("Example 3: Find Robotathon WorkshopOrGM attendees")
    print("=" * 60)
    workshop_members = find_members_for_activity(
        system,
        activity="Robotathon",
        subactivity="WorkshopOrGM"
    )
    print(f"EIDs: {sorted(workshop_members)}\n")
    
    # Show member details for a sample
    if vexu_members:
        sample_eid = list(vexu_members)[0]
        member = system.get_member_by_eid(sample_eid)
        if member:
            print("=" * 60)
            print(f"Sample member details for {sample_eid}:")
            print("=" * 60)
            print(f"Name: {member.firstname} {member.lastname}")
            print(f"Email: {member.email}")
            print(f"Committees: {member.committees}")
            print(f"Major: {member.major}")
    
    # DEBUG: Check what activities exist
    print("\n" + "=" * 60)
    print("DEBUG: All unique activities in attendance data")
    print("=" * 60)
    all_activities = set()
    for _, _, activity, _ in system.unique_attendance:
        all_activities.add(activity)
    print(f"Activities: {sorted(all_activities)}\n")
    
    # DEBUG: Check for the expected EIDs
    expected_eids = {
        'ssn854', 'hl33656', 'js227954', 'jav5356', 'hc32869', 'bjl2939',
        'ed26497', 'bcz235', 'rba665', 'hy7928', 'km54774', 'jlw7237',
        'jr78342', 'mhz255', 'hs29499', 'nak2454'
    }
    
    print("=" * 60)
    print("DEBUG: Checking expected EIDs in data")
    print("=" * 60)
    
    # Check attendance data
    eids_in_attendance = set()
    for _, eid, _, _ in system.unique_attendance:
        eids_in_attendance.add(eid)
    
    print(f"\nExpected EIDs found in attendance: {len(expected_eids & eids_in_attendance)}/{len(expected_eids)}")
    missing_from_attendance = expected_eids - eids_in_attendance
    if missing_from_attendance:
        print(f"Missing from attendance: {sorted(missing_from_attendance)}")
    
    # Check membership data
    eids_in_membership = set(system.members_by_eid.keys())
    print(f"\nExpected EIDs found in membership: {len(expected_eids & eids_in_membership)}/{len(expected_eids)}")
    missing_from_membership = expected_eids - eids_in_membership
    if missing_from_membership:
        print(f"Missing from membership: {sorted(missing_from_membership)}")
    
    # Check what activities each expected EID attended
    print("\n" + "=" * 60)
    print("DEBUG: Activities attended by expected EIDs")
    print("=" * 60)
    for eid in sorted(expected_eids):
        activities = set()
        for att_date, att_eid, activity, subactivity in system.unique_attendance:
            if att_eid == eid:
                activities.add(activity)
        if activities:
            print(f"{eid}: {sorted(activities)}")
        else:
            print(f"{eid}: NO ATTENDANCE RECORDS")
    
    # Find VexU members active in a specific date range with full info
    print("\n" + "=" * 60)
    print("VexU Members Active Between Jan 18 - Nov 30, 2026")
    print("=" * 60)
    vexu_active_eids = find_members_for_activity(
        system,
        activity="VexU",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 11, 30)
    )
    
    # Create map of EID -> MembershipRecord with all their info
    vexu_active_members_map = {}
    for eid in vexu_active_eids:
        member = system.get_member_by_eid(eid)
        if member:
            vexu_active_members_map[eid] = member
    
    print(f"\nRetrieved full info for {len(vexu_active_members_map)} members\n")
    
    # Display the map
    for eid, member in sorted(vexu_active_members_map.items()):
        # print(f"\n{eid}:")
        print(f"  Name: {member.firstname} {member.lastname}")
        # print(f"  Email: {member.email}")
        # print(f"  Committees: {member.committees}")
        # print(f"  Major: {member.major}")
        # print(f"  Grad Semester: {member.grad_semester}")
        # print(f"  Discord: {member.joined_discord}")
        # print(f"  Gender: {member.gender}")



if __name__ == "__main__":
    main()
