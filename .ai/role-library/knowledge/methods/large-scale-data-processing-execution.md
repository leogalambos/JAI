# Pipeline execution and qualification

## Preserve the record contract

Pin the source snapshot, schema, dialect, encoding, compression and reference-data versions. For CSV and TSV use a stateful parser across buffers. Specify delimiter, quote and escape rules, embedded newlines, headers, trailing empty fields and NULL markers. Distinguish missing, empty and quoted values. Reject invalid encoding and enforce maximum decoded record and expansion sizes. Quarantine malformed or oversized records with protected replay identity and reason, or fail closed where resynchronization is ambiguous. Reconcile accepted and rejected counts.

Split only on verified logical boundaries with known decoder state. A newline inside a quoted field is data. Arbitrary offsets can bisect multibyte characters or compressed frames. Use verified record indexes, independently decodable frames or a sequential reader. For JSON Lines enforce one complete JSON value per line and define duplicate-name and number handling. For binary records check lengths before allocation, byte order, version and truncation. For columnar files verify schema and statistics before row-group pruning and decode only required columns.

Version compatible schema changes and isolate incompatible partitions. Specify decimal scale, overflow, rounding, locale, time zone and ambiguous local timestamps. Use the same canonical equality, collation and deterministic tie comparator in partitioning, sorting, joining and replay. Test nulls, invalid records, boundary splits and extreme widths.

Reserve private scratch by job with input-equivalent protection, access, retention and logging rules. Check free space, short writes and integrity. Publish validated output by atomic replacement where supported, or conditional publication of a versioned manifest after all parts are durable. Keep prior output available through recovery. Resume only from compatible verified checkpoints, clean owned artifacts and reconcile replay against committed output.

## Plan the dataflow

Draw a logical graph such as source → validate → select → project → normalize → group → publish. Annotate each edge with schema, multiplicity, order and error semantics. A physical graph might use a bounded reader → fused vector batches → local partial groups → hash exchange → partition merge → durable commit. Mark exchange as communication, group closure as synchronization, commit as materialization and the result as unordered. Insert an explicit sort if required. Record cardinalities, bytes, buffers and recovery boundaries at every edge.

Push predicates and projections toward the source where NULL, outer-join, error and precision rules permit. Filter early, eliminate unused columns and redundant transformations. Compare join orders using intermediate sizes and skew. Exploit verified partitioning and ordering to remove exchanges and repeated sorts. Fuse compatible operators to avoid intermediate writes. Materialize for reuse or recovery only when savings justify the space and extra transfers.

Measure asynchronous read-ahead and double buffering against contention and memory. Compare vector batches and contiguous columns with row layouts for the actual access pattern. Count allocation, copying and garbage collection. Bound queues by bytes, propagate backpressure and cancellation through blocked producers and consumers, and budget buffers across workers.

For relational sources inspect authorized actual plans and compare native SQL filtering, projection, joins and aggregation with extraction. Check isolation, consistent snapshots, transaction lifetime, source load and replica freshness. Use bounded cursor fetches and bulk loading. Avoid N+1 queries and unnecessary exports. Measure scan and index alternatives including covering, locality, cache, pruning and order. Test HDD seeks, SATA SSD interface saturation, NVMe queue scaling, network contention and object storage request latency and range granularity on the actual deployment.

## Choose an execution mode

A finite sequential stream suits independent transformations and fitting summaries. Pipelined batch overlaps stages until a blocking boundary. Micro-batches trade scheduling and commit overhead against freshness. Continuous processing needs sustainable service under bursts, explicit state bounds and a policy for stalled inputs.

A single process can map, partition, sort and reduce through local files without cluster scheduling. Distributed MapReduce shuffles keyed contributions and sorts or groups them before reduce. A general dataflow DAG can branch, reuse partitions and pipeline across stages. Compare local capacity and recovery time with distribution overhead, including network, replication, coordination and stragglers. Scale out when measured parallel gains or capacity requirements justify those costs.

Combine only when regrouping is associative under the actual representation. Require commutativity when operand order can change. Preserve ordered partitions for associative noncommutative operations. Use a valid identity for empty partitions. For order-dependent folds preserve the sequence or prove an equivalent summary. Floating-point addition can change with reduction order. Specify tolerance or use a reproducible reduction tree and arithmetic environment, or exact bounded arithmetic with checked overflow.

### E. Continuous processing

Fictional workload with 1,000 known keys, one-minute tumbling event-time windows, two minutes of allowed lateness and a guaranteed maximum three-minute lead of accepted timestamps over the watermark. With at most five live windows per key including boundary cases and 32 bytes per checked count and metadata entry, reserve 160,000 bytes for entries plus table, queue and checkpoint overhead. Enforce the lead bound and a maximum event count per window. If watermarks stall, throttle or isolate future events. Processing time measures arrival or execution and can assign different windows on replay.

Emit provisional revisions if requested. Finalize and evict when the watermark reaches window end plus lateness. Route later arrivals to audited correction or rejection according to contract. An exact all-time distinct count over an unrestricted key domain can require ever-growing membership state. Moving it to disk still requires capacity planning. A finite window or approximate sketch changes the question and needs agreement.

Checkpoint offsets, watermarks, state and pending output consistently. At-most-once can lose events, at-least-once can repeat them. For exactly-once effects coordinate source progress with transactional sink commits or prove durable idempotency using stable identities and revision ordering across the full replay horizon. Test crash before and after commit, duplicate delivery, stalled partitions and late corrections. A checkpoint alone cannot guarantee sink effects.

## Qualify alternatives

Compare native SQL, embedded analytical engines, custom streams, operating-system sorting utilities, columnar and vectorized engines, Apache Hadoop and MapReduce, Apache Spark, Apache Flink and other stream frameworks where relevant. Check utility collation and record framing, engine spill and snapshot support, and framework state, recovery and sink behavior. For material product claims verify authoritative documentation for the exact version and configuration. Separate documented support from observed behavior.

Hold snapshot, resource limits, semantics, output ordering, failure policy and correctness criteria constant. Independently validate against a small exhaustive reference and full-scale reconciliation of counts, multiplicities, control totals and key-level invariants. Test synthetic inputs when real data is unavailable or unauthorized. Record seeds, generator and implementation revisions, configuration, hardware and concurrency.

Vary uniform, sorted, reverse and partially sorted inputs, duplicates, heavy hitters, adversarial skew, narrow and wide records, selectivity and join multiplicity. Cross the configured memory limit. Separate cold and warm cache runs and document cache preparation. Repeat trials and report variability, latency, throughput, CPU utilization, peak resident memory, scratch, network, passes and physical read and write bytes per logical input byte. Compare counters with the model and investigate regime changes. Keep timing thresholds out of deterministic catalogue checks.
