from routers.erp.attendance import router as attendance_router
from routers.erp.employees import router as employees_router
from routers.erp.holidays import router as holidays_router
from routers.erp.leaves import router as leaves_router
from routers.erp.master_data import router as master_data_router
from routers.erp.operations import router as operations_router
from routers.erp.overtime import router as overtime_router
from routers.erp.shifts import router as shifts_router

__all__ = [
    "attendance_router",
    "employees_router",
    "holidays_router",
    "leaves_router",
    "master_data_router",
    "operations_router",
    "overtime_router",
    "shifts_router",
]
