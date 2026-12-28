# Resource modelling and synthetic comparisons

## Declare the workload

For each stage record n rows, average and peak decoded widths w and wmax in bytes per row, logical L = nw bytes and compression ratio c = logical/physical, giving V = L/c physical bytes. Include headers, padding, indexes and framing separately. For selectivity s, output z = sn rows with its own width and compression. Use pair counts for joins. Record key distribution, ordering, locality and access pattern. Budget working memory M bytes after concurrent reservations, effective transfer block B bytes, buffer counts, live decoded objects, allocation peaks and spill space. Use separate sizes for every intermediate.

Time complexity counts work as inputs grow. Space complexity counts peak live state, including auxiliary storage separately from inputs and outputs. Best and worst cases bound individual instances. Average case requires an input distribution. Expected randomized cost may instead average over seeds for a fixed input. Amortized cost spreads work across a sequence. A deterministic algorithm fixes choices for the same input and environment. For randomization distinguish always-correct methods with variable cost from methods with a probability of error. Record seeds and adversarial assumptions.

A RAM model charges unit operations on fixed-size words. The external-memory model counts transfers between memory and storage. Cache-aware designs tune to M and B. Cache-oblivious recursion avoids explicit tuning, with bounds conditional on the cache model, replacement policy and any tall-cache assumption such as M ≥ B² in words. Validate real cache misses and memory traffic. Asymptotic bounds omit constants, contention and decoding.

For N contiguous fixed-size items, M and B now in items, one scan takes ⌈N/B⌉ transfers. In the standard single-disk comparison model with indivisible items, N ≥ B, M/B sufficiently large and balanced merges with fan-in proportional to M/B, worst-case sorting takes

`Θ((N/B) · max(1, log_(M/B)(N/B)))` transfers.

Run generation costs one read and write. Each merge level reduces run count by the fan-in and transfers the volume again. The comparison sorting lower bound in this model matches the order (Aggarwal and Vitter, 1988, DOI 10.1145/48529.48535). Small inputs need rounding. Restricted key domains, existing order, limited file handles, record fragmentation and physical seeks can change the applicable model.

## Time and throughput

For a fixed workload use these service demands in seconds.

- Sequential storage takes R/r + W/wr for physical read and write bytes R and W sharing a serial device at effective rates r and wr bytes/s. Use measured mixed service rates for contention. Separate independent devices.
- Random access with j cache misses, latency l seconds, effective queue depth q and sustained rate i operations/s takes at least max(jl/q, j/i) under those service limits. Include dependent probes and transfer bytes. Avoid counting transfer time twice when latency includes it.
- CPU demand C in core-seconds sums rows times seconds/row and bytes times seconds/byte for disjoint work including format conversion. Divide by effective parallelism p. Include scheduling, coordination, garbage collection and serialization. Memory traffic A bytes costs A/u at bandwidth u bytes/s. Network traffic H bytes costs H/v at usable link rate v bytes/s plus dependent message latencies. Check each contested link and busiest worker. Communication complexity counts messages and transmitted bits under a specified placement and protocol.
- For work T1 and critical path span T∞ in compatible time units, p processors need at least max(T1/p,T∞). Fixed workload speedup under Amdahl's ideal assumptions is 1/(a+(1−a)/p) for serial fraction a. Gustafson's scaled speedup p−a(p−1) uses serial fraction a of parallel elapsed time with growing parallel work. Neither accounts automatically for skew or saturation.

Aggregate all demands per shared resource before taking the maximum. With hard capacity ceilings this gives a resource lower bound, also constrained by the dependency path. For steady input, maximum sustainable rows/s is bounded by the minimum capacity divided by demand per input row across resources. Multiply by z/n for output rows/s when n is positive. For expected time use representative service rates, stage dependencies and justified overlap. Sum dependent stages, model concurrent service within each, and include pipeline fill, drain, barriers and retries. For adverse estimates vary skew, contention, compression, spill levels and recovery. Report actual elapsed time separately with measurement conditions.

Report reads, writes, passes, peak simultaneous memory and scratch including retained generations, input and output rates, time range, bottleneck, confidence, sensitivity and missing measurements. Label user values, assumptions, proofs, estimates, observations and gaps. Leave missing rates symbolic. Reconcile residuals against counters before extrapolating across cache, memory, storage, network or algorithm changes.

## Fictional examples

All figures below are synthetic model inputs and calculations. Assume one worker, bounded fixed-width records, uncompressed sequential files, 1 MiB blocks, no retries and no contention beyond the stated device. Include extra costs when assumptions change.

### A. External sorting

Sort 256 GiB of uniformly distributed 64-byte rows with 4 GiB effective run capacity after overhead. The 64 initial runs become 4 and then 1 at fan-in 16. Reserve 16 input buffers, output buffering, heap and handles separately. Each of three phases reads 256 GiB and writes 256 GiB. Total logical I/O is 1536 GiB (6 times input), split equally between reads and writes. With whole generations retained until validation, peak scratch is 512 GiB during the first merge. The final destination is separate. Reserve additional space for metadata and recovery.

At synthetic shared read/write service of 2 GiB/s the storage demand is 768 s. If CPU and memory service fit under that demand in each phase and overlap fully, expect about 768 s plus startup and barriers. At 1 GiB/s expect 1536 s on the same assumptions. Input and output rates at 768 s are each 1/3 GiB/s. A streaming consumer accepting final order with backpressure and compatible restart can eliminate the last write, leaving 1280 GiB and 640 s at 2 GiB/s before consumer cost. Scratch still peaks at 512 GiB. Check actual run sizes, mixed bandwidth and comparator cost before relying on this low-confidence scenario.

### B. Large relational join

Join two 8 GiB tables of 128-byte rows on a non-null key. Each has 2^26 rows. With one row per key on each side, output is 2^26 pairs or 16 GiB at 256 bytes per pair. Assume 1 GiB effective run capacity, 16-way merge and hash build payload capacity of 1 GiB after overhead. Compare input traffic before the common output write.

- An existing index permits 2^26 probes after an 8 GiB outer scan. If every probe misses on one data page, charge 2^26 random reads plus index traversal. Clustering, covering and repeated keys may make this attractive.
- Sort both sides into eight runs each, then merge directly into the join. The two run generations and final reads transfer 48 GiB with 16 GiB scratch. Reserve both sets of merge buffers. Existing compatible order can cut traffic to 16 GiB.
- Grace hashing into 32 balanced partitions gives 256 MiB per side per partition. Partition and reread costs 48 GiB with 16 GiB scratch. Choose this for unordered output if the largest build fits. A second spill adds twice the affected volume.

If a hot key occurs 2^20 times on both sides, it alone yields 2^40 pairs or 256 TiB. Rehashing cannot divide that key. Tile and replay oversized groups, including reread costs. Reject the plan if output or recovery capacity fails. Ask whether a different result such as a count is acceptable before changing semantics.

### C. Fused transformations

Read 100 decimal GB (including a partial final block in the logical volume) of uniform 100-byte delimited records. Validate every record, filter to 10%, project to 20 bytes, normalize without changing width and aggregate into fitting fixed-size summaries. Separate materialized stages write 10, 2 and 2 GB and reread each, for 128 GB before common output. Fusion reads 100 GB, keeping bounded decoder buffers and group state. Both preserve reject counts, predicate order, duplicate treatment and arithmetic order. Keep an intermediate when reuse or restart savings justify the extra 28 GB. A growing group table requires a separate spill model.

### D. Sequential versus indexed access

Use 1,000,000 pages of 4 KiB with 32 rows each and a resident 64 MiB index. Assume a cold table scan at 100,000 pages/s, giving 10 s. For an unordered lookup assume 0.1 s index work, 20% data-page hits and effective 1 ms per distinct missed page at queue depth one. Assume one fetch per distinct page and constant index cost and hit fraction over the compared range. With D distinct pages the lookup costs 0.1 + 0.0008D seconds. Crossover is 12,375 pages. At 1,000 pages expect 0.9 s and at 100,000 pages expect 80.1 s. For independent uniform row locations, k draws touch about 1,000,000 × (1−(1−1/1,000,000)^k) pages in expectation. Clustering can approach ⌈k/32⌉ aligned pages. Recompute for cache changes, maintenance, construction amortization, covering, pruning and required ordering.
