# Baseline views and interchange

**Disposition.** The architecture baseline passed installed validation with warnings. JAI generated the application and portfolio viewpoints and exported the full baseline as ArchiMate Open Exchange. The independent reviewer verified the local interchange and source references. The validated model remains the canonical source.

## Baseline and validation

The repository contains two projects, three elements and one active relationship. The Scheduling project owns Booking API v1 and Booking API, both application services. The Portal project owns Portal, an application component. The Serving relation connects Booking API v1 to Portal across the project boundary. The model includes the target Booking API as an element with no Serving relation.

The operator’s assignment preserves the supplied baseline. Candidate imports, changes to the canonical source and the retirement proposal require different work and decisions. The exercise also leaves release authority with the accountable architecture owner. The [assignment](assignment.md) identifies the baseline and the other bundled inputs.

Installed validation reported zero errors and six warnings. The independent reviewer reproduced the same result. The model validated structurally while leaving the following governance and provenance conditions open.

| Warning | Count | Consequence |
| --- | ---: | --- |
| Legacy schema version | 1 | A subsequent save would upgrade the schema. The baseline exercise performed no save. |
| Elements outside persisted governed views | 3 | All three elements lack governed view membership. Generated views sit outside the canonical model. |
| Missing portfolio linkage | 1 | The source contains the cross-project Serving relationship and no portfolio link for it. |
| Stale revision hash | 1 | A generated report can inherit the stale marker. The evidence used exact digests of the unchanged source files. |

## Selected views

The operator selected application and portfolio viewpoints after seeing the validation results. The application lens shows the modeled behavior around the two services and their consumer. The portfolio lens shows the dependency across Scheduling and Portal and the ownership boundary that a portfolio reader would need to investigate. The two selections returned the same two projects, three elements and one relationship on this small baseline. Different concerns did not require additional model content.

The installed repository command produced a view definition, rendered SVG and set manifest for each selection. The reviewer checked that their references resolved and that the manifests linked the correct files. It also compared view-defining facts to the canonical baseline. The generated view definitions carry a heuristic selection status. This verification covers the selected fixture references, while formal viewpoint completeness and architecture approval are still open.

![Booking API v1 serves Portal across the Scheduling and Portal project boundary. The target Booking API has no baseline Serving link.](assets/baseline-dependency.svg)

*Application and portfolio baseline dependency. The editorial diagram combines the identical modeled content returned by both filters. Its visible arrow follows the source Serving relation. It uses repository graph notation.*

The raw generated views used a line ending at the center of the target node. The target rectangle covered its arrowhead. The editorial figure shows the same relationship with its direction visible and leaves the original views intact. The figure represents the verified baseline facts. It omits the generated revision annotation because the baseline’s stored hash is stale.

The absence of a Serving link for the target service reflects the baseline scope. The exercise made no inference about the target service’s runtime use or operational readiness. Readers investigating change or retirement should first obtain an authorized and current model change record.

## Open Exchange verification

The repository exporter produced XML using the portable ArchiMate 3.2 language profile and exchange format 3.1. A separate reviewer validated the supported model and checked the exported file against the bundled Model XSD offline. The reviewer compared its content to the canonical JSON, including element names and types, identity, and the relationship source and target. The XML identifiers were unique.

| Exchange check | Observed result |
| --- | --- |
| Repository identity and version | Preserved. |
| Three element identities, names and types | Preserved. Portal remains an application component. Both Booking APIs remain application services. |
| Serving relation identity, type and direction | Preserved. Booking API v1 serves Portal. |
| Per-object context | Project IDs, ownership and applicable lifecycle, horizon and provenance information survive as properties. |
| Separate project records | Project names, statuses, and project-level structures have no first-class mapping in the checked XML. |
| Views | The canonical baseline contained zero views. The two generated views are separate artifacts and do not appear in the export. |
| Empty baseline fields | This exercise supplies no evidence about round trips for nonempty benefit, artifact, portfolio or exception containers. |

The export documentation inherits the baseline’s stale revision annotation. That annotation does not demonstrate lineage for the exported file. The independent check bound the exact inputs and outputs through local evidence and comparison.

The schema and mapping checks cover the emitted baseline file. An external EA tool can interpret exchange properties or diagrams differently. No import or target-tool round trip was commissioned. A receiving team should retain the canonical JSON and the interchange evidence if it needs repository-specific project information alongside the exchange.

## Open decisions

| Open item | Proposed owner | Evidence needed |
| --- | --- | --- |
| Legacy storage and stale revision metadata | Repository custodian | A separately scoped canonical update and fresh revision evidence, if authorized. |
| Governed view coverage and portfolio link | Architecture and portfolio owners | A decision on required viewpoints and cross-project dependency governance, followed by review of any changed model. |
| Interchange behavior in the receiving tool | EA interchange operator | Import and evaluation against the receiving tool’s supported profile and the baseline mapping. |
| Release | Architecture owner | Acceptance of the exact deliverables and remaining limitations through the applicable authority process. |

The selected views and export answer the local exercise question. The receiving owner can use the [executive summary](summary.md) to identify outstanding work and the [operator interaction](interaction.md) to see how the view scope was set.
