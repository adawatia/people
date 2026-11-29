from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.pagination import PaginatedResponse
from db.models import AttendanceRecord, WorkArrangementRequest, now_ist
from repositories.attendance_record_repo import AttendanceRecordRepository
from repositories.employee_repo import EmployeeRepository
from repositories.work_arrangement_repo import WorkArrangementRepository
from schemas.work_arrangements import WorkArrangementCreate, WorkArrangementRead
from services.approval_flow_service import ApprovalFlowService


class WorkArrangementService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repo = WorkArrangementRepository(session)
        self.employee_repo = EmployeeRepository(session)
        self.attendance_record_repo = AttendanceRecordRepository(session)
        self.flow_service = ApprovalFlowService(session)

    async def create_request(self, data: WorkArrangementCreate) -> WorkArrangementRead:
        if data.to_date < data.from_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="to_date must be greater than or equal to from_date",
            )

        emp = await self.employee_repo.get_by_id(data.employee_id)
        if not emp:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")

        arr_type = data.arrangement_type.upper()
        if arr_type != "WORK_FROM_HOME":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only work-from-home requests are currently supported",
            )

        overlap = await self.repo.find_overlapping(data.employee_id, data.from_date, data.to_date)
        if overlap:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Employee already has an active work arrangement request for these dates",
            )

        # Check for overlapping pending or approved leave applications
        from sqlalchemy import select

        from db.models import LeaveApplication

        leave_stmt = select(LeaveApplication).where(
            LeaveApplication.employee_id == data.employee_id,
            LeaveApplication.status.in_(["PENDING", "APPROVED", "CANCELLATION_PENDING"]),
            LeaveApplication.from_date <= data.to_date,
            LeaveApplication.to_date >= data.from_date,
        )
        existing_leave = (await self.session.execute(leave_stmt)).scalars().first()
        if existing_leave:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Employee already has a pending or approved leave overlapping with these dates",
            )

        req = WorkArrangementRequest(
            employee_id=data.employee_id,
            arrangement_type=arr_type,
            from_date=data.from_date,
            to_date=data.to_date,
            reason=data.reason,
            destination_location=data.destination_location,
            contact_phone=data.contact_phone,
            status="PENDING",
        )
        created = await self.repo.create(req)
        await self.flow_service.create_instance_if_configured("WORK_ARRANGEMENT", created.id, emp)
        await self.session.commit()
        return await self.get_request(created.id)

    async def approve_request(
        self,
        request_id: int,
        actioned_by_user_id: int,
    ) -> WorkArrangementRead:
        req = await self.repo.get_by_id_for_update(request_id)
        if not req:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work arrangement request not found")
        if req.status != "PENDING":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Request is not in PENDING state")

        # Self-approval prevention
        emp = await self.employee_repo.get_by_id(req.employee_id)
        if emp and emp.user_id == actioned_by_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Approvers cannot approve their own work arrangement requests",
            )
        if emp is not None:
            is_terminal, _ = await self.flow_service.act_on_instance(
                "WORK_ARRANGEMENT", req.id, actioned_by_user_id, emp, approve=True
            )
            if not is_terminal:
                await self.session.commit()
                return await self.get_request(req.id, caller_user_id=actioned_by_user_id)

        req.status = "APPROVED"
        req.actioned_by = actioned_by_user_id
        req.actioned_at = now_ist()

        # Update attendance records accordingly
        status_to_set = "WORK_FROM_HOME" if req.arrangement_type == "WORK_FROM_HOME" else "PRESENT"

        curr = req.from_date
        while curr <= req.to_date:
            rec = await self.attendance_record_repo.get_by_employee_and_date(req.employee_id, curr)
            if rec:
                rec.status = status_to_set
            else:
                new_rec = AttendanceRecord(
                    employee_id=req.employee_id,
                    attendance_date=curr,
                    status=status_to_set,
                    worked_minutes=480 if status_to_set == "PRESENT" else 0,
                    late_minutes=0,
                    early_exit_minutes=0,
                    overtime_minutes=0,
                )
                await self.attendance_record_repo.create(new_rec)
            curr += timedelta(days=1)

        await self.session.commit()
        return await self.get_request(req.id, caller_user_id=actioned_by_user_id)

    async def reject_request(
        self,
        request_id: int,
        actioned_by_user_id: int,
        rejection_reason: str | None = None,
    ) -> WorkArrangementRead:
        req = await self.repo.get_by_id_for_update(request_id)
        if not req:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work arrangement request not found")
        if req.status != "PENDING":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Request is not in PENDING state")

        # Self-approval prevention
        emp = await self.employee_repo.get_by_id(req.employee_id)
        if emp and emp.user_id == actioned_by_user_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Approvers cannot act on their own work arrangement requests",
            )
        if emp is not None:
            await self.flow_service.act_on_instance(
                "WORK_ARRANGEMENT", req.id, actioned_by_user_id, emp, approve=False, remarks=rejection_reason
            )

        req.status = "REJECTED"
        req.actioned_by = actioned_by_user_id
        req.actioned_at = now_ist()
        req.rejection_reason = rejection_reason
        await self.session.commit()
        return await self.get_request(req.id, caller_user_id=actioned_by_user_id)

    async def cancel_request(
        self,
        request_id: int,
        cancelled_by_user_id: int,
    ) -> WorkArrangementRead:
        req = await self.repo.get_by_id_for_update(request_id)
        if not req:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work arrangement request not found")
        if req.status not in ("PENDING", "APPROVED"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Only PENDING or APPROVED requests can be cancelled"
            )

        was_approved = req.status == "APPROVED"
        req.status = "CANCELLED"
        req.actioned_by = cancelled_by_user_id
        req.actioned_at = now_ist()
        await self.flow_service.cancel_instance("WORK_ARRANGEMENT", req.id)

        # Revert attendance records if previously approved
        if was_approved:
            status_to_check = "WORK_FROM_HOME" if req.arrangement_type == "WORK_FROM_HOME" else "PRESENT"
            curr = req.from_date
            while curr <= req.to_date:
                rec = await self.attendance_record_repo.get_by_employee_and_date(req.employee_id, curr)
                if rec and rec.status == status_to_check:
                    if not (rec.punch_in or rec.punch_out):
                        await self.attendance_record_repo.delete(rec)
                curr += timedelta(days=1)

        await self.session.commit()
        return await self.get_request(req.id, caller_user_id=cancelled_by_user_id)

    async def get_request(self, request_id: int, caller_user_id: int | None = None) -> WorkArrangementRead:
        req = await self.repo.get_by_id(request_id)
        if not req:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Work arrangement request not found")
        read_obj = WorkArrangementRead.model_validate(req)
        caller_emp = (
            await self.employee_repo.get_by_user_id(caller_user_id) if caller_user_id is not None else None
        )
        summaries = await self.flow_service.serialize_instances_map(
            "WORK_ARRANGEMENT", [(req.id, req.employee)], caller_emp
        )
        read_obj.approval_summary = summaries.get(req.id)
        return read_obj

    async def list_requests(
        self,
        employee_id: int | None = None,
        status: str | None = None,
        arrangement_type: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        unit_ids: set[int] | None = None,
        department_ids: set[int] | None = None,
    ) -> list[WorkArrangementRead]:
        requests = await self.repo.list_requests(
            employee_id=employee_id,
            status=status,
            arrangement_type=arrangement_type,
            from_date=from_date,
            to_date=to_date,
            unit_ids=unit_ids,
            department_ids=department_ids,
        )
        return [WorkArrangementRead.model_validate(r) for r in requests]

    async def list_requests_page(
        self,
        employee_id: int | None = None,
        status: str | None = None,
        arrangement_type: str | None = None,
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
    ) -> PaginatedResponse[WorkArrangementRead]:
        if from_date and to_date and from_date > to_date:
            raise HTTPException(422, "Start date must not be after end date")
        result = await self.repo.list_requests_page(
            page=page,
            page_size=page_size,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
            employee_id=employee_id,
            status=status,
            arrangement_type=arrangement_type,
            from_date=from_date,
            to_date=to_date,
            unit_ids=unit_ids,
            department_ids=department_ids,
            extra_ids=extra_ids,
            only_ids=only_ids,
        )
        caller_emp = (
            await self.employee_repo.get_by_user_id(caller_user_id) if caller_user_id is not None else None
        )
        summaries = await self.flow_service.serialize_instances_map(
            "WORK_ARRANGEMENT", [(r.id, r.employee) for r in result["items"]], caller_emp
        )
        items = [
            WorkArrangementRead.model_validate(r).model_copy(update={"approval_summary": summaries.get(r.id)})
            for r in result["items"]
        ]

        return PaginatedResponse[WorkArrangementRead](**dict(result, items=items))
