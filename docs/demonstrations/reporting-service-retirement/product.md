# Closure pack

The [retirement recommendation](decision.md) is the decision document for the Service Owner. This pack provides the dependency register and handoff procedure. The [acceptance record](acceptance.md) documents the observed rehearsal.

## Dependency register

| Consumer | Initial route | Rehearsed route | Receiving duty |
| --- | --- | --- | --- |
| C1 | Replacement | Replacement | Consumer owner confirms report behavior after change. |
| C2 | Legacy | Replacement, with legacy rollback verified | Consumer owner confirms replacement and downstream exports. Lifecycle Manager records disposition. |

```mermaid
flowchart LR
  subgraph Before
    B1[C1] --> BN[Replacement]
    B2[C2] --> BL[Legacy]
  end
  subgraph After[During the rehearsed stop]
    A1[C1] --> AN[Replacement]
    A2[C2] --> AN
    AL[Legacy listener stopped]
  end
```

Arrows show the destination used by each consumer. The before and during-stop routes come from the HTTP observations in the [acceptance record](acceptance.md). During rollback, C2 briefly used legacy again.

## Records and access

| Item | Disposition and evidence | Owner at the next gate |
| --- | --- | --- |
| R1 operational log | Preserve the archive. The archived copy reconciled against two events in the synthetic legacy log. Record the approved retention period and location before cleanup. | Records Management |
| R2 cache | Preserve pending exact destruction authority. | Records Management and Service Owner |
| C1 and C2 mock grants | Both were assigned to the replacement at the end of the run. C2's legacy assignment was restored during rollback. | Identity and Access Management |
| Legacy support grant | Still present after the rehearsal. Identify the owner, expiry and need for shutdown access. Reconcile final revocation against the approved scope. | Identity and Access Management |

## Switch, rollback and closure

Before the controlled switch, confirm the receiving team, replacement revision, comparable report output and archive receipt. For the switch, redirect C2 and check both consumers. During an authorised temporary stop, observe that the old listener is unavailable and both consumers still receive the expected report from the replacement. If checks fail, restart legacy, restore C2's route and verify C1 and C2 against their respective revisions. Keep the legacy recovery route available until the Service Owner records the disposition.

After a separately approved permanent stop, the operator records service state, the access team reconciles final grants, and the Asset Manager and Architecture Repository Lead update their registers. The Benefits Realisation Manager compares live instance footprint and operating costs before and after the approved change. The lab baseline was two listeners, one during the stop and two after restart.
