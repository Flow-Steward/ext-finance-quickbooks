"""Choose the company of an authorized connection.

Flow Steward creates an OAuth connection without any settings of its own, so an
authorized connection does not know its company yet. Intuit names the company only in
the callback, which the host does not pass on. The Company page therefore asks for it,
QuickBooks confirms that the granted token can read it, and only then is it saved.
"""

from __future__ import annotations

import re
from typing import Any

from flowsteward_extension_sdk import host_mutation

from qbo.validation import Failure, require, text

SELECT_ACTION = "select_company"
MUTATION = "project_connection_config_compare_and_set"
# QuickBooks shows the Company ID in groups of digits separated by spaces.
COMPANY_ID_INPUT_LIMIT = 64


def requested_company(args: dict[str, Any]) -> dict[str, str]:
    """The company named in the form, as connection settings."""
    require(set(args) == {"connection_ref", "realm_id", "environment"}, "Invalid company fields.")
    realm = re.sub(r"\s", "", text(args["realm_id"], COMPANY_ID_INPUT_LIMIT))
    require(re.fullmatch(r"[0-9]{1,32}", realm), "Company ID must contain only digits.")
    environment = args["environment"]
    require(environment in ("sandbox", "production"), "Choose sandbox or production.")
    return {"realm_id": realm, "environment": environment}


def with_company(connection: dict[str, Any], company: dict[str, str]) -> dict[str, Any]:
    """The connection as it will be once saved; a company that is set never changes."""
    config = connection.get("config")
    require(isinstance(config, dict), "Invalid connection.", "invalid_connection")
    current = dict(config or {})
    for key, value in company.items():
        if current.get(key, value) != value:
            raise Failure(
                "invalid_connection",
                "This connection already belongs to another company. Create another connection.",
            )
    require(
        "realm_id" in current or company,
        "Choose the company of this connection on the Company page first.",
        "invalid_connection",
    )
    return {**connection, "config": {**current, **company}}


def save_company(connection_id: str, company: dict[str, str]) -> dict[str, Any]:
    """The host mutation that records the company unless another one was saved meanwhile."""
    return host_mutation(
        MUTATION,
        {
            "connection_id": connection_id,
            "expect": [
                {"path": key, "state": "absent_or_equals", "value": value}
                for key, value in company.items()
            ],
            "set": dict(company),
        },
    )
