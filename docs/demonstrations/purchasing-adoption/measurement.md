# Adoption measurement notes

The Change Sponsor and Product Analyst use this report to see which evidence can support a wave gate. The exercise ran a local validator with cost-centre entry, self-approval routing and return-status checks. No office system or user was involved.

| Scripted observation window | Buyers correct / attempted | Buyers unaided correct / attempted | Approvers correct / attempted | Approvers unaided correct / attempted | Support |
| --- | ---: | ---: | ---: | ---: | --- |
| Seeded baseline replay | 6/12 | Unknown | 5/8 | Unknown | 0 attempts; 5 planned |
| Initial pilot script | 10/12 | 9/12 | 6/8 | 5/8 | 0 attempts; 5 planned |
| Revised pilot script | 11/12 | 10/12 | 7/8 | 6/8 | 0 attempts; 5 planned |

Each window is one replay with the same task mapping and cohort denominators. Buyers contributed six A1 and six A3 attempts per window. Their combined rate tests the mixed lab set and cannot qualify buyer-only A1 proficiency or the unobserved support cohort. A1 requires a valid cost centre; A2 routes own submissions to another approver; A3 locates the returned state. In the initial approver replay, two scripted actors request self-approval and are scored incorrect. The guard blocks both. In the revised inputs, one such request remains. A successful response for A2 is routing an own request to a different person. The validator keeps a disposable ticket state per attempt, routes to a distinct backup approver, preserves pending status after blocked self-approval and separately exercises approval by a different actor. We did not record human attendance, requests submitted at work, routing errors in live systems or operating times.

For a real pilot, freeze tasks before participation, collect the same baseline and pilot conditions, count started/completed/unaided and record missing participants separately. Agree the window and measurement ownership in advance. Test access with the actual interface, and recheck blocked task paths before inviting the affected cohort.
