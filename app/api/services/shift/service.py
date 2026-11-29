from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from repositories.employee_repo import EmployeeRepository
from repositories.shift_repo import ShiftRepository
from services.shift.assignments import ShiftAssignmentsMixin
from services.shift.definitions import ShiftDefinitionsMixin
from services.shift.windows import ShiftWindowsMixin


class ShiftService(ShiftDefinitionsMixin, ShiftAssignmentsMixin, ShiftWindowsMixin):
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = ShiftRepository(session)
        self.employee_repo = EmployeeRepository(session)
