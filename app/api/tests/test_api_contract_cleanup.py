"""Regression checks for the canonical, coordinated API surface."""

import pytest
from pydantic import ValidationError

from main import app, erp_app
from schemas.employees import EmployeeUpsert


def test_erp_ingestion_uses_only_canonical_bulk_routes():
    paths = erp_app.openapi()["paths"]

    assert "/v1/attendance/records" not in paths
    assert "/v1/leaves/balances" not in paths
    assert "/v1/attendance/records/bulk" in paths
    assert "/v1/leaves/balances/bulk" in paths


def test_erp_master_data_uses_batch_routes_for_repeated_entities():
    paths = erp_app.openapi()["paths"]
    prefix = "/v1"
    for path in ("/organization/{erp_id}", "/shifts/by-erp-id/{erp_id}"):
        assert set(paths[prefix + path]) == {"put"}

    for path in (
        "/units/by-erp-id/{erp_id}",
        "/departments/by-erp-id/{erp_id}",
        "/designations/by-erp-id/{erp_id}",
        "/employees/by-erp-id/{erp_id}",
        "/employees/by-erp-id/{erp_id}/activate",
        "/employees/by-erp-id/{erp_id}/deactivate",
        "/shifts/assignments",
    ):
        assert prefix + path not in paths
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
        "/employees/by-erp-id/{erp_id}/password-reset",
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

    # Batch endpoints are the only write path for repeated ERP entities.
    bulk = (
        "/units/bulk",
        "/departments/bulk",
        "/designations/bulk",
        "/employees/bulk",
    )
    for path in bulk:
        assert set(paths[prefix + path]) == {"put"}

    # 18 sync/read integration routes plus four operational endpoints.
    assert len([path for path in paths if path.startswith(prefix)]) == 22


def test_employee_onboarding_is_exposed_only_through_erp_bulk_upsert():
    paths = erp_app.openapi()["paths"]

    assert "/api/v1/employees/onboard" not in app.openapi()["paths"]
    assert "/v1/employees/by-erp-id/{erp_id}" not in paths
    operation = paths["/v1/employees/bulk"]["put"]
    request_schema = erp_app.openapi()["components"]["schemas"]
    schema_ref = operation["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    bulk_schema = request_schema[schema_ref.rsplit("/", 1)[-1]]
    item_ref = bulk_schema["properties"]["employees"]["items"]["$ref"]
    properties = request_schema[item_ref.rsplit("/", 1)[-1]]["properties"]
    assert "role" in properties
    assert "business_role" not in properties
    assert not {"unit_id", "department_id", "designation_id", "shift_id", "reporting_manager_id"} & set(properties)
    assert request_schema[item_ref.rsplit("/", 1)[-1]]["additionalProperties"] is False
    with pytest.raises(ValidationError, match="business_role"):
        EmployeeUpsert.model_validate({"business_role": "ORGANIZATION_OWNER"})
    with pytest.raises(ValidationError):
        EmployeeUpsert.model_validate({"unit_id": 17})


def test_public_attendance_checkins_are_read_only():
    checkins = app.openapi()["paths"]["/api/v1/attendance/checkins"]
    assert set(checkins) == {"get"}
    assert "/api/v1/attendance/checkins/bulk" not in app.openapi()["paths"]


def test_erp_leave_master_data_is_under_the_integration_namespace():
    paths = erp_app.openapi()["paths"]

    assert "/api/v1/leaves/periods" in app.openapi()["paths"]
    assert set(app.openapi()["paths"]["/api/v1/leaves/periods"]) == {"get"}
    assert "/api/v1/leaves/types" in app.openapi()["paths"]
    assert set(app.openapi()["paths"]["/api/v1/leaves/types"]) == {"get"}
    assert "/v1/leaves/periods" in paths
    assert "/v1/leaves/types" in paths
    assert "/v1/leaves/types/by-code/{leave_type_code}" in paths
    assert "/v1/leaves/types/{type_id}" not in paths


def test_erp_shift_assignment_batch_uses_only_external_reference_ids():
    schema = erp_app.openapi()
    path = (
        "/v1/shifts/assignments/by-erp-id/"
        "{employee_erp_id}/shift/{shift_erp_id}/from/{effective_from}/cancel"
    )
    assert path in schema["paths"]
    assert "/v1/shifts/assignments" not in schema["paths"]
    operation = schema["paths"]["/v1/shifts/assignments/bulk"]["post"]
    request_schema = operation["requestBody"]["content"]["application/json"]["schema"]
    request_name = request_schema["$ref"].rsplit("/", 1)[-1]
    request_fields = schema["components"]["schemas"][request_name]["properties"]
    assert {"employee_erp_ids", "shift_erp_id"} <= set(request_fields)
    assert not {"employee_ids", "shift_id"} & set(request_fields)
    assert "200" in operation["responses"]


def test_collection_contracts_publish_search_not_q():
    paths = app.openapi()["paths"]
    for path in ("/api/v1/employees/", "/api/v1/overtime/"):
        parameters = {item["name"] for item in paths[path]["get"]["parameters"]}
        assert "search" in parameters
        assert "q" not in parameters


def test_erp_bulk_and_feed_operations_have_explicit_response_schemas():
    paths = erp_app.openapi()["paths"]
    operations = (
        paths["/v1/attendance/records/bulk"]["post"],
        paths["/v1/holidays/bulk"]["post"],
        paths["/v1/overtime/records/bulk"]["post"],
        paths["/v1/leaves/balances/bulk"]["post"],
        paths["/v1/leaves/changes"]["get"],
        paths["/v1/leaves/changes/ack"]["post"],
    )
    for operation in operations:
        assert "application/json" in operation["responses"]["200"]["content"]
