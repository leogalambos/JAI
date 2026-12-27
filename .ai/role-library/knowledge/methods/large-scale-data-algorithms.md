# Choose the algorithm before implementation

Use this method for a local utility, service, library, batch job or stream when
the choice materially affects correctness, capacity or latency. In the existing
ADR, design, implementation record or assessment, record the workload, viable
alternatives and rejection reasons, selected invariant, resource envelope,
failure cases, limitations and verification strategy. Submit the decision and
evidence for independent review under the inherited gates.

## Establish the contract

Identify the input snapshot, cardinality, encoded bytes, decoded record and key
widths, distinct counts, duplicate frequency, ordering, skew and largest group.
For streams establish rate, bursts, lateness, retention and whether results are
final, revised or windowed. Specify equality, multiplicity, output order, exactness
or allowed error and expected and worst-case output. A join with frequencies
a(k), b(k) emits Σ a(k)b(k) rows under bag semantics.

Establish usable RAM after runtime and concurrent reservations, temporary disk,
sequential throughput, random access latency, replayability, query frequency,
update rate, recovery objectives and confidentiality. Keep unknowns explicit.
Use conditional bounds and identify measurements that would change the decision.
Choose the simplest feasible alternative. Check both typical and adversarial inputs.

## Compare the costs

Count CPU work, peak live memory, passes, sequential and random transfers,
bytes read and written, peak simultaneous scratch files and write amplification
(total physical writes relative to logical input, with the denominator stated).
Include decoding, allocator overhead, indexes, queues, candidate materialization,
output and retries. Account for overlapping generations before deleting old files.
An output of Z records costs at least Ω(Z) to enumerate, even with a fast filter.

In the single-device external-memory model N, M and B count items in input,
usable memory and a transferred block. Use consistent byte units for fixed-width
data. Assume contiguous blocks, M comfortably above B and comparison sorting.
A scan takes Θ(⌈N/B⌉) transfers. For N > M, balanced external merge sorting
takes Θ((N/B) log base (M/B) of (N/B)) transfers with adequate fan-in.
These bounds omit seek latency, compression, CPU and contention. Measure
actual bytes and elapsed time separately. For variable records bound decoded
sizes and block fragmentation, including records spanning blocks.

- **Direct memory.** Use a simple array, hash table or sort when the full live
  representation fits with headroom. Include table slack and resize peaks.
  A small collection with one lookup may need only a linear scan.
- **One pass.** Transform independent records in order with bounded parsing,
  buffers and a backpressured sink. A fixed-size count or sum needs a proven
  numeric range. Exact top-K records need a K-entry heap with deterministic
  ties, O(n log(K+1)) work and bounded record widths. Top-K keys by total
  frequency also needs counts or an external grouping stage.
- **Multiple scans.** For a replayable snapshot, compute a global statistic
  first and apply it on the next pass. Charge each scan. Spool a non-replayable
  source only with sufficient space. For unbounded streams define finite windows,
  eviction and late-event policy. Exact all-time distinct keys require growing
  state in general. A final global order requires an end boundary.
- **External sort.** Generate sorted runs of at most R records within the
  memory budget. Merge F runs at a time with a heap, one input buffer per
  run and an output buffer. Bound F by memory and file handles. With F ≥ 2
  and r = ⌈n/R⌉ runs, use ⌈log base F of r⌉ merge levels after run generation.
  Each materialized level reads and writes the full volume. Stream the final
  merge to its consumer when possible. Budget O(n log R) comparison work for
  run generation and O(n log F) per merge level. Specify stable tie keys.
- **Merge joins and sets.** Advance sorted inputs by the same comparator.
  Group equal keys, apply null and duplicate semantics, and stream union,
  intersection, difference or deduplication. Retain the specified survivor
  using a stable tie rule. For a many-to-many join, spool oversized groups
  and replay one side in bounded tiles. Charge rereads and all emitted pairs.
- **Partitioned hashing.** Route equal canonical keys to the same partition.
  Bound fan-out and buffers. Build on a fitting side and stream probes,
  checking full keys after hash collisions. Measure the largest partition,
  including table overhead. Repartition distinct keys with a fresh hash if
  progress is possible. One hot key survives every rehash. Isolate it, combine
  partial aggregates or tile its join. Fall back to sort when partitioning
  stalls. A spill and reread costs a write and read beyond the input scan.
- **MapReduce.** Map records to keyed contributions, optionally combine
  mergeable partials, partition by key, shuffle into groups and reduce.
  This can run locally with files. Charge shuffle bytes, sorting and reducer
  state. Combiners must preserve results under arbitrary regrouping and
  omission. Carry sum and count for a mean. Check floating-point order and
  overflow. A single oversized group can overwhelm a reducer.
- **Persistent index.** Compare build plus maintenance plus query costs over
  the expected lifetime with repeated scans. For q queries, prefer an index
  when build + updates + q × lookup < q × scan in comparable units, subject
  to freshness, disk and latency. Include random fetches and result volume.
  Amortized cost divides total work by operations. It does not bound individual
  latency. For example geometric array growth copies O(n) items over n appends
  but one resize may copy Θ(n) and temporarily retain both arrays.
- **Approximation.** Use only under an explicit error contract. A Bloom filter
  can reject absent keys with no false negatives given complete insertion,
  consistent hashing and no unsafe deletion. Verify positives for exact use.
  Size it for expected occupancy and monitor saturation. HyperLogLog estimates
  distinct counts with relative standard error about 1.04/√m for m registers
  under standard hashing assumptions. Count-Min sketches over nonnegative
  updates overestimate frequencies through collisions. Width ⌈e/ε⌉ and depth
  ⌈ln(1/δ)⌉ bound additive error by ε times total weight with probability
  at least 1−δ per fixed query under independent row hashes. Bound counters
  and test error on representative skew.

For graphs, sort edges by source and merge with vertex state for sequential
neighborhood scans. Charge each frontier round, including sorting or joining
destination updates. A sparse frontier may justify indexed adjacency instead.
Handle high-degree vertices in chunks and account for visited state. For
documents, stream tokens with overlap across chunks, deduplicate shingles
externally and avoid retaining an entire collection in memory.

## Document similarity worked example

Find unordered pairs with Jaccard similarity at least 4/5 in a fixed corpus.
Version the tokenizer, Unicode normalization, case policy and shingle width.
For example use consecutive triples of normalized word tokens as a set,
ignoring repeats. Give each document version a unique stable ID. Keep distinct
IDs even for identical text. Emit each pair once in ascending ID order, excluding
self-pairs. Here two empty sets score 1 and one empty set scores 0. Handle
short documents separately and enumerate empty pairs if required.

For small samples exhaustively compare n(n−1)/2 pairs as the oracle.
For sets of sizes a and b and intersection c, J = c/(a+b−c) for nonempty
union. Five versus four shingles with four shared score 4/5. Compare
5c ≥ 4(a+b−c) with checked wide integers. Test thresholds, empty inputs,
duplicates and distinct documents with identical sets.

**Exact external join.** Exclude nonempty pairs with 5 min(a,b) < 4 max(a,b).
Externally sort unique (shingle, ID) postings. Enumerate eligible pairs in
each posting group using bounded tiles, then sort pair records and count
occurrences. Each shared shingle contributes exactly once. Every qualifying
nonempty pair shares a shingle and passes the length bound. Join counts with
document lengths and apply the exact threshold. Preserve full shingle identity
or resolve collisions. A common shingle can produce quadratic work even for
few matches. For posting sizes f, budget up to Σ f(f−1)/2 pair records,
plus sorting, length lookups and output. Compare with tiled exhaustive
comparison when postings are dense.

**Approximate discovery.** For nonempty sets, independent uniform MinHash
permutations give per-row match probability J. With b bands of r independent
rows, the probability of at least one identical band is 1−(1−J^r)^b.
For 20 bands of 5 rows at J = 0.8 this is about 0.99964, still below 1.
At J = 0.5 it is about 0.47. These are ideal per-pair probabilities, not
corpus recall guarantees. Finite hashes, correlations and band collisions
can change behavior. Tune against labeled or exhaustive samples and report
misses and false candidates. Use the exact path when completeness is required.

Compute 100 minima per document, charging up to 100 hash evaluations per
distinct shingle. Emit 20 (band number, band hash, ID) records per nonempty
document and externally sort them. Stream equal-band groups, spooling and
tiling oversized buckets to enumerate all pairs. Never silently cap a bucket.
For bucket sizes g, account for Σ g(g−1)/2 raw candidates. Externally sort
canonical pairs and collapse repeats across bands. For each distinct candidate,
verify original sets by merging sorted shingles if exact scores or threshold
membership are required. Charge up to a+b shingle reads per pair plus lookup
I/O. Batch by document or use bounded caches where measured reuse helps.
Verification removes false positives but cannot restore missed pairs.
Report incomplete work explicitly if resources run out. Record snapshot,
seeds, hash and tokenizer versions, tie rules and output order for replay.

## Production and handoffs

Bound worker count, per-worker buffers and shared queues by bytes. Reserve
memory, disk bandwidth and file descriptors across concurrent jobs. Apply
backpressure and propagate cancellation through blocked producers and consumers.
Test contention, oversized records, stalled sinks, malformed input and arithmetic
limits for offsets, counts and pair products. Verify input integrity and snapshot
consistency across passes. Compare with a small oracle and measure peak memory,
scratch, passes, throughput and output under representative skew.

When recovery matters, isolate private temporary files by job and restrict
access, retention and logging. Protect confidential intermediates like inputs.
Handle short writes and disk exhaustion. Validate completed stages before
publishing, use atomic replacement where supported and distinguish partial
results from completed output. Resume only from compatible verified stages
with replay-safe sinks. Clean up owned files after cancellation or failure
without deleting another job's data. Choose recovery controls by consequence.

Use existing handoffs where needed. Ask the Data Engineer for ingestion,
replay and pipeline constraints, the Data Architect for identity, lineage
and retention, and the Backend Engineer for API, pagination and backpressure
contracts. Consult the Database Reliability Engineer on query plans, index
maintenance and operational impact, the Research Engineer on approximation
experiments and the High Performance Computing Engineer on measured parallel
bottlenecks. Retain algorithm rationale with the engineering decision.
