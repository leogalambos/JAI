# Operator interaction

Reconstructed exercise dialogue. The operator’s decision represents the fictional exercise role.

**Operator** · *exercise brief*

> Rehearse a staged routing change and roll back after two consecutive failed probes. Verify the exact baseline revision after rollback.

**JAI** · *abridged*

> The candidate initially returned all three records, then returned only two on two consecutive probes. The exercise rule calls for rollback. What state should I retain after verification?

**Operator** · *synthetic decision*

> Restore search-v1 and confirm the exact revision and all three records. Hold promotion of search-v2.

**JAI** · *abridged*

> The adapter returned search-v1 and all three expected records. The change pack records both trigger probes and the recovery probe.

[Product and evidence](product.md)
