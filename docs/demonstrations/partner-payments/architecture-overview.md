# Architecture overview

**Architecture draft 0.2.0 · Owner approval pending**

## Architecture figures {#architecture-figures}

![Figure 1. Proposed trust and access boundaries.](assets/trust-boundaries.svg)

Figure 1 traces partner and named administrative access through the proposed domains and trust relationships. Read with DM-001–003, TR-001–002 and IF-001–002. Target assurance is pending.

![Figure 2. Proposed credential rotation and defect disposition.](assets/rotation-state.svg)

Figure 2 distinguishes design requirements from observations. SS-003, SM-003 and owner inputs v2, v3 and v5 supply the proposed timing and authority. A separate synthetic lab sampled the normal path, including removal and rejection of the old key. AWS, rollback and target operating behavior remain unverified.

![Figure 3. Current estate, migration and target evidence roadmap.](assets/roadmap.svg)

Figure 3 uses SC-005–006 and RM-001–003. It distinguishes the supplied baseline, planned work and the future operating evidence milestone.

## 2. Scope and approach

This architecture covers **Fictional partner API security architecture; R4, R7, R9 and R12** for the payments provider. It follows the SABSA method: security
requirements are derived from business drivers, expressed as measurable business attributes, and carried through
six layers — from the business's own view down to the components — with each layer answering six questions:
what, why, how, who, where and when. Every element traces upward to a business driver, so nothing is included
without a business reason.

## 3. Basis of this document {#architecture-source-basis}

Of 71 architecture elements, **11** are stated by the payments provider,
**60** are inferred from the material below, and **0** carry the provenance label assumed. These provenance counts are not a count of unresolved decisions, missing evidence or implementation gaps. The [open issues page](assurance.md) indexes those separately.

| Source | Cited by |
| --- | --- |
| Business brief | BA-005 BD-005 CO-005 DM-001 DM-002 DM-003 ET-001 ET-002 ET-003 IF-001 IF-002 ME-005 PV-001 RM-001 RM-002 RM-003 RO-005 SC-005 SG-001 SM-005 SS-005 TR-001 TR-002 component how component what component when component where component who component why conceptual how conceptual what conceptual when conceptual where conceptual who conceptual why contextual how contextual what contextual when contextual where contextual who contextual why logical how logical what logical when logical where logical who logical why physical how physical what physical when physical where physical who physical why service management how service management what service management when service management where service management who service management why |
| Platform baseline | SC-005 SC-006 SM-005 SM-006 SS-005 SS-006 component how component what component when component where component who component why conceptual how conceptual what conceptual when conceptual where conceptual who conceptual why contextual how contextual what contextual when contextual where contextual who contextual why logical how logical what logical when logical where logical who logical why physical how physical what physical when physical where physical who physical why service management how service management what service management when service management where service management who service management why |
| Credential option decision | AD-001 conceptual how conceptual what contextual who logical how service management when service management who |
| Initial owner decisions | AD-001 BA-002 BA-005 CO-005 DM-001 DM-002 DM-003 ET-001 ET-002 ET-003 IF-001 IF-002 ME-005 PV-001 RM-001 RM-002 RM-003 RO-005 SG-001 TR-001 TR-002 component how component what component when component where component who component why conceptual how conceptual what conceptual when conceptual where conceptual who conceptual why contextual how contextual what contextual when contextual where contextual who contextual why logical how logical what logical when logical where logical who logical why physical how physical what physical when physical where physical who physical why service management how service management what service management when service management where service management who service management why |
| Evidence responsibility decision | RM-003 TR-001 TR-002 conceptual how conceptual what contextual who logical how service management when service management who |
| Availability measurement decision | BA-002 conceptual how conceptual what contextual who logical how service management when service management who |
| Rollback trigger decision | AD-001 component how component what component when component where component who component why conceptual how conceptual what conceptual when conceptual where conceptual who conceptual why contextual how contextual what contextual when contextual where contextual who contextual why logical how logical what logical when logical where logical who logical why physical how physical what physical when physical where physical who physical why service management how service management what service management when service management where service management who service management why |
| Telemetry availability response | component how component what component when component where component who component why conceptual how conceptual what conceptual when conceptual where conceptual who conceptual why contextual how contextual what contextual when contextual where contextual who contextual why logical how logical what logical when logical where logical who logical why physical how physical what physical when physical where physical who physical why service management how service management what service management when service management where service management who service management why |
| Public technical context | not cited |
| Requirements | BA-001 BA-002 BA-003 BA-004 BD-001 BD-002 BD-003 BD-004 CO-001 CO-002 CO-003 CO-004 ME-001 ME-002 ME-003 ME-004 PL-001 PL-002 PL-003 PL-004 RO-001 RO-002 RO-003 RO-004 SC-001 SC-002 SC-003 SC-004 SM-001 SM-002 SM-003 SM-004 SO-001 SO-002 SO-003 SO-004 SS-001 SS-002 SS-003 SS-004 ST-001 ST-002 ST-003 ST-004 component how component what component when component where component who component why conceptual how conceptual what conceptual when conceptual where conceptual who conceptual why contextual how contextual what contextual when contextual where contextual who contextual why logical how logical what logical when logical where logical who logical why physical how physical what physical when physical where physical who physical why service management how service management what service management when service management where service management who service management why |

[Product contents](product.md) · [Next chapter](contextual.md)
