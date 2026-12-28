# From logical operators to physical plans

Use the shared algorithm-selection reference for run generation, hashing, duplicate groups, MapReduce and sketch bounds. Here n and m count input rows, z counts output rows, d distinct keys, K requested ranks and P workers. Unless stated otherwise assume fixed bounded widths, constant key operations, contiguous blocks of B rows, M usable rows with M much larger than B, and one local worker. Charge actual bytes for variable widths, long comparisons and expansion. For each alternative record widths, distributions including largest groups, memory, block size, access pattern and expected and extreme z. Recalculate for each intermediate.

A bag preserves multiplicities. Set operations collapse equal tuples. For counts a and b per key, bag union adds, intersection takes min(a,b), difference takes max(0,a−b). Define NULL equality separately for joins and duplicate removal. Specify collation, tie keys and whether order is observable. A partitioned result has global order only with ordered ranges and ordered concatenation or a final merge.

## Operator choices

The following table assumes sequential inputs. A scan costs one rounded-up block count per input plus output blocks if written. Streaming rows can feed the next operator without intermediate writes. Independent partitions can run in parallel with no exchange if placement already satisfies the operation. Otherwise charge the moved bytes, including replicas. The last partition can dominate elapsed time.

| Logical operation | Output and state | Physical choice and limits |
| --- | --- | --- |
| Scan, parse, serialize, convert | One row per valid record, bounded decoder and record buffer | Stream in byte-linear work for linear codecs. Split only at verified restart points. Charge malformed records separately. |
| Selection or filter | 0 to n, immediate | Test each row, prune proven irrelevant blocks. Push below projection when predicate fields survive. |
| Projection, column selection and reordering | n bag rows, one row of state | Decode needed columns only where framing permits. Preserve duplicate rows and requested field order. |
| Map, validation, normalization | One result per accepted row | Fuse pure transforms, retain reject evidence. Charge actual function cost and preserve error order. |
| FlatMap | Sum of expansion counts | Yield incrementally with backpressure. Bound iteration and output or reject the plan. |
| Concatenation, Union All | n+m | Append in source order or interleave unordered inputs. Linear work with bounded buffers. |
| Ordered merge | n+m | Compare heads with identical comparator. F sorted sources need F buffers and O(log F) work per row. Wait for heads or reliable lower bounds. |
| Distinct union, intersection, difference, deduplication | At most n+m, intersection at most min(n,m), difference at most n | Merge ordered groups with counts in linear work. Unordered inputs need hashing or sorting. A last-wins survivor requires group closure. |
| Cartesian product | nm | Tile one side and replay the other. Parallelize disjoint tile pairs. Reject infeasible output before scheduling. |
| Inner and outer joins | Matching pairs plus unmatched rows on preserved sides | Stream lookups or merge groups. Track matched rows for residual predicates. Unmatched output waits for proof of absence. |
| Semi and anti joins | At most n left rows | Build right membership or merge. Preserve each qualifying left occurrence once. Anti requires absence proof and explicit NULL semantics. |
| Grouping, aggregation, Reduce | d groups, one scalar for a global fold | Ordered input closes groups at key changes. Hash state grows with d and aggregate size. Combine locally only with valid merge laws. |
| Sort | n | Block until input ends unless order is established. Use runs and merge or range exchange and local sorts. |
| Partition and repartition | n without replication | Route by hash or range with bounded destination buffers. Hot keys overload a partition. Push filters before exchange. |
| Top-K, order statistics | min(K,n) or one valid rank | Heap for small K, merge local candidates under total order. Final answer waits for end. Ties included can exceed K. Use selection or external sort for large ranks. |
| Prefix computations | n | Ordered running fold emits immediately. For associative operations scan partitions, scan summaries in order, then apply offsets. Charge a second pass or buffering. |
| Windows | One result per row or per group and window | Sliding frames need retained rows or invertible summaries. Following rows delay output. Exchange boundary rows or partition by group. |
| Sampling | min(K,n) for a reservoir | Replace a uniform slot with probability K/i at row i after filling K. Uniform without replacement, O(n) work and O(K) state. Merge by independent random priorities with tie handling, avoiding equal weighting of unequal partitions. |

For a finite stream, a running count can emit updates immediately but its final value requires an end marker. A group collecting all values can exceed memory even with one key. For exact distinct counts sort and count transitions or hash full identities, including collision checks. For a quantile with permitted rank error εn, a uniform sample of size at least ln(2/δ)/(2ε²) drawn independently with replacement bounds the empirical CDF error by ε with probability at least 1−δ (Dvoretzky–Kiefer–Wolfowitz inequality). Report the empirical quantile with tie intervals, not a value-error guarantee. A mergeable rank sketch needs a documented bound across merges. For a Bloom filter with h independent uniform hashes, b bits and d inserted keys, approximate false-positive probability is (1−exp(−hd/b))^h under independent bit occupancy. Verify positives for exact membership.

## Sorting and placement

Use in-memory comparison sorting for fitting data. A stable sort preserves input order among equals. An unstable sort suits interchangeable ties. For deterministic parallel output attach source positions and carry them through spills. Exploit verified global order directly or merge existing runs. Replacement selection uses a heap, freezing entries below the last emitted key until the next run. Random independent continuous keys can yield roughly twice heap capacity per run on average. Reverse order gives heap-sized runs. Budget the latter.

For fixed-width keys, stable least-significant-digit radix passes cost O(p(n+c)) for p digits and c buckets, with count arrays and typically a second row array. External distribution sorting writes buffered ranges, recursively splitting oversized buckets and concatenating in range order. Charge each read and write per level. Sample quantiles for boundaries, inspect heavy hitters separately, and fall back to merge sorting when splitting stalls. Equal keys may need a secondary tie key for load balancing. Preserve group ownership or reconcile split groups explicitly.

Hash partitioning supports equality and pruning on known keys. Range partitioning supports ordered scans. Adapt boundaries using measured partition sizes before committing output, migrating state consistently. Broadcast a fitting build side of S bytes to P workers at up to (P−1)S additional payload and S per worker before table overhead. Prefer co-location or local combining when cheaper. A shuffle moving fraction f of projected volume V sends fV payload plus framing, retries and replication. Count sends and receives against their actual shared links.

## Joins and grouping

For an equality join the exact bag count is Σ a(k)b(k) over matching keys. The worst case is nm. With uniform independent keys over the same d values expect nm/d. Estimate from joint histograms and heavy hitters, checking correlations and stale statistics. A filter with selectivity s expects sn rows. Multiplying selectivities requires independence. Include unmatched rows, residual checks and output bytes.

A simple nested loop costs O(nm) comparisons and can reread m rows n times. A block nested loop with t outer rows per tile reads n plus ⌈n/t⌉m rows, still testing every pair. An index nested loop costs n probes plus matches and fetches. Batch repeated keys and account for clustered or scattered pages. A fitting hash build gives expected O(n+m+z) work with good hashing, but adversarial collisions can require quadratic comparisons. Grace hash join partitions both sides and rereads them, transferring three input volumes with one successful spill level. Hybrid hashing retains fitting partitions, saving their write and reread. Repartition only with progress. For oversized equal-key groups tile one side and replay the other, or split the hot key across workers with controlled replication. Preserve outer unmatched bookkeeping across tiles.

Sort-merge pays sorting for unordered inputs, then linear scanning plus pair enumeration and group replay. It can reuse order for downstream grouping. Hash aggregation trades order for expected linear updates when all group summaries fit. Spill partitions or sort when they grow. Ordered aggregation keeps one active summary, provided the summary itself is bounded. Use partial sums and counts for means, never an unweighted mean of unequal groups.
