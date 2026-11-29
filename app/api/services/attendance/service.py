from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from repositories.attendance_punch_repo import AttendancePunchRepository
from repositories.attendance_record_repo import AttendanceRecordRepository
from repositories.employee_repo import EmployeeRepository
from services.attendance.corrections import AttendanceCorrectionsMixin
from services.attendance.processor import AttendanceProcessorMixin
from services.attendance.punches import AttendancePunchesMixin
from services.attendance.queries import AttendanceQueriesMixin
from services.holiday_service import HolidayService
from services.shift_service import ShiftService


class AttendanceService(
    AttendancePunchesMixin,
    AttendanceProcessorMixin,
    AttendanceCorrectionsMixin,
    AttendanceQueriesMixin,
):
    def __init__(self, session: AsyncSession):
        self.session = session
        self.punch_repo = AttendancePunchRepository(session)
        self.record_repo = AttendanceRecordRepository(session)
        self.employee_repo = EmployeeRepository(session)
        self.shift_service = ShiftService(session)
        self.holiday_service = HolidayService(session)
