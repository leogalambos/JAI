# Assignment and inputs

## Assignment

Give the receiving operator a service acceptance pack. Show that a disposable title-search service reports health, detects loss of its active corpus and restores an exact backup.

## Inputs

| Input | What it supplies |
| --- | --- |
| Pinned Radixor core, local Java service and versioned dictionary | Define the search runtime and its health, search and read-only inventory interfaces. The service listens only on loopback. |
| Twenty-record synthetic corpus and staged backup | Provide the expected record IDs and contents. Compare both endpoints and corpus bytes after restoring the backup. |
| Receiving brief and proposed objectives | Use 99% successful scheduled health checks over a seven-day pilot and a 45-minute lab restore target as proposed exercise conditions. |

## Expected output and scope

Run the healthy, missing-corpus and restored states. Require HTTP 200, HTTP 503 and HTTP 200 respectively, plus exact reconciliation of all 20 restored records. Wider transfer requires persistent backup, alert delivery and a separate receiving drill. See the [product](product.md).

## Source material

The exercise used the exact [Radixor candidate](https://github.com/leogalambos/Radixor/tree/433f2c24a8dde5cb839d178ffcf1e5e9b32566ff). Start at the pinned README for build instructions.
