# ITSM integration and process automation design

Inventory monitoring and observability, security monitoring and vulnerability
management, CI/CD and release, asset and discovery, identity, ERP and supplier
service management interfaces. Identify the owning systems, process owners,
authorized direction, source of truth per field/status, data classification,
retention, volume, latency, dependencies and recovery requirements. Resolve
edition, deployment, connector entitlement and documented interface support
before selecting an implementation.

For each interface specify a versioned data mapping, type and required field
rules, source identity, event ID, business correlation ID, target record key,
status translation and allowed transitions. Distinguish event receipt,
processing and business completion. Deduplicate transport delivery and
business effects using durable source/event identity and business keys.
Specify idempotent update semantics, ordering/version rules, stale event
handling and conflict resolution. A lost acknowledgement requires status
reconciliation before replaying a potentially committed operation.

For bidirectional flows assign one authority per state transition, preserve
origin and correlation through updates, suppress echoes, limit recurring
transitions and test circular execution involving multiple connected systems.
Define bounded retries, backoff, dead-letter or quarantine handling,
reconciliation, manual recovery and escalation by impact and elapsed time.
Restrict integration identities to minimum approved data and operations.
Record source, target, request and outcome IDs, timestamps, mapping version
and sanitized failure details in auditable records.

Design test cases for duplicate, reordered, delayed and missing messages,
partial commit, downstream outage, stale configuration mapping, unauthorized
operation, rate/capacity limits, replay and routing loop. Define measurable
acceptance criteria, expected state on both sides, recovery owner, alerting
and rollback/disable controls. Test with approved synthetic or non-production
inputs before seeking change authorization. Supply the integration reference
architecture, interface inventory, contract and pattern guidance with
design decisions, test plan and operations handoff. Advisory designs and
generated examples require authorized implementation and qualification;
they supply no production connector or permission.

For monitoring events, establish alert-to-incident correlation, maintenance
suppression, service impact mapping and ownership with incident managers.
For vulnerability findings, retain finding and affected CI identity and
route remediation to the established vulnerability workflow. For release
events, map deployment identity and evidence to approved change records;
automation cannot create authority by setting a status.
