# Rehearsal and acceptance

| Check | Observation | Scope |
| --- | --- | --- |
| Initial dependency | C1 returned the replacement revision. C2 returned the legacy revision and blocked the initial retirement gate. | Two known fixture consumers |
| Archive reconciliation | The saved R1 archive matched both events in the synthetic legacy log. The R2 cache file was unchanged after rollback. | Synthetic records |
| Switch and temporary stop | Both consumers returned the replacement revision and values 7 and 11. The old listener refused the connection. | Local loopback HTTP |
| Rollback | The old listener restarted. C1 returned the replacement revision and C2 returned the legacy revision with the same values. | Temporary stop and route restoration |
| Final mock access | C1 and C2 mapped to the replacement. Support remained mapped to legacy. | In-memory register |
| Operational benefit | One fewer active listener during the stop. | Local instance count |

The result supports the bounded rehearsal and the [recommended next action](decision.md). Production access controls, archive obligations, user acceptance and permanent shutdown remain open.

The installed JAI demo command prepared the bundled inputs. The local rehearsal exercised the reversible-preparation path. It did not commit a governed retirement transition. The access check reconciled mock assignments and did not exercise authentication or authorisation enforcement.
