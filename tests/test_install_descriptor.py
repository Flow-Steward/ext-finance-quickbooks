"""The descriptor can be validated without extension.yaml, as Flow Steward does on install.

1.0.0 to 1.0.6 repeated the OAuth providers in extension-descriptor.yaml but not the
callback they use, and the install was refused: "OAuth callback 'oauth_authorization' is
not declared by this extension".
"""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_text())


def undeclared_oauth_callbacks(document):
    contract = document.get("runtime", {}).get("extension_contract_v2") or {}
    used = {provider["callback_id"] for provider in contract.get("oauth_providers", [])}
    declared = {
        callback["callback_id"]
        for callback in document.get("callbacks", [])
        if callback["purpose"] == "oauth_authorization" and callback["methods"] == ["GET"]
    }
    return used - declared


@pytest.mark.parametrize("path", ["extension.yaml", "extension-descriptor.yaml"])
def test_oauth_callbacks_are_declared_where_they_are_used(path):
    assert undeclared_oauth_callbacks(read(path)) == set()


def test_descriptor_takes_the_contract_from_the_manifest():
    manifest = read("extension.yaml")
    descriptor = read("extension-descriptor.yaml")
    assert descriptor["runtime"] == {"contract_version": manifest["runtime"]["contract_version"]}
    assert descriptor["release_version"] == manifest["version"]
    assert manifest["runtime"]["extension_contract_v2"]["oauth_providers"]


def test_the_check_catches_the_1_0_6_descriptor():
    released = {"runtime": read("extension.yaml")["runtime"]}
    assert undeclared_oauth_callbacks(released) == {"oauth_authorization"}
