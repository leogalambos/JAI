# Assignment and inputs

## Assignment

Give the Data Steward a versioned search-quality dataset and a decision on which slices may be used. Keep published accuracy counters, local Unicode checks and synthetic request observations as separate populations.

## Inputs

| Input | What it supplies |
| --- | --- |
| Pinned Java benchmark CSV | Provides exact-root and evaluated-token counts for Czech, English and German. Calculate percentages from the published denominators without rerunning the benchmark. |
| Eight synthetic observation rows | Supply observation ID, request ID, duration in ms and result count. Include a missing duration and a repeated ID to exercise rejection. |
| Local Unicode dictionary and Java probe | Check three authored examples, one per language, independently of the benchmark and observation populations. |

## Expected output and scope

Produce the data contract, reconciled accepted and rejected rows, quality report and downloadable benchmark view. Hold the operational observation feed when validation finds an incomplete refresh. The preview does not represent live query telemetry. See the [product](product.md).

## Source material

The exercise used the exact [Radixor candidate](https://github.com/leogalambos/Radixor/tree/433f2c24a8dde5cb839d178ffcf1e5e9b32566ff). Start at the pinned README for build instructions.
