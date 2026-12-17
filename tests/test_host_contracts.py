"""The bundle against the real host. Runs only where the Flow Steward source is at /app.

Private host imports are confined to tests; the runtime uses only the public SDK.
"""

from pathlib import Path

import pytest

from test_runtime import envelope, invoke

ROOT = Path(__file__).resolve().parents[1]
CONNECTION_TYPE = "quickbooks_company"
pytestmark = pytest.mark.skipif(not Path("/app/core").is_dir(), reason="needs the host source")


@pytest.fixture
def installed(monkeypatch):
    """The descriptor as an install builds it: validated alone, then joined with the bundle."""
    monkeypatch.syspath_prepend("/app")
    from core.application.extensions.descriptor_bundle_runtime import (
        descriptor_with_bundle_runtime,
    )
    from core.application.extensions.lifecycle import validate_extension_descriptor_file

    path = ROOT / "extension-descriptor.yaml"
    result = validate_extension_descriptor_file(path)
    assert result["valid"] is True, result["errors"]
    merged, errors = descriptor_with_bundle_runtime(
        descriptor_path=path, normalized_descriptor=result["normalized"]
    )
    assert errors == []
    return merged


def test_the_host_accepts_the_package(installed):
    assert [row["provider_id"] for row in installed["oauth_providers"]] == ["intuit_oauth"]
    assert [row["callback_id"] for row in installed["callbacks"]] == ["oauth_authorization"]
    assert [row["connection_type_id"] for row in installed["connection_types"]] == [CONNECTION_TYPE]
    assert len(installed["operation_manifest"]) == 145


def test_the_host_starts_authorization_from_the_connection_page(installed):
    from core.application.extensions.oauth_authorization import OAuthAuthorizationService

    assert OAuthAuthorizationService._return_page_owns_intent(
        installed,
        page_id="connection",
        provider_id="intuit_oauth",
        connection_type=CONNECTION_TYPE,
        intent_id="company_connect",
    )


def test_the_host_saves_the_chosen_company_and_operations_then_work(monkeypatch):
    monkeypatch.syspath_prepend("/app")
    from core.application.extensions.connection_config_mutation import (
        apply_conditional_connection_config,
    )
    from core.application.extensions.oauth_connection_runtime_config import (
        runtime_connection_config,
    )
    from core.application.extensions.runtime_host_grants import trusted_mutation_grant
    from core.infrastructure.extension_runtime.extension_runtime_compile import (
        compile_extension_bundle,
    )

    bundle = compile_extension_bundle(ROOT, logical_bundle_dir_name="flowsteward_quickbooks")
    assert bundle["status"] == "valid", bundle
    # What the host stores right after authorization: no settings, only its own status.
    row = {
        "connection_type": CONNECTION_TYPE,
        "connection_config": {"oauth": {"lifecycle_status": "connected", "token_type": "Bearer"}},
    }

    class Store:
        def mutate_locked_project_connection_config(self, *, transform, **scope):
            current = row["connection_config"]
            current.update(transform(row, lambda path, value: current[path[0]] == value))
            return True

    def call(name, response, **values):
        payload = envelope(name)
        payload["action"]["input"] = {"connection_ref": "company-1", **values}
        payload["action"]["target"]["connection"]["config"] = runtime_connection_config(row)
        return invoke(payload, response)[0]

    chosen = call(
        "select_company",
        {"CompanyInfo": {"Id": "1", "CompanyName": "Example UK"}},
        realm_id="456",
        environment="production",
    )
    [mutation] = chosen["host_mutations"]
    grant = trusted_mutation_grant(bundle, mutation["kind"])
    assert grant is not None
    apply_conditional_connection_config(
        mutation["payload"],
        db=Store(),
        extension=bundle,
        grant=grant,
        account_id="a",
        project_id="p",
        extension_id="flowsteward.quickbooks",
        connection_id="company-1",
        extension_install_id="install-1",
    )
    assert row["connection_config"]["realm_id"] == "456"
    read = call("get_customer", {"Customer": {"Id": "7"}}, entity_id="7")
    assert read["ok"], read
