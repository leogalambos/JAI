# Supplier assurance and exit dossier

The Supplier Service Owner uses this dossier to decide what additional evidence is needed before onboarding Northwind Service, a fictional supplier of appointment messages. The exercise treats the service as a critical dependency because a messaging disruption could leave appointment recipients uninformed. The owner must confirm the dependency classification and tolerated disruption before contracting.

## Decision options

| Candidate scope | Evidence and consequence |
| --- | --- |
| Continue bounded preparation | Local synthetic records only. Use the successful exit rehearsal to refine evidence requests and draft obligations. Keep supplier connection and operational data transfer held. |
| Proceed after agreed remediation | Attach exact retention and subprocessor evidence, signed contractual obligations, independent security and service-control evidence, and an observed supplier-system exit exercise. Route the reviewed package to the Supplier Service Owner for a separate decision. |
| Defer even synthetic preparation | Stop further preparation if there is no accountable receiving owner, an accepted test boundary is missing or contract/privacy remediation cannot be staffed. Reopen when the corresponding owner supplies the missing prerequisite. |

The primary decision record owns the selected disposition. This dossier specifies its operating conditions and evidence requests.

## Data flow and trust boundaries

The modeled operational path is **ACME appointment system → supplier intake → intended recipient**. The supplier returns delivery status to **ACME service operations**. Requirements for the proposed interface include appointment reference, scheduled slot, recipient routing details and delivery status, subject to the Privacy Owner's approved field list. The local rehearsal used two synthetic record identifiers and states. It sent no appointment message and transferred no patient or other personal data.

| Boundary | Risk to address | Proposed control and required evidence | Receiving owner |
| --- | --- | --- | --- |
| ACME to supplier intake | Over-disclosure, wrong destination or an undeclared processing party | Approve a field-level data map and verify protected transfer, supplier access boundaries, processing locations and the agreed subprocessor list. Reconcile endpoints and processing purposes to the contract. | Privacy Owner and Security Reviewer |
| Supplier to recipient | Wrong recipient, duplicate delivery or service interruption | Verify recipient routing and failure handling in a representative service test. Exercise an agreed manual fallback for undelivered or delayed messages. | Service Level Manager and Business Continuity Manager |
| Supplier delivery status to ACME | Missing, duplicate or untrusted status leads to wrong follow-up | Agree authoritative statuses and correlation rules. Reconcile published events with received and exception records. Test handling of duplicates and missing status before service acceptance. | Supplier Service Owner |
| Supplier exit to ACME receiver | Missing records, unusable format, retained historical access or unverified deletion | Exercise accepted export and restoration in the actual supplier/customer interfaces, then verify account and credential revocation separately from retention and deletion. | Business Continuity Manager and Security Reviewer |

See the companion flow and exit evidence maintained with the decision pack. The modeled operational requirements need scope approval before use with any live interface.

## Due diligence, obligations and monitoring

The response register attributes Q1–Q3 to the fictional Supplier Representative. The supplied questionnaire makes claims about encryption, backups and access reviews. Treat these as statements for follow-up. The fixture establishes no signed contract, accepted performance commitment or executed retention policy.

| Source and coverage | Status at this decision | Proposed obligation and evidence for closure | Accountable receiving role |
| --- | --- | --- | --- |
| Q1, CSV export | Both expected identities and states restored from a complete CSV in the local exercise. The incomplete copy was rejected before commit. | Require a documented supplier export format with stable identities, data dictionary and an agreed export window. Reconcile all in-scope identities and required fields with zero unresolved differences before restoration is accepted. Obtain a dated representative supplier export and buyer-side import trace. | Business Continuity Manager |
| Q2, central account removal | Local account revocation observed. The supplier's identity provider, active sessions, integration credentials and downstream accounts remain unverified. | Require named account and credential inventories and an agreed revocation deadline. For tested ended grants, require zero successful reads after the applicable deadline. Retain the grant change, attempted read and remaining continuity access evidence. | Security Reviewer |
| Q3, monthly report | Proposed cadence stated by the supplier. No report contents, delivery or governance response observed. | Require one report per agreed service month. Include delivery-status completeness, exceptions, incident recurrences, access-review exceptions and remediation owners. Every material exception needs an agreed completion date and a follow-up check. | Vendor Manager |
| Questionnaire, encryption | Supplier assertion. Actual configuration and interfaces remain unverified. | Obtain independent assurance or evidence of applicable protections across intake, storage, onward transfer and retained copies. Check evidence scope against the actual data map. | Security Reviewer |
| Questionnaire, backups | Supplier assertion. Recovery performance remains unverified. | Obtain a representative restoration record and compare elapsed recovery and data loss to agreed service tolerances. The service owner and continuity owner agree tolerances before any reliance on the service. | Business Continuity Manager |
| Questionnaire, access reviews | Supplier assertion. Scope, reviewer and closures remain unverified. | Obtain a completed review covering each relevant operator, service account and onward processor grant. Demonstrate removal or explicit authorized retention of each exception. | Security Reviewer |
| Retention and deletion | No accepted schedule or verified deletion. Local account revocation says nothing about remaining copies. | Agree periods, permitted exceptions, backup treatment, exit obligations and proof of deletion. Review an actual deletion record or documented authorized retention against each in-scope class. | Privacy Owner and Contract Manager |
| Subprocessors and contract | No approved current subprocessor list or executed exit terms. | Record processor scope, location, onward obligations and change notice. Agree rights to obtain data, use a substitute and get supplier assistance through exit. Attach the executed terms to the assurance record before transfer. | Privacy Owner and Contract Manager |

The Service Level Manager compares proposed supplier commitments with obligations to appointment recipients before making any internal service promises. Procurement records contract terms and legal review. The Vendor Manager receives the register after signature and follows evidence and overdue actions at the agreed reporting cadence. Targets here are proposed acceptance conditions. Delivery-status thresholds, incident response times and tolerated disruption remain open pending owner review.

## Exit rehearsal and receiving steps

1. **Freeze the expected scope.** The expected exercise rows are `S01,active` and `S02,closed`. In an operational exit, the Service Owner and Privacy Owner identify the exact data cut, records to restore, legally retained copies and the reconciliation owner.
2. **Verify the export before applying it.** The exercise required `id,state` and exact identity/state equality. With only `S01` supplied, the receiver detected missing `S02` and left its destination uncommitted. Keep the prior destination intact after any unresolved mismatch, request a corrected export and reconcile again.
3. **Prove receiving access.** The full exercise export restored both rows despite reverse row order. The temporary exit account could read both rows before removal. In an operational exit, validate representative content, schemas, volumes and receiving capacity, then sign off reconciliation separately.
4. **Revoke exited grants.** Removing the temporary account in the local model denied its next read. An authorized continuity account still read both rows. An operational rehearsal must observe actual supplier and receiving-system controls, track revoked sessions and service credentials where applicable, and keep only authorized continuity access.
5. **Confirm retention and continuity.** Verify treatment of primary data, backups, logs and downstream copies under the approved retention schedule. Exercise recipient messaging fallback, check service operation and record the responsible owner's acceptance for the replacement process.

The local results support review of the proposed controls and reveal a concrete failure mode if an export omits an identity. They leave supplier-system revocation, actual recovery, protection at scale and verified deletion open. The Supplier Service Owner receives the reviewed dossier, the exact control evidence and remaining owner dispositions before making any onboarding decision.

The [continuation and completion record](completion.md) shows how the missing documentary items were assessed in the synthetic exercise.
