"""Regression checks for the canonical, coordinated API surface."""

import pytest
from pydantic import ValidationError

from main import app
from schemas.employees import EmployeeUpsert


def test_erp_ingestion_uses_only_canonical_bulk_routes():
    paths = app.openapi()["paths"]

    assert "/api/v1/integrations/erp/attendance/records" not in paths
    assert "/api/v1/integrations/erp/leaves/balances" not in paths
    assert "/api/v1/integrations/erp/attendance/records/bulk" in paths
    assert "/api/v1/integrations/erp/leaves/balances/bulk" in paths


def test_erp_master_data_has_one_write_route_per_external_identity():
    paths = app.openapi()["paths"]
    prefix = "/api/v1/integrations/erp"
    upserts = (
        "/organization/{erp_id}",
        "/units/by-erp-id/{erp_id}",
        "/departments/by-erp-id/{erp_id}",
        "/designations/by-erp-id/{erp_id}",
        "/employees/by-erp-id/{erp_id}",
        "/shifts/by-erp-id/{erp_id}",
    )
    for path in upserts:
        assert set(paths[prefix + path]) == {"put"}

    for path in ("/units", "/departments", "/designations", "/employees", "/shifts"):
        assert prefix + path not in paths
    for path in (
        "/units/{unit_id}",
        "/departments/{department_id}",
        "/designations/{designation_id}",
        "/employees/{employee_id}",
        "/shifts/{shift_id}",
    ):
        assert prefix + path not in paths

    retained = (
        "/employees/by-erp-id/{erp_id}/deactivate",
        "/employees/by-erp-id/{erp_id}/activate",
        "/employees/by-erp-id/{erp_id}/password-reset",
        "/shifts/assignments",
        "/shifts/assignments/bulk",
        "/shifts/assignments/by-erp-id/{employee_erp_id}/shift/{shift_erp_id}/from/{effective_from}/cancel",
        "/leaves/periods",
        "/leaves/types",
        "/leaves/types/by-code/{leave_type_code}",
    )
    assert all(prefix + path in paths for path in retained)
    assert prefix + "/employees/{employee_id}/deactivate" not in paths
    assert prefix + "/employees/{employee_id}/activate" not in paths
    assert prefix + "/employees/{employee_id}/password-reset" not in paths
    assert prefix + "/shifts/assignments/{assignment_id}/cancel" not in paths
    assert prefix + "/leaves/types/{type_id}" not in paths
    assert "/api/v1/auth/integrations/erp/employees/{employee_id}/password-reset" not in paths

    # Bulk upserts are additive page endpoints, not a second identity-keyed write
    # route: they carry many erp_ids in the body instead of one in the path.
    bulk = (
        "/units/bulk",
        "/departments/bulk",
        "/designations/bulk",
        "/employees/bulk",
    )
    for path in bulk:
        assert set(paths[prefix + path]) == {"put"}

    # 25 write/read integration routes plus four operational endpoints:
    # sync/status, sync/pending-events, and the two reconciliation reports.
    assert len([path for path in paths if path.startswith(prefix)]) == 29


def test_employee_onboarding_is_exposed_only_through_erp_upsert():
    paths = app.openapi()["paths"]

    assert "/api/v1/employees/onboard" not in paths
    operation = paths["/api/v1/integrations/erp/employees/by-erp-id/{erp_id}"]["put"]
    assert set(paths["/api/v1/integrations/erp/employees/by-erp-id/{erp_id}"]) == {"put"}
    schema_ref = operation["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    properties = app.openapi()["components"]["schemas"][schema_ref.rsplit("/", 1)[-1]]["properties"]
    assert "role" in properties
    assert "business_role" not in properties
    assert not {"unit_id", "department_id", "designation_id", "shift_id", "reporting_manager_id"} & set(properties)
    request_schema = app.openapi()["components"]["schemas"][schema_ref.rsplit("/", 1)[-1]]
    assert request_schema["additionalProperties"] is False
    with pytest.raises(ValidationError, match="business_role"):
        EmployeeUpsert.model_validate({"business_role": "ORGANIZATION_OWNER"})
    with pytest.raises(ValidationError):
        EmployeeUpsert.model_validate({"unit_id": 17})


def test_public_attendance_checkins_are_read_only():
    checkins = app.openapi()["paths"]["/api/v1/attendance/checkins"]
    assert set(checkins) == {"get"}
    assert "/api/v1/attendance/checkins/bulk" not in app.openapi()["paths"]


def test_erp_leave_master_data_is_under_the_integration_namespace():
    paths = app.openapi()["paths"]

    assert "/api/v1/leaves/periods" in paths
    assert set(paths["/api/v1/leaves/periods"]) == {"get"}
    assert "/api/v1/leaves/types" in paths
    assert set(paths["/api/v1/leaves/types"]) == {"get"}
    assert "/api/v1/integrations/erp/leaves/periods" in paths
    assert "/api/v1/integrations/erp/leaves/types" in paths
    assert "/api/v1/integrations/erp/leaves/types/by-code/{leave_type_code}" in paths
    assert "/api/v1/integrations/erp/leaves/types/{type_id}" not in paths


def test_erp_shift_assignment_contract_uses_only_external_reference_ids():
    schema = app.openapi()
    path = (
        "/api/v1/integrations/erp/shifts/assignments/by-erp-id/"
        "{employee_erp_id}/shift/{shift_erp_id}/from/{effective_from}/cancel"
    )
    assert path in schema["paths"]
    operation = schema["paths"]["/api/v1/integrations/erp/shifts/assignments"]["post"]
    response_schema = operation["responses"]["201"]["content"]["application/json"]["schema"]
    response_name = response_schema["$ref"].rsplit("/", 1)[-1]
    response_fields = schema["components"]["schemas"][response_name]["properties"]
    assert {"employee_erp_id", "shift_erp_id"} <= set(response_fields)
    assert not {"id", "employee_id", "shift_id"} & set(response_fields)


def test_collection_contracts_publish_search_not_q():
    paths = app.openapi()["paths"]
    for path in ("/api/v1/employees/", "/api/v1/overtime/"):
        parameters = {item["name"] for item in paths[path]["get"]["parameters"]}
        assert "search" in parameters
        assert "q" not in parameters


def test_erp_bulk_and_feed_operations_have_explicit_response_schemas():
    paths = app.openapi()["paths"]
    operations = (
        paths["/api/v1/integrations/erp/attendance/records/bulk"]["post"],
        paths["/api/v1/integrations/erp/holidays/bulk"]["post"],
        paths["/api/v1/integrations/erp/overtime/records/bulk"]["post"],
        paths["/api/v1/integrations/erp/leaves/balances/bulk"]["post"],
        paths["/api/v1/integrations/erp/leaves/changes"]["get"],
        paths["/api/v1/integrations/erp/leaves/changes/ack"]["post"],
    )
    for operation in operations:
        assert "application/json" in operation["responses"]["200"]["content"]
