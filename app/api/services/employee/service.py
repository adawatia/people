from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from repositories.employee_repo import EmployeeRepository
from services.employee.enrichment import EmployeeEnrichmentMixin
from services.employee.lifecycle import EmployeeLifecycleMixin
from services.employee.queries import EmployeeQueriesMixin


class EmployeeService(EmployeeEnrichmentMixin, EmployeeLifecycleMixin, EmployeeQueriesMixin):
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = EmployeeRepository(session)
