# Decision context

This is a fictional commissioning input for the exercise.

- **Decision owner** Exercise change manager
- **Decision** Decide whether to continue the staged change or roll back the local exercise.
- **Options to assess** Continue observation, hold traffic at its current stage, or roll back according to the agreed policy.
- **Constraints** Use the local disposable adapter and exact lab revisions. Two consecutive failed probes trigger the supplied rollback rule. Mark probe order and distinguish command success from verified service recovery.
- **Starting evidence** policy.json, probes.csv, routing.csv and rollback-plan.md

## Evidence of a usable result

Identify the triggering observations and revision, the person responsible, and the health and routing observations needed after rollback or promotion.

Assess the options before recommending a disposition. Keep exercise assumptions,
observations and approval decisions distinguishable in the record.
