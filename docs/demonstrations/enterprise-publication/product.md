# Reporting consolidation: choose the boundary before moving workloads

The fictional decision owner approved the exact source for local drafts and sanitised candidate reuse. The investigation remains a proposal.

**Fictional decision paper · Local draft · Decision board**

## Decision required

Choose what the reporting teams should investigate before committing to a hosting model. The recommended option is a comparison of shared scheduling and alert routing while each team retains its existing report execution and data access. The investigation would start with a paper design and an isolated replay of synthetic work. This paper seeks agreement on that investigation boundary. It does not authorize a production change, migration, expenditure or processing of real data.

The exercise starts from a draft consolidation proposal. The availability of a common scheduler, compatible operational hours and enough workflow isolation are assumptions to test. If these assumptions fail, the first fallback is to keep separate services and pursue common operating conventions. The fictional board review takes place after the investigation evidence is ready and before any production proposal. The date remains for the decision owner to set.

## Context

The canonical brief compares shared hosting with separate reporting services. The evidence register says that support effort is illustrative and includes no measured performance. For this exercise, assume that two teams maintain recurring internal reports and may duplicate work for job scheduling, alerts and operating documentation. The number of reports, freshness obligations, staffing, contract terms and data classifications are unresolved. Treat the assumed team structure and possible duplication as scenario design, with no prediction of actual savings.

The material distinction is between sharing control functions and combining workloads. A central scheduler and common alert route can be evaluated without moving report execution, storage or access permissions together. The trade-off is the additional dependency that teams would acquire on shared scheduling. The investigation must establish whether loss of the shared function blocks report delivery and whether team-owned recovery remains practical.

The baseline should identify each candidate workflow, its current execution and publication boundary, upstream dependencies, planned refresh, support owner, existing retry behavior and recovery procedure. The finance partner should compare the same cost categories and period across options. Include recurring staffing, shared service ownership and tooling, migration or adoption effort, duplicate running and rollback. Show which figures are measured, quoted or assumed. No cost figure is adopted in this paper.

## Options considered

**A. Keep separate services and align operating conventions.** Standardize the support checklist, incident vocabulary and recovery evidence while preserving each team's current control functions. This avoids a new shared runtime dependency and requires cooperation on operating standards. It offers limited evidence about whether common scheduling could reduce duplicated maintenance. It remains a practical fallback if teams cannot demonstrate isolation or recover without shared orchestration.

**B. Investigate shared scheduling and alert routing with separate execution.** Compare one synthetic workflow per assumed team against the equivalent team-owned schedule. Share the test scheduling and alert functions while preserving the separation of job execution and test data. The investigation could show whether scheduling behavior, failure attribution, alert handoff and recovery are suitable for a shared model. It also exposes an additional failure domain. The experiment is useful only if teams can clearly attribute failures, demonstrate local recovery and measure the operating burden consistently.

**C. Investigate full shared hosting.** Put scheduling, execution and supporting platform operations inside one common hosting boundary. This may offer the broadest opportunity to standardize service support. It also requires the most evidence about access, workload isolation, coordinated migration and simultaneous demand. Choose this for further assessment only if a shared boundary addresses material needs that a scheduling-only approach cannot meet and if the operating case supports the larger change.

## Recommendation and rationale

Choose B as the investigation scope. Compare continuity, accountability, evidence quality, data separation and total operating effort. A offers the lowest immediate shared dependency and a usable fallback. B targets the hypothesized duplication and makes the new failure domain observable before workload migration. C may address wider platform concerns but requires business and technical evidence the draft scenario does not supply.

The service owners should agree what success looks like before any replay. Compare the same job triggers and expected outputs. Check that failures are routed to the correct team, that a team can restore its schedule without crossing another team's execution boundary, and that replay does not publish duplicate outputs. Exercise a shared-scheduler outage, a missed alert and recovery of one team independently. Label these as proposed tests. No failure frequency, completion time or service target has been observed or agreed.

If the proposed comparison passes, bring the evidence to the board to decide whether to develop a production proposal. If the scope cannot be exercised safely or requires access to real data, defer the shared-runtime component and consider A. A result from synthetic replay can establish what happened in the exercise. Applying it to real reporting needs validated service boundaries and operating conditions.

## Risks and mitigations

| Risk | Proposed accountable role | Evidence or response before a production proposal |
| --- | --- | --- |
| Shared schedule failure affects both teams | Shared platform owner | Show the dependency boundary and demonstrate team-owned recovery when the shared scheduler is unavailable. |
| Alerts reach the wrong receiving team | Operations lead | Test failure routing to both teams and retain an escalation route and named deputy. |
| Retry or replay produces duplicate publications | Reporting service owner | Agree an output comparison and demonstrate how duplicate delivery is detected during synthetic replay. |
| Shared control creates unintended access | Data owner | Define both execution boundaries and ask an independent security reviewer to check access and isolation. Confirm privacy and regulatory applicability from the actual data and jurisdiction before any real use. |
| Platform support costs exceed the benefit | Finance partner | Compare equivalent cost periods and categories. State which assumptions could change the decision. |

No risk is accepted by this paper. Any unresolved continuity, authority or isolation condition goes back to the decision owner.

## Decision record

### Authority and status

Proposed fictional investigation. The exercise decision owner approved the exact source for local drafting and sanitised candidate reuse. Investigation and production authority remain separate.

### Decision and fallback

Recommend comparing shared scheduling and alert routing while keeping execution separate. Use common operating conventions with separate services as the fallback. Reserve full shared hosting for a later decision supported by evidence.

### Next review

Review after the scoped evidence is ready and before making a production proposal. The decision owner sets the date. Bring the workflow inventory, boundary and ownership map, replay observations, recovery evidence, unresolved access and regulatory questions, and the cost comparison.

[Operations handout](operations.md) · [Executive summary](summary.md)
