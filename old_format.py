#!/usr/bin/env python3
"""
Old Format Parser - Reads the old spreadsheet format and converts to new format.
"""

from datetime import datetime, date
from typing import Optional, List, Dict, Set, Tuple
from sheets_client import GoogleSheetsClient
from data_models import AttendanceRecord, MembershipRecord


# Old format spreadsheet ID
OLD_SPREADSHEET_ID = "1v96ZcdqsoDt3PHxwbSESGz9hcXn30nmuy2LNpLgCd0o"
OLD_SHEET_NAME = "RawFormData"


class OldFormatParser:
    """Parses the old format spreadsheet and converts to new format records."""
    
    def __init__(self, client: GoogleSheetsClient):
        """
        Initialize the old format parser.
        
        Args:
            client: Authenticated GoogleSheetsClient instance
        """
        self.client = client
        self.members_by_eid: Dict[str, MembershipRecord] = {}
        self.unique_attendance: Set[Tuple[date, str, str, str]] = set()
    
    def _parse_timestamp(self, timestamp_str: str) -> datetime:
        """Parse timestamp from old format (YYYY-MM-DD HH:MM:SS)."""
        try:
            return datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            # Try ISO format as fallback
            return datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
    
    def _is_membership_row(self, form_type: str) -> bool:
        """Check if the row is a membership record based on Column 2."""
        form_type_lower = form_type.lower()
        return (
            "first time" in form_type_lower or
            "join ras" in form_type_lower or
            "update my info" in form_type_lower or
            "update info" in form_type_lower
        )
    
    def _is_attendance_row(self, form_type: str) -> bool:
        """Check if the row is an attendance record based on Column 2."""
        form_type_lower = form_type.lower()
        return (
            "attendance" in form_type_lower or
            "logging" in form_type_lower
        )
    
    def _parse_activity_and_subactivity(self, activity_str: str) -> Tuple[str, str]:
        """
        Parse activity string which may contain subactivity after ' - '.
        
        Args:
            activity_str: String like "VexU" or "Demobots - GM"
            
        Returns:
            Tuple of (activity, subactivity)
        """
        if " - " in activity_str:
            parts = activity_str.split(" - ", 1)
            return parts[0].strip(), parts[1].strip()
        return activity_str.strip(), ""
    
    def _normalize_activity(self, activity: str) -> str:
        """Normalize activity names to match new format."""
        activity = activity.strip()
        # Map old activity names to new format
        activity_map = {
            "VEXU": "VexU",
            "vexu": "VexU",
            "Vexu": "VexU",
            "Demobots": "Demobots",
            "demobots": "Demobots",
            "RoboMaster": "RoboMaster",
            "robomaster": "RoboMaster",
            "Robomaster": "RoboMaster",
            "Robotathon": "Robotathon",
            "robotathon": "Robotathon",
        }
        return activity_map.get(activity, activity)
    
    def _row_to_membership(self, row: List[str]) -> Optional[MembershipRecord]:
        """
        Convert an old format row to a MembershipRecord.
        
        Old format columns:
        0: Timestamp
        1: EID
        2: Column 2 (form type)
        3: First Name
        4: Last Name
        5: Email
        6: Paid dues?
        7: Discord?
        8: Waiver?
        9: Committees
        10: Major
        11: Minor
        12: Year
        13: Grad Semester
        14: Gender
        15: Hispanic?
        16: Race
        17: Column 17 (extra)
        18: Date of attendance
        19: Referral (Where did you find out about RAS?)
        """
        try:
            # Pad row with empty strings
            padded = row + [''] * (20 - len(row))
            
            timestamp = self._parse_timestamp(padded[0])
            
            # Convert old format discord/waiver to Yes/No
            discord = "Yes" if padded[7].lower() in ["yes", "true", "1"] else "No"
            waiver = "Yes" if padded[8].lower() in ["yes", "true", "1"] else "No"
            
            return MembershipRecord(
                timestamp=timestamp,
                eid=padded[1].strip(),
                type="MEMBERSHIP",
                firstname=padded[3].strip(),
                lastname=padded[4].strip(),
                email=padded[5].strip(),
                committees=padded[9].strip(),
                referral=padded[19].strip() if len(padded) > 19 else "",
                major=padded[10].strip(),
                joined_discord=discord,
                agree_to_waiver=waiver,
                grad_semester=padded[13].strip(),
                gender=padded[14].strip(),
                hispanic=padded[15].strip(),
                race=padded[16].strip(),
                minor=padded[11].strip()
            )
        except Exception as e:
            print(f"Warning: Failed to parse membership row: {e}")
            return None
    
    def _row_to_attendance(self, row: List[str]) -> Optional[AttendanceRecord]:
        """
        Convert an old format row to an AttendanceRecord.
        
        For attendance rows, the activity can be in:
        - Column 17: For "Attendance Only" rows (e.g., "GM", "VexU")
        - Column 14: For some older attendance rows
        - Column 9: For even older format (committees column)
        """
        try:
            # Pad row with empty strings
            padded = row + [''] * (20 - len(row))
            
            timestamp = self._parse_timestamp(padded[0])
            
            # Try to get date from "Date of attendance" column (18), else use timestamp
            attendance_date = timestamp
            if padded[18].strip():
                try:
                    attendance_date = datetime.strptime(padded[18].strip(), "%Y-%m-%d")
                except ValueError:
                    pass
            
            # Activity can be in different columns depending on form version
            activity_str = ""
            gender_values = ["male", "female", "other", "prefer not to say", "non-binary"]
            
            # Check column 17 first (used in "Attendance Only" rows)
            if padded[17].strip() and padded[17].strip().lower() not in gender_values:
                activity_str = padded[17].strip()
            # Check column 14 (used in some attendance rows)
            elif padded[14].strip() and padded[14].strip().lower() not in gender_values:
                activity_str = padded[14].strip()
            # Then check column 9 (committees)
            elif padded[9].strip():
                activity_str = padded[9].strip()
            
            if not activity_str:
                return None
            
            activity, subactivity = self._parse_activity_and_subactivity(activity_str)
            activity = self._normalize_activity(activity)
            
            return AttendanceRecord(
                timestamp=attendance_date,
                eid=padded[1].strip(),
                type="ATTENDANCE",
                activity=activity,
                subactivity=subactivity
            )
        except Exception as e:
            print(f"Warning: Failed to parse attendance row: {e}")
            return None
    
    def load_data(self) -> Tuple[List[MembershipRecord], List[AttendanceRecord]]:
        """
        Load and parse all data from the old format spreadsheet.
        
        Returns:
            Tuple of (membership_records, attendance_records)
        """
        print("Fetching old format data...")
        all_rows = self.client.get_worksheet_data(OLD_SPREADSHEET_ID, OLD_SHEET_NAME)
        
        membership_records: List[MembershipRecord] = []
        attendance_records: List[AttendanceRecord] = []
        
        # Skip header row
        for row in all_rows[1:]:
            if not row[0]:  # Skip empty rows
                continue
            
            form_type = row[2] if len(row) > 2 else ""
            
            if self._is_membership_row(form_type):
                record = self._row_to_membership(row)
                if record:
                    membership_records.append(record)
                    self.members_by_eid[record.eid] = record
                    
            elif self._is_attendance_row(form_type):
                record = self._row_to_attendance(row)
                if record:
                    attendance_records.append(record)
                    # Add to unique attendance
                    attendance_tuple = (
                        record.timestamp.date(),
                        record.eid,
                        record.activity,
                        record.subactivity
                    )
                    self.unique_attendance.add(attendance_tuple)
            else:
                # Try to determine by content
                if row[3].strip() and row[4].strip():  # Has first/last name
                    record = self._row_to_membership(row)
                    if record:
                        membership_records.append(record)
                        self.members_by_eid[record.eid] = record
        
        print(f"✓ Loaded {len(membership_records)} membership records from old format")
        print(f"✓ Loaded {len(attendance_records)} attendance records from old format")
        
        return membership_records, attendance_records


def main() -> None:
    """Test the old format parser."""
    client = GoogleSheetsClient()
    
    print("Authenticating with Google Sheets...")
    client.authenticate()
    print("✓ Authentication successful\n")
    
    parser = OldFormatParser(client)
    memberships, attendances = parser.load_data()
    
    print(f"\n✓ Unique members: {len(parser.members_by_eid)}")
    print(f"✓ Unique attendance entries: {len(parser.unique_attendance)}")
    
    # Show sample data
    print("\n" + "=" * 60)
    print("Sample Membership Records (first 5)")
    print("=" * 60)
    for record in memberships[:5]:
        print(f"  {record.eid}: {record.firstname} {record.lastname} - {record.committees}")
    
    print("\n" + "=" * 60)
    print("Sample Attendance Records (first 5)")
    print("=" * 60)
    for record in attendances[:5]:
        print(f"  {record.eid}: {record.activity} ({record.subactivity}) - {record.timestamp.date()}")


if __name__ == "__main__":
    main()
