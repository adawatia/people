from __future__ import annotations

import sys
from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select

from core.pagination import PaginatedResponse
from db.models import (
    AttendanceRecord,
    LeaveLedgerEntry,
)
from db.models import (
    now_ist as _default_now_ist,
)
from schemas.leaves import (
    LeaveApplicationRead,
)
from services.erp_outbox import enqueue_leave_event


def now_ist():
    leave_mod = sys.modules.get("services.leave_service")
    fn = getattr(leave_mod, "now_ist", None) if leave_mod is not None else None
    return (fn or _default_now_ist)()


class LeaveQueriesMixin:
    async def get_application(self, application_id: int, caller_user_id: int | None = None) -> LeaveApplicationRead:
        app = await self.repo.get_application_by_id(application_id)
        if not app:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave application not found")
        read_obj = LeaveApplicationRead.model_validate(app)
        if app.leave_type:
            read_obj.leave_type_name = app.leave_type.name
            read_obj.leave_type_code = app.leave_type.code
        if app.employee:
            read_obj.employee_name = f"{app.employee.first_name} {app.employee.last_name or ''}".strip()
            read_obj.employee_code = app.employee.employee_code
            read_obj.employee_photo_url = app.employee.photo_url
        entity_type = "LEAVE_CANCELLATION" if app.status == "CANCELLATION_PENDING" else "LEAVE"
        caller_emp = (
            await self.employee_repo.get_by_user_id(caller_user_id) if caller_user_id is not None else None
        )
        summaries = await self.flow_service.serialize_instances_map(
            entity_type, [(app.id, app.employee)], caller_emp
        )
        read_obj.approval_summary = summaries.get(app.id)
        return read_obj

    async def approve_leave(
        self,
        application_id: int,
        actioned_by_user_id: int,
    ) -> LeaveApplicationRead:
        app = await self.repo.get_application_by_id_for_update(application_id)
        if not app:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave application not found")
        if app.status != "PENDING":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Application is not in PENDING state")

        # Self-approval prevention
        emp = await self.employee_repo.get_by_id(app.employee_id)
        if emp and emp.user_id == actioned_by_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Approvers cannot approve their own leave applications",
            )

        if emp is not None:
            is_terminal, _ = await self.flow_service.act_on_instance(
                "LEAVE", app.id, actioned_by_user_id, emp, approve=True
            )
            if not is_terminal:
                await self.session.commit()
                return await self.get_application(app.id, caller_user_id=actioned_by_user_id)

        # Cache relationship data before any commit/expire
        leave_type_name = app.leave_type.name if app.leave_type else ""
        leave_type_code = app.leave_type.code if app.leave_type else ""
        include_holidays = app.leave_type.include_holidays if app.leave_type else False
        app_employee_id = app.employee_id
        app_from_date = app.from_date
        app_to_date = app.to_date
        app_half_day = app.half_day
        app_days_count = float(app.days_count)
        app_leave_type_id = app.leave_type_id
        app_id = app.id

        app.status = "APPROVED"
        app.actioned_by = actioned_by_user_id
        app.actioned_at = now_ist()
        # Outboxed in this same transaction: the ERP never sees an approval
        # whose balance/ledger writes were rolled back, and vice versa.
        await enqueue_leave_event(self.session, app, "APPROVED")

        if app.leave_type and app.leave_type.is_paid:
            balance = await self._get_leave_balance(
                app_employee_id, app_leave_type_id, app_from_date.year, for_update=True
            )
            if balance is None or balance.pending < Decimal(str(app_days_count)):
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Leave balance is no longer available")
            balance.pending -= Decimal(str(app_days_count))
            balance.used += Decimal(str(app_days_count))

        # Debit double-entry ledger
        debit_entry = LeaveLedgerEntry(
            employee_id=app_employee_id,
            leave_type_id=app_leave_type_id,
            transaction_type="APPLICATION",
            transaction_id=app_id,
            leaves=-app_days_count,  # Debit
            from_date=app_from_date,
            to_date=app_to_date,
            is_carry_forward=False,
            is_expired=False,
        )
        await self.repo.create_ledger_entry(debit_entry)

        # Update or create AttendanceRecord for the approved days
        holidays_set: set = set()
        if not include_holidays:
            holidays_set = await self.holiday_service.get_holidays_in_range(
                employee_id=app_employee_id,
                from_date=app_from_date,
                to_date=app_to_date,
            )

        curr = app_from_date
        while curr <= app_to_date:
            if curr not in holidays_set:
                rec = await self.attendance_record_repo.get_by_employee_and_date(app_employee_id, curr)
                status_to_set = "HALF_DAY" if app_half_day else "ON_LEAVE"
                if rec:
                    rec.status = status_to_set
                else:
                    new_rec = AttendanceRecord(
                        employee_id=app_employee_id,
                        attendance_date=curr,
                        status=status_to_set,
                        worked_minutes=0,
                        late_minutes=0,
                        early_exit_minutes=0,
                        overtime_minutes=0,
                    )
                    await self.attendance_record_repo.create(new_rec)
            curr += timedelta(days=1)

        await self.session.commit()
        return await self.get_application(app_id, caller_user_id=actioned_by_user_id)

    async def reject_leave(
        self,
        application_id: int,
        actioned_by_user_id: int,
        rejection_reason: str | None = None,
    ) -> LeaveApplicationRead:
        app = await self.repo.get_application_by_id_for_update(application_id)
        if not app:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave application not found")
        if app.status != "PENDING":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Application is not in PENDING state")

        emp = await self.employee_repo.get_by_id(app.employee_id)
        if emp and emp.user_id == actioned_by_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Approvers cannot reject their own leave request"
            )
        if emp is not None:
            await self.flow_service.act_on_instance(
                "LEAVE", app.id, actioned_by_user_id, emp, approve=False, remarks=rejection_reason
            )

        # Cache relationship data before commit/expire
        app_id = app.id
        app_employee_id = app.employee_id
        app_leave_type_id = app.leave_type_id
        app_from_date = app.from_date
        app_days_count = float(app.days_count)
        is_paid = bool(app.leave_type and app.leave_type.is_paid)

        app.status = "REJECTED"
        app.actioned_by = actioned_by_user_id
        app.actioned_at = now_ist()
        app.rejection_reason = rejection_reason
        await enqueue_leave_event(self.session, app, "REJECTED")
        if is_paid:
            balance = await self._get_leave_balance(
                app_employee_id, app_leave_type_id, app_from_date.year, for_update=True
            )
            if balance is not None:
                balance.pending = max(Decimal(0), balance.pending - Decimal(str(app_days_count)))
        await self.session.commit()
        return await self.get_application(app_id, caller_user_id=actioned_by_user_id)

    async def cancel_leave(
        self,
        application_id: int,
        cancelled_by_user_id: int,
    ) -> LeaveApplicationRead:
        app = await self.repo.get_application_by_id_for_update(application_id)
        if not app:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave application not found")
        if app.status not in ("PENDING", "APPROVED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Only PENDING or APPROVED leave can be cancelled"
            )
        if app.status == "APPROVED" and now_ist().date() >= app.from_date:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Started leave must be cancelled through an approved early-return request",
            )

        # Cache relationship data before commit/expire
        app_employee_id = app.employee_id
        app_leave_type_id = app.leave_type_id
        app_days_count = float(app.days_count)
        app_from_date = app.from_date
        app_to_date = app.to_date
        app_id = app.id

        was_approved = app.status == "APPROVED"
        app.status = "CANCELLED"
        app.actioned_by = cancelled_by_user_id
        app.actioned_at = now_ist()
        await self.flow_service.cancel_instance("LEAVE", app.id)
        await enqueue_leave_event(self.session, app, "CANCELLED")

        if app.leave_type and app.leave_type.is_paid:
            balance = await self._get_leave_balance(
                app_employee_id, app_leave_type_id, app_from_date.year, for_update=True
            )
            if balance is not None:
                if was_approved:
                    balance.used = max(Decimal(0), balance.used - Decimal(str(app_days_count)))
                else:
                    balance.pending = max(Decimal(0), balance.pending - Decimal(str(app_days_count)))

        # Reversal ledger entry and attendance cleanup if it was previously approved
        if was_approved:
            reversal_entry = LeaveLedgerEntry(
                employee_id=app_employee_id,
                leave_type_id=app_leave_type_id,
                transaction_type="REVERSAL",
                transaction_id=app_id,
                leaves=app_days_count,  # Credit back
                from_date=app_from_date,
                to_date=app_to_date,
                is_carry_forward=False,
                is_expired=False,
            )
            await self.repo.create_ledger_entry(reversal_entry)

            # Revert attendance records for the cancelled leave days
            curr = app_from_date
            while curr <= app_to_date:
                rec = await self.attendance_record_repo.get_by_employee_and_date(app_employee_id, curr)
                if rec and rec.status in ("ON_LEAVE", "HALF_DAY"):
                    if rec.punch_in or rec.punch_out or rec.worked_minutes > 0:
                        rec.status = "PRESENT"
                    else:
                        await self.attendance_record_repo.delete(rec)
                curr += timedelta(days=1)

        await self.session.commit()
        return await self.get_application(app_id, caller_user_id=cancelled_by_user_id)

    async def request_leave_cancellation(
        self,
        application_id: int,
        requested_by_user_id: int,
        effective_date: date | None,
        reason: str | None,
    ) -> LeaveApplicationRead:
        app = await self.repo.get_application_by_id_for_update(application_id)
        if not app:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave application not found")
        if app.status == "PENDING":
            return await self.cancel_leave(application_id, requested_by_user_id)
        if app.status != "APPROVED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Only pending or approved leave can be cancelled"
            )

        today = now_ist().date()
        if today < app.from_date:
            return await self.cancel_leave(application_id, requested_by_user_id)
        if today > app.to_date:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Completed leave cannot be cancelled; ask HR to create an attendance correction instead",
            )
        normalized_reason = reason.strip() if reason else ""
        if not normalized_reason:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="An early-return reason is required"
            )

        requested_effective_date = effective_date or today
        if (
            requested_effective_date != today
            or requested_effective_date < app.from_date
            or requested_effective_date > app.to_date
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="The early-return date must be today and within the approved leave period",
            )
        app.status = "CANCELLATION_PENDING"
        app.cancellation_requested_by = requested_by_user_id
        app.cancellation_requested_at = now_ist()
        app.cancellation_effective_date = requested_effective_date
        app.cancellation_reason = normalized_reason
        app.cancellation_rejection_reason = None
        emp = await self.employee_repo.get_by_id(app.employee_id)
        if emp is not None:
            await self.flow_service.create_instance_if_configured("LEAVE_CANCELLATION", app.id, emp)
        await self.session.commit()
        return await self.get_application(application_id, caller_user_id=requested_by_user_id)

    async def approve_leave_cancellation(self, application_id: int, actioned_by_user_id: int) -> LeaveApplicationRead:
        app = await self.repo.get_application_by_id_for_update(application_id)
        if not app:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave application not found")
        if app.status != "CANCELLATION_PENDING" or app.cancellation_effective_date is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="No cancellation request is awaiting approval"
            )
        employee = await self.employee_repo.get_by_id(app.employee_id)
        if employee and employee.user_id == actioned_by_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Approvers cannot approve their own leave cancellation"
            )
        if employee is not None:
            is_terminal, _ = await self.flow_service.act_on_instance(
                "LEAVE_CANCELLATION", app.id, actioned_by_user_id, employee, approve=True
            )
            if not is_terminal:
                await self.session.commit()
                return await self.get_application(application_id, caller_user_id=actioned_by_user_id)

        effective_date = app.cancellation_effective_date
        refundable_days = await self.calculate_leave_days(
            app.employee_id, app.leave_type, effective_date, app.to_date, app.half_day
        )
        original_from_date, original_to_date = app.from_date, app.to_date
        original_days = float(app.days_count)
        if app.leave_type.is_paid:
            balance = await self._get_leave_balance(
                app.employee_id, app.leave_type_id, original_from_date.year, for_update=True
            )
            if balance is not None:
                balance.used = max(Decimal(0), balance.used - Decimal(str(refundable_days)))
        existing_reversal = await self.session.scalar(
            select(LeaveLedgerEntry).where(
                LeaveLedgerEntry.transaction_type == "REVERSAL",
                LeaveLedgerEntry.transaction_id == app.id,
            )
        )
        if existing_reversal is not None:
            existing_reversal.leaves = float(existing_reversal.leaves) + refundable_days
            existing_reversal.from_date = min(existing_reversal.from_date, effective_date)
            existing_reversal.to_date = max(existing_reversal.to_date, original_to_date)
        else:
            await self.repo.create_ledger_entry(
                LeaveLedgerEntry(
                    employee_id=app.employee_id,
                    leave_type_id=app.leave_type_id,
                    transaction_type="REVERSAL",
                    transaction_id=app.id,
                    leaves=refundable_days,
                    from_date=effective_date,
                    to_date=original_to_date,
                    is_carry_forward=False,
                    is_expired=False,
                )
            )
        current_date = effective_date
        while current_date <= original_to_date:
            record = await self.attendance_record_repo.get_by_employee_and_date(app.employee_id, current_date)
            if record and record.status in ("ON_LEAVE", "HALF_DAY"):
                if record.punch_in or record.punch_out or record.worked_minutes > 0:
                    record.status = "PRESENT"
                else:
                    await self.attendance_record_repo.delete(record)
            current_date += timedelta(days=1)

        app.cancellation_actioned_by = actioned_by_user_id
        app.cancellation_actioned_at = now_ist()
        if effective_date <= original_from_date:
            app.status = "CANCELLED"
        else:
            app.status = "APPROVED"
            app.to_date = effective_date - timedelta(days=1)
            app.days_count = original_days - refundable_days
        # After the status/date mutation so the snapshot matches what ERP reads.
        await enqueue_leave_event(self.session, app, "CANCELLATION_APPROVED")
        await self.session.commit()
        return await self.get_application(application_id, caller_user_id=actioned_by_user_id)

    async def reject_leave_cancellation(
        self, application_id: int, actioned_by_user_id: int, rejection_reason: str | None
    ) -> LeaveApplicationRead:
        app = await self.repo.get_application_by_id_for_update(application_id)
        if not app:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Leave application not found")
        if app.status != "CANCELLATION_PENDING":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="No cancellation request is awaiting approval"
            )
        employee = await self.employee_repo.get_by_id(app.employee_id)
        if employee and employee.user_id == actioned_by_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Approvers cannot reject their own leave cancellation"
            )
        if employee is not None:
            await self.flow_service.act_on_instance(
                "LEAVE_CANCELLATION",
                app.id,
                actioned_by_user_id,
                employee,
                approve=False,
                remarks=rejection_reason,
            )
        app.status = "APPROVED"
        app.cancellation_actioned_by = actioned_by_user_id
        app.cancellation_actioned_at = now_ist()
        app.cancellation_rejection_reason = rejection_reason
        await self.session.commit()
        return await self.get_application(application_id, caller_user_id=actioned_by_user_id)

    async def list_applications(
        self,
        employee_id: int | None = None,
        status: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        unit_ids: set[int] | None = None,
        department_ids: set[int] | None = None,
    ) -> list[LeaveApplicationRead]:
        apps = await self.repo.list_applications(
            employee_id=employee_id,
            status=status,
            from_date=from_date,
            to_date=to_date,
            unit_ids=unit_ids,
            department_ids=department_ids,
        )
        reads = []
        for a in apps:
            r = LeaveApplicationRead.model_validate(a)
            if a.leave_type:
                r.leave_type_name = a.leave_type.name
                r.leave_type_code = a.leave_type.code
            if a.employee:
                r.employee_name = f"{a.employee.first_name} {a.employee.last_name or ''}".strip()
                r.employee_code = a.employee.employee_code
                r.employee_photo_url = a.employee.photo_url
            reads.append(r)
        return reads

    async def list_applications_page(
        self,
        employee_id: int | None = None,
        status: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        unit_ids: set[int] | None = None,
        department_ids: set[int] | None = None,
        extra_ids: list[int] | None = None,
        only_ids: list[int] | None = None,
        caller_user_id: int | None = None,
        search: str | None = None,
        sort_by: str | None = None,
        sort_order: str = "desc",
        page: int = 1,
        page_size: int = 25,
    ) -> PaginatedResponse[LeaveApplicationRead]:
        if from_date and to_date and from_date > to_date:
            raise HTTPException(422, "Start date must not be after end date")
        result = await self.repo.list_applications_page(
            page=page,
            page_size=page_size,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
            employee_id=employee_id,
            status=status,
            from_date=from_date,
            to_date=to_date,
            unit_ids=unit_ids,
            department_ids=department_ids,
            extra_ids=extra_ids,
            only_ids=only_ids,
        )
        apps = result["items"]
        caller_emp = (
            await self.employee_repo.get_by_user_id(caller_user_id) if caller_user_id is not None else None
        )
        leave_summaries = await self.flow_service.serialize_instances_map(
            "LEAVE",
            [(a.id, a.employee) for a in apps if a.status != "CANCELLATION_PENDING"],
            caller_emp,
        )
        cancel_summaries = await self.flow_service.serialize_instances_map(
            "LEAVE_CANCELLATION",
            [(a.id, a.employee) for a in apps if a.status == "CANCELLATION_PENDING"],
            caller_emp,
        )
        reads = []
        for a in apps:
            r = LeaveApplicationRead.model_validate(a)
            if a.leave_type:
                r.leave_type_name = a.leave_type.name
                r.leave_type_code = a.leave_type.code
            if a.employee:
                r.employee_name = f"{a.employee.first_name} {a.employee.last_name or ''}".strip()
                r.employee_code = a.employee.employee_code
                r.employee_photo_url = a.employee.photo_url
            r.approval_summary = (
                cancel_summaries.get(a.id) if a.status == "CANCELLATION_PENDING" else leave_summaries.get(a.id)
            )
            reads.append(r)
        return PaginatedResponse[LeaveApplicationRead](**dict(result, items=reads))
