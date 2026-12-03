# Data and trust flow

The Privacy Owner and Security Architect use the proposed flow to scope minimisation, recipient validation, supplier oversight and retention. The service sends an appointment event across the supplier boundary. The supplier messages the intended recipient and returns delivery status. Retention, processing locations and subprocessors are unresolved.

```mermaid
flowchart LR
   A["ACME appointment system"] -->|"Proposed appointment event"| B["Supplier messaging service"]
   B -->|"Proposed appointment notification"| C["Intended recipient"]
   B -->|"Proposed delivery status"| A
```

This diagram describes the candidate operating flow. The exercise sent no messages.

## Local exit path observed

```mermaid
flowchart LR
   A["Two synthetic records"] --> B["Portable CSV"]
   B --> C{"Both IDs and states reconcile?"}
   C -->|"One record missing"| D["Reject before commit"]
   C -->|"Both match"| E["Commit receiver copy"]
   E --> F["Remove exit-reader grant"]
   F --> G["Old reader denied"]
   F --> H["Continuity reader retains both records"]
```

The measured units are record counts and access outcomes. The paths in this figure were exercised with a local receiver and an in-process grant list. It supports repeatable test design for a future approved evaluation. See the [rehearsal and receiving checklist](exit-rehearsal.md).
