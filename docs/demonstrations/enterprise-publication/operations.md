# Operations handout: shared scheduling investigation

The fictional decision owner approved the exact source for local drafts and sanitised candidate reuse. The investigation remains a proposal.

**Fictional planning draft · Receiving operations and service owners**

## Scope of the proposed investigation

Compare two isolated synthetic reporting workflows under team-owned scheduling and under shared scheduling and alert routing. Keep job execution and test data separated throughout. The investigation is proposed. The paper does not authorize production changes or use of real data. Continue using the existing service model unless the responsible owners later approve a change.

The decision board is being asked to investigate a narrow control-function boundary. The question is whether a shared scheduler and alert route help the reporting teams operate their jobs while preserving attribution, isolation and recovery. The proposed comparison has no measured performance, approved recovery target or adoption budget. The reporting service owners set relevant expectations before any replay.

## Prepare the comparison

| Role | Preparation | Evidence to retain |
| --- | --- | --- |
| Reporting service owners | Identify a synthetic workflow for each assumed team and describe trigger, expected output, owner and existing recovery steps. | Workflow inventory, baseline execution boundary and acceptance expectations. |
| Shared platform owner | Describe the proposed scheduling and alert dependencies and the point where each team takes over execution. | Boundary and dependency description and an explicit list of capabilities that remain team-owned. |
| Operations lead | Identify receiving roles and deputies for alerts and recovery. | Alert route, escalation record and recovery responsibilities. |
| Data owner | Ensure that synthetic inputs are authorized. Establish data classification and jurisdiction before proposing real-data use. | Classification decision or explicit pending item, plus independent control review where applicable. |
| Finance partner | Agree comparison period and recurring, transition and fallback cost categories. | Equivalent cost boundaries and an assumptions register. |

## Observe the replay

Start with the equivalent team-owned and shared schedules for the same synthetic jobs. Compare the expected trigger, destination and output for each workflow, and record the conditions that make the examples comparable. Note any difference that would affect an attribution claim. The reporting service owner must decide whether the comparison supports the intended service question.

Exercise an unavailable shared scheduler and a missed alert. Check where failure evidence is visible, whether the appropriate team receives the signal and whether the other team's execution stays separate. Use the team-owned recovery route to restore a single workflow. Check whether the recovered job republishes a duplicate output. Capture how any duplicate is detected and who receives the issue. Keep the observations distinct from proposed success criteria and unresolved results.

If there is no trustworthy fallback or the shared control cannot distinguish the receiving roles, stop the shared comparison and bring the gap to the decision owner. Consider separate services with common operating conventions. Where a replay would require real data, defer it until the responsible owners establish the data boundary and applicable requirements.

## Prepare the next decision

Bring the service baseline, dependency and ownership map, replay outcomes, access limitations, recovery evidence and cost comparison to the fictional board checkpoint. The date remains open. Record what the investigation demonstrates for the tested synthetic workflows and which claims still need operating evidence. Retain the possibility of a larger hosting assessment if it addresses material needs that this control-function comparison leaves unresolved.

## Evidence guide for each check

### Schedule and output comparison

Record the starting schedule and expected output before changing the scheduling arrangement. During the comparison, keep the synthetic workflow definition, input and expected destination the same. Identify any difference in the replay sequence or delivery environment that changes what can be inferred. An observation that a job completes successfully supports that particular tested path. It gives no availability estimate and does not show that production workloads can be moved.

### Shared scheduler interruption

Choose the point in the workflow at which to simulate loss of shared scheduling. Record which action the scheduler ordinarily sends to each team and which action is missing during the interruption. Ask the operations lead to identify the receiving role from the evidence available at the time. Retain the result and any unresolved condition. A recovery that depends on the unavailable shared function is a reason to revisit the control boundary before relying on it.

### Missed alert and fallback

Check whether the designated deputy and escalation route can be reached in the test. Identify who would be responsible for the decision to activate team-owned recovery. Use the synthetic comparison to check that one team's fallback can run without acquiring access to the other team's job execution. An alert that reaches the wrong team is an operating boundary issue, even when the report eventually arrives. The comparison should leave enough information for the service owners to tell those outcomes apart.

### Replayed output

Agree how the reporting service owner will distinguish a fresh publication from a duplicate before testing restoration. Record the expected delivery and compare it to the observed result. If a duplicate is detected, capture where it became visible and which owner received the report. If there is no way to distinguish it, preserve the evidence gap. Uncertain detection should stay open at the board checkpoint.

## Handover limits

The existing team-owned arrangement remains the fallback. Verify that the description of team-owned recovery matches the observed synthetic exercise and ensure the relevant owner can find the evidence. Where the exercise exposes an unresolved dependency, state which result is affected and who is accountable for investigating it. Avoid extrapolating the replay to real reporting volume or concurrent demand.

The board can use the handout to distinguish a control boundary worth exploring from one that introduces additional support work without a credible continuity case. The finance comparison needs equivalent cost categories and an explanation of assumptions. A production proposal also requires actual data and jurisdiction decisions, reviewed access boundaries and the relevant operating authorities. Those conditions remain open in the exercise.

If service owners disagree about what the comparison establishes, record the competing interpretations alongside the evidence and identify the observation that would resolve the difference.

[Board decision paper](product.md) · [Executive summary](summary.md)
