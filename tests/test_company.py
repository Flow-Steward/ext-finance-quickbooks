"""Choosing the company of an authorized connection, at the host boundary."""

import io
from email.message import Message
from unittest.mock import patch
from urllib.error import HTTPError

import pytest

from test_runtime import envelope, invoke

COMPANY = {"CompanyInfo": {"Id": "1", "CompanyName": "Example UK", "Country": "GB"}}
# The non-secret part of the OAuth status Flow Steward adds to every connection.
OAUTH = {"lifecycle_status": "connected", "token_type": "Bearer"}


def connected(name="select_company", config=None, **values):
    payload = envelope(name)
    payload["action"]["target"]["connection"]["config"] = {"oauth": OAUTH, **(config or {})}
    payload["action"]["input"] = {
        "connection_ref": "company-1",
        "realm_id": "456",
        "environment": "production",
        **values,
    }
    return payload


def test_the_company_is_confirmed_by_quickbooks_and_saved():
    result, send = invoke(connected(realm_id=" 9130 3456 "), COMPANY)
    assert result["ok"], result
    assert result["result"] == {
        "company_name": "Example UK",
        "realm_id": "91303456",
        "environment": "production",
    }
    request = send.call_args.args[0]
    assert request.full_url.startswith(
        "https://quickbooks.api.intuit.com/v3/company/91303456/companyinfo/91303456?"
    )
    saved = {"realm_id": "91303456", "environment": "production"}
    assert result["host_mutations"] == [
        {
            "kind": "project_connection_config_compare_and_set",
            "payload": {
                "connection_id": "company-1",
                "expect": [
                    {"path": key, "state": "absent_or_equals", "value": value}
                    for key, value in saved.items()
                ],
                "set": saved,
            },
        }
    ]


def test_a_company_the_token_cannot_read_is_not_saved():
    from main import handle
    from qbo import transport

    refused = HTTPError("https://x", 403, "", Message(), io.BytesIO(b"{}"))
    with (
        patch.object(transport, "resolve_pinned_ips", return_value=("8.8.8.8",)),
        patch.object(transport, "open_pinned_url", side_effect=refused),
    ):
        result = handle(connected())
    assert result["error_code"] == "authentication_failed"
    assert "host_mutations" not in result


@pytest.mark.parametrize(
    ("saved", "values", "code"),
    [
        ({}, {"realm_id": "../456"}, "invalid_payload"),
        ({}, {"realm_id": "4" * 33}, "invalid_payload"),
        ({}, {"environment": "live"}, "invalid_payload"),
        ({}, {"base_url": "https://evil.invalid"}, "invalid_payload"),
        ({}, {"connection_ref": "other"}, "invalid_connection"),
        ({"realm_id": "123"}, {}, "invalid_connection"),
        ({"realm_id": "456", "environment": "sandbox"}, {}, "invalid_connection"),
    ],
)
def test_an_invalid_or_different_company_is_refused_before_any_request(saved, values, code):
    result, send = invoke(connected(config=saved, **values), COMPANY)
    assert result["error_code"] == code
    assert "host_mutations" not in result
    assert not send.called


def test_test_mode_checks_the_company_without_saving_it():
    payload = connected()
    payload["runtime_context"]["test_mode"] = True
    result, _ = invoke(payload, COMPANY)
    assert result["ok"] is True
    assert "host_mutations" not in result


@pytest.mark.parametrize("name", ["verify_company", "get_customer"])
def test_a_connection_without_a_company_says_what_to_do(name):
    payload = connected(name)
    payload["action"]["input"] = {"connection_ref": "company-1", "entity_id": "7"}
    result, send = invoke(payload)
    assert result["error_code"] == "invalid_connection"
    assert "Company page" in result["error"]
    assert not send.called


def test_operations_accept_the_oauth_status_the_host_adds():
    """Up to 1.0.6 every operation refused a real connection because of this key."""
    payload = envelope("get_customer")
    payload["action"]["target"]["connection"]["config"]["oauth"] = OAUTH
    result, _ = invoke(payload)
    assert result["ok"], result
    assert result["result"]["data"]["Id"] == "7"
