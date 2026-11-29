from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from repositories.attendance_record_repo import AttendanceRecordRepository
from repositories.employee_repo import EmployeeRepository
from repositories.leave_repo import LeaveRepository
from services.approval_flow_service import ApprovalFlowService
from services.holiday_service import HolidayService
from services.leave.master import LeaveMasterMixin
from services.leave.queries import LeaveQueriesMixin
from services.leave.workflow import LeaveWorkflowMixin


class LeaveService(LeaveMasterMixin, LeaveWorkflowMixin, LeaveQueriesMixin):
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = LeaveRepository(session)
        self.employee_repo = EmployeeRepository(session)
        self.holiday_service = HolidayService(session)
        self.attendance_record_repo = AttendanceRecordRepository(session)
        self.flow_service = ApprovalFlowService(session)
