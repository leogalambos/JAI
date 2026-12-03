# Assignment and inputs

## Assignment

Validate the canonical fixture, ask which viewpoints to generate and export the complete baseline for independent identifier and relationship checks. Preserve the original repository model. Candidate imports, retirement and model changes are outside the exercise.

## Inputs

The exercise used the [bundled architecture-repository-lab project](https://github.com/leogalambos/JAI/tree/868180906da0977c28b3104db9e7cdeebd6f04dd/.ai/runtime/demo/projects/architecture-repository-lab). Open `START.md` and then `inputs/repository.json`. Prepare the baseline with `$workflow-demo project architecture-repository-lab --to DIRECTORY`. The prepared files matched the bundled project. The fixture includes a separate candidate import and change records, which were outside the selected baseline work.

Scheduling owns two application services. The Portal project owns the Portal component. The baseline records an active Serving relationship from Booking API v1 to Portal. The target Booking API has no Serving relationship in that baseline. The [architecture repository walkthrough](../../examples/architecture-repository.md) covers the broader process. The [operator interaction](interaction.md) records which viewpoints were chosen here.

## Expected output and scope

Deliver the application and portfolio viewpoints chosen by the operator, the full baseline exchange and the independent reconciliation. Compare element identities, relationship identities and endpoints against the canonical fixture. Record baseline warnings, the limits of exchanged project data and any target-tool checks that remain open. See the [product](product.md).
