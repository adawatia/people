from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException, status

from db.models import (
    LeaveApplication,
    LeaveType,
)
from schemas.leaves import (
    LeaveApplicationCreate,
    LeaveApplicationRead,
)


class LeaveWorkflowMixin:
    async def calculate_leave_days(
        self,
        employee_id: int,
        leave_type: LeaveType,
        from_date: date,
        to_date: date,
        half_day: bool = False,
    ) -> float:
        if half_day:
            return 0.5

        if leave_type.include_holidays:
            return float((to_date - from_date).days + 1)

        # Exclude holidays and weekly offs
        holidays_set = await self.holiday_service.get_holidays_in_range(
            employee_id=employee_id,
            from_date=from_date,
            to_date=to_date,
            skip_weekly_offs=False,
        )

        effective_days = 0
        curr = from_date
        while curr <= to_date:
            if curr not in holidays_set:
                effective_days += 1
            curr += timedelta(days=1)

        return float(effective_days)

    async def apply_leave(self, data: LeaveApplicationCreate) -> LeaveApplicationRead:
        if data.to_date < data.from_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="to_date must be greater than or equal to from_date",
            )

        emp = await self.employee_repo.get_by_id(data.employee_id)
        if not emp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

        leave_type = await self.get_type(data.leave_type_id)
        if not leave_type.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Leave type is inactive")

        # Overlap check
        overlap = await self.repo.find_overlapping_application(
            employee_id=data.employee_id,
            from_date=data.from_date,
            to_date=data.to_date,
        )
        if overlap:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Employee already has a pending or approved leave overlapping with these dates",
            )

        period = await self.repo.get_active_period_for_date(data.from_date)
        period_id = period.id if period else None

        days_count = await self.calculate_leave_days(
            employee_id=data.employee_id,
            leave_type=leave_type,
            from_date=data.from_date,
            to_date=data.to_date,
            half_day=data.half_day,
        )
        if days_count <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected date range falls entirely on non-working holidays/weekly offs",
            )

        if leave_type.max_consecutive_days and days_count > leave_type.max_consecutive_days:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Requested leave of {days_count} days exceeds maximum consecutive allowed ({leave_type.max_consecutive_days} days)",
            )

        balance = None
        if leave_type.is_paid:
            # Lock the balance row before checking availability so concurrent
            # applications cannot overdraw the same leave balance. The row is
            # locked for the duration of this transaction only.
            balance = await self._get_leave_balance(
                data.employee_id, data.leave_type_id, data.from_date.year, for_update=True
            )
            available = float(balance.allocated - balance.used - balance.pending) if balance else 0.0
            if days_count > available:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Insufficient leave balance")

        app = LeaveApplication(
            employee_id=data.employee_id,
            leave_type_id=data.leave_type_id,
            leave_period_id=period_id,
            from_date=data.from_date,
            to_date=data.to_date,
            half_day=data.half_day,
            half_day_date=data.half_day_date if data.half_day else None,
            days_count=days_count,
            reason=data.reason,
            status="PENDING",
        )
        created = await self.repo.create_application(app)
        if balance is not None:
            balance.pending += Decimal(str(days_count))
        await self.flow_service.create_instance_if_configured("LEAVE", created.id, emp)
        await self.session.commit()
        return await self.get_application(created.id)

