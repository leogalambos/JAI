# Executive summary

The stale checkpoint reopened with 18 of 20 accepted messages and failed the recovery gate. The complete checkpoint restored all 20 accepted messages and passed local reconciliation.

Verified recovery took about 0.253 seconds from observed primary-path unavailability. The newest accepted record was present and the complete copy lost no messages. An isolated storage-restore exercise cannot establish production replication or failover targets.

[Read the delivered decision and operator material](product.md).
