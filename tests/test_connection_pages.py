"""A company can be connected and chosen from the extension's own pages.

Flow Steward shows Connect only on a project page whose connection_form names the
connection type, its OAuth provider and one of the provider's intents. Up to 1.0.6 no page
had one. An OAuth connection is created without settings, so a second form saves the company.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONNECTION_TYPE = "quickbooks_company"


def read(path):
    return json.loads((ROOT / path).read_text())


PAGES = {
    page["page_id"]: page
    for page in (read(f"ui/{row['ref']}") for row in read("ui/ui_manifest.yaml")["pages"])
}
ACTIONS = {action["action_id"]: action for action in read("ui/actions/actions.yaml")["actions"]}
MANIFEST = read("extension.yaml")


def components(kind):
    return [
        (page, component)
        for page in PAGES.values()
        for component in page["components"]
        if component["type"] == kind
    ]


def test_the_company_connection_type_has_a_connect_form():
    [(page, form)] = components("connection_form")
    provider = MANIFEST["runtime"]["extension_contract_v2"]["oauth_providers"][0]
    declared = read("contracts/connection_types.yaml")["connection_types"][0]
    data = form["data"]
    assert page["project_scoped"] is True
    assert data["connection_type"] == declared["connection_type_id"] == CONNECTION_TYPE
    assert data["oauth_provider_id"] == declared["auth"]["provider_id"] == provider["provider_id"]
    assert data["oauth_intent"] in {i["intent_id"] for i in provider["authorization_intents"]}
    assert data["test_action"] in ACTIONS


def test_a_form_saves_every_setting_the_connection_requires():
    [(page, form)] = components("form")
    assert page["project_scoped"] is True
    assert page["connection"] == {"connection_type_ids": [CONNECTION_TYPE]}
    action = ACTIONS[form["data"]["save_action"]]
    fields = {field["path"]: field for field in form["ui_schema"]["fields"]}
    schema = read("contracts/connection_types.yaml")["connection_types"][0]["config_schema"]
    assert set(schema["required"]) <= set(fields)
    assert {p["name"] for p in action["parameters"]} == {"connection_ref", *fields}
    offered = {option["value"] for option in fields["environment"]["options"]}
    assert offered == set(schema["properties"]["environment"]["enum"])


def test_only_the_company_form_may_change_the_connection():
    [(_, form)] = components("form")
    granted = MANIFEST["runtime_grants"]["mutations"]
    assert granted == {
        "project_connection_config_compare_and_set": {"connection_type_ids": [CONNECTION_TYPE]}
    }
    mutating = {name for name, action in ACTIONS.items() if action["mutates_platform"]}
    assert mutating == {form["data"]["save_action"]}
    assert ACTIONS[form["data"]["save_action"]]["workflow_visible"] is False
