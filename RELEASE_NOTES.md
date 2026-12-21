# QuickBooks Online 1.0.7

- The extension installs again. 1.0.6 was refused with "Descriptor validation failed": its descriptor repeated the OAuth provider without the callback the provider uses. The descriptor now takes the OAuth contract from the extension manifest.
- New **Connection** page: connect a QuickBooks company with the **Connect** button and check it with **Test**.
- New **Company** page: save the Company ID and the sandbox or production environment of a connected company. QuickBooks confirms access before anything is saved, and a saved company cannot be changed.
- Operations accept connections created by Flow Steward. Earlier versions refused them as an unknown connection configuration.
- Regression tests cover the descriptor, the connection pages and the company selection.

Workflow operations and their inputs are unchanged.

# QuickBooks Online 1.0.6

- Update development PyYAML to 6.0.5.

# QuickBooks Online 1.0.5

- Update development PyYAML to 6.0.4.

# QuickBooks Online 1.0.4

- Added a Support tab with links for reporting a problem, asking a question or requesting a feature in this extension's GitHub repository, and what to include in a report.
- Added the issue tracker as the extension's support link.

# QuickBooks Online 1.0.3

Clarify workflow action titles, operation-specific field help and examples. Add a practical workflow action guide. Existing operation contracts and runtime behavior are unchanged.

# QuickBooks Online 1.0.2

- Added automatic shared CI for pull requests and pushes to main, with tests and source-based release packaging.
- Added tag and manual release callers pinned to the shared extension tooling, using this file for the release notes.

## 1.0.1

Clarified the catalog description, supported accounting operations, reports, document handling and company connection setup.

Connect a QuickBooks Online company to Flow Steward for accounting record automation, reporting and document handling. Search and read supported entities such as customers, vendors, accounts, items, invoices, bills, payments and purchase orders, then use the corresponding supported create and update operations to move approved business data into QuickBooks. The release provides 145 workflow operations based on a pinned Intuit tool inventory, implemented through native QuickBooks REST requests.

Financial reporting includes 12 reports covering areas such as profit and loss, balance sheet, cash flow and aged receivables or payables. Reports accept provider options for dates, accounting method and relevant entity filters, and preserve QuickBooks' own report structure and totals. Download invoice PDFs into Flow Steward storage and upload workflow files as QuickBooks attachments, or create attachment metadata without a file.

Use these building blocks to transfer approved invoices, collect balances for follow-up workflows or assemble periodic accounting reports. Searches expose bounded pages and continuation positions. Updates require the current SyncToken to detect conflicting changes, and connection settings can separately disable creates, updates or deletions. Each operation explicitly selects one authorized company and its sandbox or production environment; available entities and behavior depend on the company's plan, region and permissions.

Register an Intuit QuickBooks Online Accounting app, add the Flow Steward callback URL and configure its matching client ID and secret. Create a company connection with the explicit realm ID and sandbox or production environment, authorize that same company and verify the connection.
