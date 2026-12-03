# Assignment and inputs

## Assignment

Recommend whether the Product Sponsor should put a title-search increment into an isolated pilot. Compare the same three tasks in the substring baseline and the stem-aware candidate.

## Inputs

| Input | What it supplies |
| --- | --- |
| Pinned Radixor core, synthetic dictionary and 20-record corpus | Provide repeatable input for a Java search slice. Include the known “Service restore checklist” record and a broad set of checklist matches. |
| Three scripted task briefs | Find the known title, refine “checklist” using “restoring”, and recover from no matches for “quartz taxonomy”. These stand in for fictional user research. |
| Local harness and baseline mode | Record query, mode, response code, observed results and monotonic elapsed time. Retain the plain substring lookup as the rollback mode. |

## Expected output and scope

Verify that the known record is first, that refinement reduces the broad result to the intended record and that the empty result gives actionable recovery guidance. Give the Product Sponsor a pilot scope and remaining acceptance conditions. The fixture establishes task behavior without measuring real user experience or production performance. See the [product](product.md).

## Source material

The exercise used the exact [Radixor candidate](https://github.com/leogalambos/Radixor/tree/433f2c24a8dde5cb839d178ffcf1e5e9b32566ff). Start at the pinned README for build instructions.
