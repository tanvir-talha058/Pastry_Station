# Role matrix

For founder approval. Permissions are attached to these roles as each module is built.

- **full**: everything, in every location
- **scoped**: everything, but only in the cities and hubs assigned to that person
- **own**: only their own records, or records assigned to them
- **view**: read only, in assigned locations
- **request**: may ask, someone else approves
- **—**: no access

| | Super admin | Manager | Customer service | Production | Delivery coordinator | Rider | Finance | Marketing | Customer |
|---|---|---|---|---|---|---|---|---|---|
| Catalogue | full | view | view | view | — | — | view | view | view |
| Orders | full | scoped | scoped | view | view | own | view | — | own |
| Quotations | full | scoped | scoped | view | — | — | view | — | own |
| Payments | full | view | view | — | view | own (COD) | scoped | — | own |
| Refunds | full | request | request | — | — | — | scoped | — | request |
| Production and QC | full | view | view | scoped | view | — | — | — | — |
| Delivery | full | scoped | view | view | scoped | own | view | — | own |
| Complaints | full | scoped | scoped | view | view | — | view | — | own |
| Inventory | full | view | — | scoped | — | — | view | — | — |
| Finance | full | — | — | — | — | — | scoped | — | — |
| CRM and campaigns | full | view | view | — | — | — | — | full | own (consent) |
| Configuration | full | — | — | — | — | — | — | — | — |
| Reports | full | scoped | view | view | view | — | scoped | view (campaigns) | — |
| Capacity override | full | scoped | — | — | — | — | — | — | — |

A **vendor** role sees only the orders sent to its own outlet, and may confirm or cancel them. It has no
other access.

Rules the system enforces:

- **Refunds:** customer service and managers request. Only finance or a super admin approves.
- **Capacity override:** managers and super admins only, for assisted orders. It needs a reason and is recorded in the audit log.
- **Quality check:** nobody can dispatch an order before it passes.
- **Riders** see only deliveries assigned to them, and the contact details needed to make them.
- **Marketing** sees only customers who have consented.
- **Audit log, payments and stock records** cannot be edited or deleted by anyone. Corrections are new entries.
- **All staff** sign in with a password and an authenticator code.
