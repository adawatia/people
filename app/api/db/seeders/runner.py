"""Streamlined, minimal role-based seed data for People HRMS.

This script populates ONLY essential test personas and actionable flow data:
- Super Admin account (dev credentials)
- 1 Organization (Bharat Dynamics & Tech Solutions Ltd.)
- 2 Units (Hyderabad & Bengaluru)
- 4 Departments (Engineering & HR in Hyderabad and Bengaluru)
- 4 Key Designations (CEO, DIR-HR, ENG-MGR, SR-SE, SE, HRBP, HR-EXEC)
- 2 Shifts (General 09:30-18:30, Morning 06:30-15:30)
- 4 Gazetted Holidays (Republic Day, Independence Day, Gandhi Jayanti, Diwali)
- Leave Period (2026) and 5 Leave Types (CL, EL, SL, COMP, LOP)
- 14 Role Personas (CEO, HR Director, 2 Unit HRBPs, 2 Dept Managers, 8 Employees - 2 per department)
- Pre-wired testing states:
    - PENDING Leave Application (Rahul -> Vikram) ready to approve/reject
    - PENDING Attendance Correction (Rahul -> Vikram) ready to approve/reject
    - PENDING Work Arrangement / WFH (Rahul -> Vikram) ready to approve/reject
    - PENDING Overtime Claim (Rahul -> Vikram) ready to approve/reject
    - Cross-department boundary test (Priya -> Rohit) hidden from Vikram
    - In-app Notifications for manager and employee
    - Clean 3-day attendance punches for roster/dashboard verification

Usage:
    uv run python db/seed_indian_data.py --clean
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

# Ensure parent directory (app/api) is in sys.path
_APP_API_DIR = str(Path(__file__).resolve().parent.parent)
if _APP_API_DIR not in sys.path:
    sys.path.insert(0, _APP_API_DIR)


from core.database import async_session_maker, get_engine
from core.settings import get_settings
from db.seeders.activity import seed_activity
from db.seeders.cleanup import clean_application_tables
from db.seeders.master_data import seed_master_data
from db.seeders.workforce import seed_workforce

IST = ZoneInfo("Asia/Kolkata")
DEV_PASSWORD = "HrmsDev@2026!"


async def seed_indian_data(*, clean: bool = False, **_kwargs) -> dict[str, int]:
    settings = get_settings()
    if clean:
        clean_application_tables(get_engine())

    async with async_session_maker() as session:
        master = await seed_master_data(session, settings)
        workforce = await seed_workforce(session, master)
        await seed_activity(session, master, workforce)
        await session.commit()

    return {
        "organizations": 1,
        "units": master["units_count"],
        "departments": master["depts_count"],
        "designations": master["desigs_count"],
        "employees": len(workforce["created_employees"]),
        "leave_types": master["ltypes_count"],
        "users": len(workforce["created_employees"]) + 1,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed streamlined role-based data for People HRMS.")
    parser.add_argument("--clean", action="store_true", help="Truncate application tables before seeding.")
    args = parser.parse_args()

    print("Starting lean role-based seeding...")
    res = asyncio.run(seed_indian_data(clean=args.clean))

    print("\n--- Seeding Completed Successfully! ---")
    for entity, count in res.items():
        print(f"  • {entity.replace('_', ' ').title()}: {count}")
    print(f"\nWorkforce password: {DEV_PASSWORD} (Login at http://localhost:3000/login)")
    print("Super Admin password: from .env (Login at http://localhost:3000/admin/login)")


if __name__ == "__main__":
    main()
