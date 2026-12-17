"""Regenerate declarative host contracts from the pinned operation catalog."""

import json
import pathlib
import re
from typing import Any

root = pathlib.Path(__file__).resolve().parents[1]
catalog = json.loads((root / "contracts/catalog.yaml").read_text())
ops = catalog["operations"]
VERSION = "1.0.7"
# Flow Steward extension host contract both the manifest and the descriptor declare.
HOST_CONTRACT_VERSION = "extension_host_v2"
PROVIDER_ID = "intuit_oauth"
CONNECTION_TYPE = "quickbooks_company"
CONNECT_INTENT = "company_connect"
SELECT_COMPANY = "select_company"
CONFIG_MUTATION = "project_connection_config_compare_and_set"


def dump(path: str, obj: Any) -> None:
    p = root / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2) + "\n")


errors = [
    "invalid_payload",
    "invalid_connection",
    "effect_claim_required",
    "test_mode_suppressed",
    "write_disabled",
    "provider_unavailable",
    "invalid_provider_response",
    "response_too_large",
    "network_blocked",
    "timeout",
    "authentication_failed",
    "not_found",
    "conflict",
    "rate_limited",
    "provider_validation",
    "artifact_unavailable",
]
con: dict[str, Any] = {
    "name": "connection_ref",
    "value_type": "connection_ref",
    "required": True,
    "display_name": "QuickBooks company",
}


def field(name: str, typ: str = "json", required: bool = False, **schema: Any) -> dict[str, Any]:
    return {
        "name": name,
        "value_type": typ,
        "required": required,
        "display_name": name.replace("_", " ").title(),
        "schema": {
            "type": {
                "text": "string",
                "integer": "integer",
                "json": "object",
                "boolean": "boolean",
                "artifact_handle": "string",
            }[typ],
            **schema,
        },
    }


actions = []
operations = []
forms = []
effects = []
for name, o in sorted(ops.items()):
    kind = o["kind"]
    write = kind in ["create", "update", "delete"]
    ent = o["entity"]
    inputs = [con.copy()]
    if kind in ["get", "read", "pdf"] and ent not in ["CompanyInfo", "Preferences"]:
        inputs.append(field("entity_id", "text", True, minLength=1, maxLength=128))
    if kind == "search":
        inputs += [
            field("filters", "json", False),
            field("start_position", "integer", False, minimum=1, maximum=1000000000),
            field("max_results", "integer", False, minimum=1, maximum=1000),
            field("order_by", "text", False, maxLength=128),
            field("count", "boolean"),
        ]
    if kind in ["create", "update"]:
        inputs.append(field("data", "json", True))
    if kind == "delete":
        inputs += [
            field("entity_id", "text", True, minLength=1, maxLength=128),
            field("sync_token", "text", True, minLength=1, maxLength=32),
            field("delete_mode", "text", False, enum=["delete", "void"]),
        ]
    if kind == "report":
        inputs.append(field("options", "json"))
    if name == "create_attachable":
        inputs.append(field("artifact_handle", "artifact_handle"))
    outputs = [{"name": "data", "value_type": "json"}]
    if kind == "search":
        outputs += [
            {"name": "next_start_position", "value_type": "integer"},
            {"name": "total_count", "value_type": "integer"},
        ]
    if kind == "pdf":
        outputs = [{"name": "pdf_artifact_handle", "value_type": "artifact_handle"}]
    result_fields = ["result." + f["name"] for f in outputs]
    entity_label = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", ent).lower()
    article = "an" if entity_label[0] in "aeiou" else "a"
    if kind == "pdf":
        title = "Download invoice PDF"
        desc = "Download the invoice identified by its QuickBooks ID as a PDF workflow file. Pass pdf_artifact_handle to a later file step."
    elif kind == "search":
        title = "Search " + entity_label + " records"
        desc = f"Find {entity_label} records in the selected company using structured QuickBooks filters. Returns one bounded page and next_start_position, or total_count when Count only is enabled."
    elif kind == "report":
        title = "Read " + entity_label + " report"
        desc = f"Read the QuickBooks {entity_label} report for the selected company. Set date and report options in JSON; returns the provider's report rows, columns and totals without recalculating them."
    elif kind in {"get", "read"}:
        title = "Read " + entity_label
        desc = (
            f"Read the selected company's {entity_label} settings."
            if ent in {"CompanyInfo", "Preferences"}
            else f"Read one {entity_label} by its QuickBooks ID in the selected company. Returns native QuickBooks fields in data."
        )
    elif kind == "create":
        title = "Create " + entity_label
        desc = f"Create {article} {entity_label} in the selected company using a native QuickBooks JSON object. Include its required provider fields; omit Id and SyncToken. Returns the saved record in data."
        if name == "create_attachable":
            title = "Create attachment or upload a file"
            desc = "Create QuickBooks attachment metadata from Data. With Workflow file handle, upload that file and associate it using the supplied AttachableRef metadata; without a file, create metadata only."
    elif kind == "update":
        title = "Update " + entity_label
        desc = f"Update an existing {entity_label} using its current Id and SyncToken in Data. Omitted fields are preserved by the default sparse update; read the current record before editing it. Returns the updated record in data."
    else:
        title = (
            "Make " + entity_label + " inactive"
            if ent in {"Customer", "Vendor", "Employee", "Item"}
            else "Delete or void " + entity_label
            if ent in {"Invoice", "Payment", "SalesReceipt"}
            else "Delete " + entity_label
        )
        desc = (
            f"Make the {entity_label} inactive using its ID and current SyncToken. Use delete mode; void is not supported for this entity."
            if ent in {"Customer", "Vendor", "Employee", "Item"}
            else f"Delete the {entity_label} using its ID and current SyncToken. "
            + (
                "Choose void to void it instead; deletion is the default. No automatic fallback is used."
                if ent in {"Invoice", "Payment", "SalesReceipt"}
                else "Only delete mode is supported for this entity; void is rejected."
            )
        )
    field_copy = {
        "entity_id": (
            "QuickBooks record ID",
            f"ID of the existing {entity_label}, from a previous search or read in this company.",
            "123",
        ),
        "filters": (
            "Search filters (JSON)",
            "QuickBooks filterable fields as a JSON object, or conditions with field, operator and value. Conditions are joined with AND; provider field support varies by entity.",
            '{"Id":"123"}',
        ),
        "start_position": (
            "First result position",
            "First record to read, counted from 1. Default 1; pass next_start_position from the previous page to continue.",
            "1",
        ),
        "max_results": (
            "Maximum records per page",
            "Records per page, 1–1000. Default 100. A short page can indicate the end of results.",
            "100",
        ),
        "order_by": (
            "Sort field and direction",
            "One QuickBooks sortable field, optionally followed by ASC or DESC. Leave empty for a count query.",
            "Id ASC",
        ),
        "count": (
            "Count only",
            "Return the total matching record count instead of record data. Leave sort order empty when enabled.",
            None,
        ),
        "data": (
            "Data (QuickBooks JSON)",
            "A nonempty native QuickBooks object. "
            + (
                "Include the current Id and SyncToken; sparse defaults to true, so omitted fields are preserved."
                if kind == "update"
                else "Include required fields for this entity. Do not supply Id or SyncToken when creating a record."
            ),
            None,
        ),
        "sync_token": (
            "Current SyncToken",
            "Current numeric version string from the record's SyncToken, not a workflow run ID. Read the record again if QuickBooks reports a conflict.",
            "0",
        ),
        "delete_mode": (
            "Deletion mode",
            "delete is the default. Customer, Vendor, Employee and Item become inactive; void is supported only for Invoice, Payment and SalesReceipt.",
            "delete",
        ),
        "options": (
            "Report options (JSON)",
            "QuickBooks report options; dates use YYYY-MM-DD. Supported options depend on this report. Accounting method accepts Cash or Accrual.",
            None,
        ),
        "artifact_handle": (
            "Workflow file handle",
            "Optional file handle returned by an earlier workflow step. With a file, Data supplies QuickBooks attachment metadata; leave empty for metadata only.",
            None,
        ),
    }
    if name == "get_profit_and_loss":
        field_copy["options"] = (
            *field_copy["options"][:2],
            '{"start_date":"2026-01-01","end_date":"2026-01-31","accounting_method":"Accrual"}',
        )
    for item in inputs:
        if item["name"] in field_copy:
            label, help_text, _ = field_copy[item["name"]]
            item["display_name"] = label
            item["schema"]["description"] = help_text
    if name == "create_attachable":
        help_text = "Attachment metadata using native QuickBooks fields. For upload, include FileName, a supported ContentType (for example application/pdf) and AttachableRef links; omit Id and SyncToken."
        field_copy["data"] = ("Data (QuickBooks JSON)", help_text, None)
        inputs[1]["schema"]["description"] = help_text
    if name == "create_customer":
        field_copy["data"] = (*field_copy["data"][:2], '{"DisplayName":"Example customer Ltd"}')
    if name == "update_customer":
        field_copy["data"] = (
            *field_copy["data"][:2],
            '{"Id":"123","SyncToken":"0","DisplayName":"Updated customer Ltd"}',
        )
    operations.append(
        {
            "operation_id": name,
            "display_name": title,
            "description": desc,
            "operation_kind": "action",
            "workflow_visible": True,
            "connection_type_ids": ["quickbooks_company"],
            "category": "accounting",
            "inputs": inputs,
            "outputs": outputs,
            "result_fields": result_fields,
            "error_codes": errors,
        }
    )
    actions.append(
        {
            "action_id": name,
            "workflow_visible": True,
            "title": title,
            "description": desc,
            "required_scopes": ["extension:invoke"],
            "handler": {"mode": "extension"},
            "parameters": [
                {
                    "name": f["name"],
                    "type": {
                        "connection_ref": "string",
                        "artifact_handle": "string",
                        "text": "string",
                        "json": "object",
                        "integer": "integer",
                        "boolean": "boolean",
                    }[f["value_type"]],
                    "required": f["required"],
                }
                for f in inputs
            ],
            "result_fields": result_fields,
            "error_codes": errors,
            "mutates_platform": False,
        }
    )
    forms.append(
        {
            "operation_id": name,
            "title": title,
            "fields": [
                {
                    "name": f["name"],
                    "widget_type": {
                        "artifact_handle": "text",
                        "text": "text",
                        "json": "json",
                        "integer": "integer",
                        "boolean": "boolean",
                    }[f["value_type"]],
                    "label": f["display_name"],
                    "required": f["required"],
                    "help_text": field_copy[f["name"]][1],
                    **(
                        {"placeholder": field_copy[f["name"]][2]}
                        if field_copy[f["name"]][2] is not None
                        else {}
                    ),
                }
                for f in inputs
                if f["name"] != "connection_ref"
            ],
        }
    )
    if write:
        effects.append(
            {
                "operation_id": name,
                "effect_kind": "accounting_write",
                "channel": "quickbooks",
                "idempotency": "required",
                "test_mode_behavior": "suppress",
            }
        )
# Page actions, not workflow operations. Neither can be the provider's post-connect action:
# the host runs that one before any company can be saved on the new connection.
actions.append(
    {
        "action_id": SELECT_COMPANY,
        "title": "Save company",
        "workflow_visible": False,
        "required_scopes": ["extension:invoke"],
        "handler": {"mode": "extension", "config": {"host_mutations": [CONFIG_MUTATION]}},
        "command_type": "invoke_extension_action",
        "parameters": [
            {"name": "connection_ref", "type": "connection_ref", "required": True},
            {"name": "realm_id", "type": "string", "required": True},
            {"name": "environment", "type": "string", "required": True},
        ],
        "result_fields": ["result.company_name", "result.realm_id", "result.environment"],
        "error_codes": errors,
        "mutates_platform": True,
    }
)
actions.append(
    {
        "action_id": "verify_company",
        "title": "Verify company",
        "workflow_visible": False,
        "required_scopes": ["extension:invoke"],
        "handler": {"mode": "extension"},
        "parameters": [],
        "result_fields": [
            "result.subject",
            "result.verified_display_name",
            "result.safe_metadata",
            "result.health",
        ],
        "mutates_platform": False,
    }
)
dump("contracts/operation_manifest.yaml", {"operations": operations})
dump("contracts/step_ui_manifest.yaml", {"forms": forms})
dump("ui/actions/actions.yaml", {"actions": actions})
config = {
    "type": "object",
    "additionalProperties": False,
    "required": ["realm_id"],
    "properties": {
        "realm_id": {"type": "string", "pattern": "^[0-9]{1,32}$"},
        "environment": {"type": "string", "enum": ["sandbox", "production"], "default": "sandbox"},
        "minor_version": {"type": "integer", "minimum": 75, "maximum": 999, "default": 75},
        "allow_create": {"type": "boolean", "default": True},
        "allow_update": {"type": "boolean", "default": True},
        "allow_delete": {"type": "boolean", "default": True},
        "request_timeout_seconds": {"type": "integer", "minimum": 1, "maximum": 60, "default": 30},
    },
}
dump(
    "contracts/connection_types.yaml",
    {
        "connection_types": [
            {
                "connection_type_id": "quickbooks_company",
                "display_name": "QuickBooks Online company",
                "description": "One explicitly selected company. Connect it, then save its Company ID (realm ID) on the Company page.",
                "auth": {
                    "type": "oauth2",
                    "provider_id": "intuit_oauth",
                    "scopes": {"required": ["com.intuit.quickbooks.accounting"], "optional": []},
                },
                "config_schema": config,
                "secret_schema": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {"access_token": {"type": "string"}},
                },
                "capabilities": list(ops),
            }
        ]
    },
)
provider = {
    "provider_id": PROVIDER_ID,
    "description": "Authorize one QuickBooks Online company using project-owned Intuit application credentials.",
    "display_name": "Intuit QuickBooks Online",
    "setup_page_id": "setup-guide",
    "help_page_id": "setup-guide",
    "flow": {"type": "authorization_code", "pkce": "none"},
    "credential_fields": [
        {
            "field_id": "client_id",
            "value_type": "text",
            "required": True,
            "secret": False,
            "change_policy": "reauthorization_required",
            "label": "Intuit Client ID",
            "help_text": "Client ID from the Intuit app for the selected sandbox or production environment.",
            "validation": {"min_length": 1, "max_length": 512},
        },
        {
            "field_id": "client_secret",
            "value_type": "secret",
            "required": True,
            "secret": True,
            "change_policy": "reauthorization_required",
            "label": "Intuit Client Secret",
            "help_text": "Matching Intuit app client secret; stored and used only by the platform.",
            "validation": {"min_length": 1, "max_length": 4096},
        },
    ],
    "authorization_endpoint": {"url": "https://appcenter.intuit.com/connect/oauth2"},
    "token_endpoint": {
        "url": "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer",
        "client_auth_method": "client_secret_basic",
    },
    "revocation_endpoint": {"url": "https://developer.api.intuit.com/v2/oauth2/tokens/revoke"},
    "callback_id": "oauth_authorization",
    "authorization_intents": [{"intent_id": CONNECT_INTENT, "static_parameters": {}}],
}
v2 = {
    "oauth_providers": [provider],
    "connection_types": "contracts/connection_types.yaml",
    "operation_manifest": "contracts/operation_manifest.yaml",
    "step_ui_manifest": "contracts/step_ui_manifest.yaml",
}
manifest = {
    "manifest_version": 2,
    "extension_id": "flowsteward.quickbooks",
    "kind": "tool_provider",
    "version": VERSION,
    "display_name": "QuickBooks Online",
    "description": "Connect a QuickBooks Online company to Flow Steward for accounting record automation, reporting and document handling. Search and read supported entities such as customers, vendors, accounts, items, invoices, bills, payments and purchase orders, then use the corresponding supported create and update operations to move approved business data into QuickBooks. The release provides 145 workflow operations based on a pinned Intuit tool inventory, implemented through native QuickBooks REST requests.\n\nFinancial reporting includes 12 reports covering areas such as profit and loss, balance sheet, cash flow and aged receivables or payables. Reports accept provider options for dates, accounting method and relevant entity filters, and preserve QuickBooks' own report structure and totals. Download invoice PDFs into Flow Steward storage and upload workflow files as QuickBooks attachments, or create attachment metadata without a file.\n\nUse these building blocks to transfer approved invoices, collect balances for follow-up workflows or assemble periodic accounting reports. Searches expose bounded pages and continuation positions. Updates require the current SyncToken to detect conflicting changes, and connection settings can separately disable creates, updates or deletions. Each operation explicitly selects one authorized company and its sandbox or production environment; available entities and behavior depend on the company's plan, region and permissions.",
    "lifecycle": {"data_schema_version": 1, "data_migrations": []},
    "vendor": {
        "name": "Flow Steward",
        "support_url": "https://github.com/Flow-Steward/ext-finance-quickbooks/issues",
    },
    "listing": {
        "category": "finance",
        "tags": ["quickbooks", "accounting", "intuit"],
        "summary": "Connect QuickBooks Online customers, invoices, bills, payments and accounting records, with financial reports, invoice PDFs and attachments.",
        "setup_summary": "Register an Intuit QuickBooks Online Accounting app, add the Flow Steward callback URL and configure its matching client ID and secret. Connect the company on the Connection page, then save its Company ID and sandbox or production environment on the Company page; QuickBooks confirms access before anything is saved.",
    },
    "features": ["tool", "action"],
    "required_scopes": ["extension:invoke", "artifact:read", "artifact:write"],
    "machine_auth": {
        "service_account_key": "svc_ext_quickbooks",
        "required_scopes": ["extension:invoke", "artifact:read", "artifact:write"],
    },
    "egress": {
        "hosts": [
            "quickbooks.api.intuit.com",
            "sandbox-quickbooks.api.intuit.com",
            "appcenter.intuit.com",
            "oauth.platform.intuit.com",
            "developer.api.intuit.com",
        ]
    },
    "account_scope": {
        "scope_type": "project",
        "description": "Each connection grants access to one company in one project.",
    },
    "entrypoint": {"mode": "subprocess", "command": ["python3", "main.py"], "timeout_seconds": 90},
    "health": {"command": ["python3", "health.py"], "timeout_seconds": 5},
    "ui_manifest": "ui/ui_manifest.yaml",
    "action_manifest": "ui/actions/actions.yaml",
    "python_requirements": [],
    "runtime": {"contract_version": HOST_CONTRACT_VERSION, "extension_contract_v2": v2},
    "callbacks": [
        {
            "callback_id": "oauth_authorization",
            "purpose": "oauth_authorization",
            "methods": ["GET"],
            "connection_scoped": False,
        }
    ],
    "runtime_grants": {"mutations": {CONFIG_MUTATION: {"connection_type_ids": [CONNECTION_TYPE]}}},
    "external_effects": effects,
    "artifact_policies": [
        {
            "operation_id": "get_invoice_pdf",
            "outputs": [
                {
                    "kind": "artifact",
                    "value_type": "artifact_handle",
                    "binding_key": "pdf_artifact_handle",
                    "filename": "invoice.pdf",
                    "content_type": "application/pdf",
                    "max_size_bytes": 20971520,
                    "retention_class": "run_window",
                }
            ],
        },
        {
            "operation_id": "create_attachable",
            "inputs": [
                {
                    "kind": "artifact",
                    "value_type": "artifact_handle",
                    "binding_key": "attachment_input",
                    "from_input": "artifact_handle",
                    "required": False,
                    "max_size_bytes": 104857600,
                }
            ],
        },
    ],
}
dump("extension.yaml", manifest)
dump(
    "extension-descriptor.yaml",
    {
        "schema_version": "extension_descriptor_v1",
        "extension_id": "flowsteward.quickbooks",
        "release_version": VERSION,
        "extension_type": "service_extension",
        "artifacts": {
            "skills": [
                {
                    "skill_id": "quickbooks_accounting_workflows",
                    "ref": "artifacts/skills/quickbooks_accounting_workflows.yaml",
                    "publish": True,
                }
            ]
        },
        "identity": {
            "display_name": "QuickBooks Online",
            "description": manifest["description"],
            "tags": ["quickbooks", "accounting"],
        },
        "vendor": {"vendor_name": "Flow Steward"},
        "listing": {"visibility": "public_reference", "category": "finance"},
        "distribution": {
            "channel": "private_byo",
            "execution_modes": ["local"],
            "allows_self_hosted": True,
            "requires_connected_control_plane": False,
            "import_sources": ["file"],
        },
        # Only the host contract version: OAuth providers, their callback, connection types
        # and operations come from extension.yaml. On install the host validates this file by
        # itself, so a copy of the contract without the callback it names is refused
        # ("OAuth callback 'oauth_authorization' is not declared").
        "runtime": {"contract_version": HOST_CONTRACT_VERSION},
        "lifecycle": manifest["lifecycle"],
    },
)
pages: list[dict[str, Any]] = [
    {
        "page_id": "setup-guide",
        "title": "Setup",
        "description": "Register an Intuit app and save its credentials in this project.",
        "project_scoped": True,
        "components": [
            {
                "component_id": "quickbooks_setup",
                "type": "markdown",
                "title": "Connect your QuickBooks company",
                "body": "1. Register a QuickBooks Online Accounting app at https://developer.intuit.com/.\n2. Add the OAuth Redirect URI shown on this page to the app's redirect URIs, exactly as shown. Production requires public HTTPS.\n3. Save the app's Client ID and Client Secret on this page. Development keys work with sandbox companies, production keys with real books; save a separate configuration for each.\n4. Open **Connection**, press **Connect** and approve access to your company in Intuit.\n5. Open **Company** and save the Company ID of that same company.",
            },
            {
                "component_id": "quickbooks_records",
                "type": "markdown",
                "title": "Working with records",
                "body": "Select the company connection in each workflow step. There is no default company; add one connection per company.\n\nUpdates require Id and SyncToken; stale versions return conflict. Customer, Vendor, Employee and Item deletion makes them inactive. Other deletions and voids are explicit. Test Run suppresses writes.\n\nTokens are managed by Flow Steward. Never paste refresh tokens or client secrets into workflow inputs. This extension uses the public QuickBooks Accounting API; the Claude cloud connector is not required.",
            },
        ],
    },
    {
        "page_id": "connection",
        "title": "Connection",
        "description": "Connect a QuickBooks Online company. Flow Steward keeps the authorization, renews it and never shows it again.",
        "project_scoped": True,
        "components": [
            {
                "component_id": "quickbooks_company_connections",
                "type": "connection_form",
                "title": "QuickBooks Online company",
                "description": "Create one connection per company. Choose that company on Intuit's page.",
                "data": {
                    "oauth_provider_id": PROVIDER_ID,
                    "connection_type": CONNECTION_TYPE,
                    "oauth_intent": CONNECT_INTENT,
                    "test_action": "verify_company",
                },
            },
            {
                "component_id": "quickbooks_connection_next",
                "type": "markdown",
                "title": "After you connect",
                "body": "Open **Company** and save the Company ID of the company you approved. Until then the connection cannot read or change any records, and **Test** reports that the company is missing.",
            },
            {
                "component_id": "quickbooks_connection_help",
                "type": "markdown",
                "title": "If it fails",
                "body": "- **redirect_uri** error on Intuit's page: add the OAuth Redirect URI shown on the **Setup** page to your Intuit app, exactly as shown.\n- **invalid_client**: the Client ID or Client Secret on the **Setup** page is wrong, or belongs to the other environment; copy both again from developer.intuit.com.\n- Authorization withdrawn or expired: press **Reconnect** and approve the same company.",
            },
        ],
    },
    {
        "page_id": "company",
        "title": "Company",
        "description": "Choose which company a connection works with.",
        "project_scoped": True,
        "connection": {"connection_type_ids": [CONNECTION_TYPE]},
        "components": [
            {
                "component_id": "quickbooks_company_choice",
                "type": "form",
                "title": "Company of this connection",
                "description": "QuickBooks confirms that the connection can read this company before it is saved. A saved company cannot be changed; create another connection for another company.",
                "data": {"save_action": SELECT_COMPANY},
                "ui_schema": {
                    "fields": [
                        {
                            "field_id": "realm_id",
                            "path": "realm_id",
                            "label": "Company ID",
                            "widget": "text",
                            "placeholder": "1234567890123456",
                            "description": "Digits only; spaces are ignored. Find it in QuickBooks account and billing settings, or in Intuit's sandbox dashboard. Intuit also calls it realm ID.",
                            "required": True,
                        },
                        {
                            "field_id": "environment",
                            "path": "environment",
                            "label": "Environment",
                            "widget": "select",
                            "options": [
                                {"value": "production", "label": "Production (real books)"},
                                {"value": "sandbox", "label": "Sandbox (test company)"},
                            ],
                            "description": "Must match the keys of the Intuit app used to connect.",
                            "required": True,
                        },
                    ],
                    "actions": {"save_label": "Save company"},
                },
            }
        ],
    },
]
for page in pages:
    dump(f"ui/pages/{page['page_id']}.yaml", page)
dump(
    "ui/ui_manifest.yaml",
    {
        "version": "1",
        "pages": [
            {"ref": f"pages/{page_id}.yaml"}
            for page_id in [*(page["page_id"] for page in pages), "support"]
        ],
    },
)
print(len(ops), "operations")


dump(
    "artifacts/skills/quickbooks_accounting_workflows.yaml",
    {
        "skill_id": "quickbooks_accounting_workflows",
        "version": "1.0.0",
        "display_name": "QuickBooks accounting workflows",
        "description": "Plan company-scoped QuickBooks reports and accounting workflows using the installed extension operations.",
        "enabled": True,
        "category": "finance",
        "instructions": [
            "Discover flowsteward.quickbooks operations and their current input schemas through the platform catalog before building a workflow.",
            "Require an explicit QuickBooks company connection_ref; confirm the company and environment from get_company_info before selecting records.",
            "For financial analysis use get_profit_and_loss, get_balance_sheet, get_cash_flow and aging reports. Preserve provider totals, currency, dates and accounting method in the answer.",
            "Use search operations in bounded pages; follow next_start_position rather than claiming a first page is the complete ledger.",
            "Read an entity before preparing an update or deletion. Keep Id and the observed SyncToken. A conflict requires reviewing the new state; never overwrite it blindly.",
            "Prepare native QBO data with explicit customer, vendor, account, item, currency and tax references. Obtain missing required business facts instead of guessing.",
            "Accounting mutations must run through declared extension operations so the host owns external-effect claims and test suppression. Recording a Payment does not charge a payment card.",
            "Deletion of Customer, Vendor, Employee and Item means inactivation. Select delete or void explicitly for supported transactions; never switch modes after a failure.",
            "Pass document handles from the platform artifact plane; do not supply local filesystem paths, OAuth tokens or arbitrary download URLs.",
            "After a timeout with unknown write outcome, inspect the provider state and retain the original host claim for an authorized retry; do not create a fresh duplicate transaction.",
        ],
        "expected_inputs": [
            {
                "name": "request",
                "type": "paragraph",
                "required": True,
                "description": "The accounting task, company connection, reporting period and any authorized mutation details.",
            }
        ],
        "expected_outputs": [
            {
                "name": "accounting_result",
                "type": "text",
                "required": True,
                "description": "The operation plan or verified provider result with company, period, records and artifact references.",
            }
        ],
        "builder_metadata_jsonb": {
            "purpose": "Use the installed QuickBooks operations accurately in accounting workflows.",
            "use_cases": [
                "financial reports",
                "invoice and bill workflows",
                "accounting record lookup",
            ],
            "anti_use_cases": [
                "QuickBooks Desktop",
                "card payment processing",
                "unapproved accounting changes",
            ],
            "composition_role": "execution",
            "determinism_level": "hybrid",
            "safe_for_auto_use": False,
        },
        "tags": ["quickbooks", "accounting", "workflow"],
    },
)
