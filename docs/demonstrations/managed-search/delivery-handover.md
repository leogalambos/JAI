# ACME managed search delivery handover

**Status** | **Receiver** | **Entry condition**
---|---|---
Exercise draft | Delivery Lead and ACME Service Owner | The Bid Sponsor selects a delivery option, the Service Owner chooses support coverage and the parties execute the approved statement of work.

## Technical baseline

Provision isolated pilot and production environments. Validate read-only ingestion from the REST catalogue, controlled manual-file drops and support CSV. Carry source identity, revision and access labels into the index. Search queries use the caller's authorised scope. Records with unknown access labels remain quarantined. Keep operational dashboards for source freshness, index changes, query latency, relevance feedback and exception counts. Version connector configuration, metadata mappings and relevance rules with each wave. Source volumes are fictional inputs. Search effectiveness, performance, service levels and all privacy controls require observed verification.

1. Agree catalogue freshness, supported languages, role/permission mapping and a representative query set. Record system-of-record ownership and forbid production activation with missing access policy.
2. Run the six-week pilot on a representative corpus. Record ingest successes, exclusions and duplicate reconciliation by source. Run authorised and denied personas, multilingual relevance queries and a workload test using the agreed targets. Clear the gate with the ACME Service Owner before scheduling production.
3. Rehearse cutover and rollback. Persist a versioned index and pipeline checkpoint. Use reversible alias switching and retain the prior index through the agreed observation period. Restore the prior alias and pause the affected connector on an access defect, failed reconciliation or acceptable-service breach.
4. At each wave sign-off, the receiving owner inspects counts, ACL evidence, incident/on-call contacts, dependency readiness, restore rehearsal and support coverage. Daily work resumes at the stored ingestion cursor only after duplicate and omission checks.
5. Close hypercare after the final source and operational gates. Handover includes source rights, monitoring owners, SLA measurement, known incidents, access key rotation, support roster and exception decisions.

## Responsibilities and evidence

| Responsible role | Work and evidence | Gate or dependency |
|---|---|---|
| ACME data owners | Provide export rights, source access, representative corpus and authoritative permission mapping | Mobilisation and pilot entry |
| Supplier delivery lead | Maintain exact work package, capacity and dependency baseline, with the receiving handoff per wave | Approval to plan a wave and handoff |
| Supplier QA lead | Run and retain ingestion, security, multilingual relevance, load, restore and rollback results | Pilot and each relevant production gate |
| ACME service owner | Agree operational thresholds and select coverage, confirm trained contacts and receive the service | Before binding service levels and production acceptance |
| Bid sponsor and procurement | Decide whether to proceed, record the contract basis and approve any departures | Before any external submission or commercial commitment |
| Supplier support lead | Set the service clock, escalation contacts, monitoring and coverage register, exercise the roster | Before operational service acceptance |
| ACME data protection owner | Confirm access, retention, test-data masking and export/deletion terms | Before data transfer and exit sign-off |

## Scope changes and exit

Assess each materially changed connector, language, volume band, security constraint or support limit against scope, effort, capacity, price and acceptance. Route an exact written change to the named owners before commitments. Keep a rollback owner and cutoff recorded per rollout wave. Agree export format, index artefacts and configurations that may be transferred, deletion verification, and support for transition. Obtain a receiving receipt and deletion evidence before closure.

This packet defines what must be demonstrated at the gates. The observed exercise evidence covers model and document checks. Operating and accepting the service require their own evidence.
