# Assignment and inputs

## Assignment

Assess an inherited component for local maintenance. Map the system and the evidence gaps, agree review criteria with the operator, commission independent source review, and propose receiving ownership. Keep changes limited to an explicitly selected, isolated finding. The exercise excludes production access, releases and takeover approval.

## Inputs

The inherited-codebase scenario is generated from the `inherited-codebase` entry in [the bundled scenario catalogue](https://raw.githubusercontent.com/leogalambos/JAI/868180906da0977c28b3104db9e7cdeebd6f04dd/.ai/runtime/demo/scenarios.json). Run `$workflow-demo scenario inherited-codebase --to DIRECTORY`, then open `START.md`. The generated input files matched the canonical catalogue byte for byte. The `inputs/` directory contains the handover, build instructions and service map. The [walkthrough](../../examples/inherited-codebase.md) explains what to supply when source and operational records are missing.

The fictional brief describes a booking portal, a receiving engineering lead and an outgoing supplier. Its text inputs establish the exercise roles and the need to confirm support for identity, storage and email. The brief supplies no source checkout, licence verification, dependency locks or observed build output.

The exercise used [the pinned Conflux source](https://github.com/Egothor/conflux/tree/20f89a081141cbc3a1f57de882c946462de9aaa3) as the separate code-review target. Start with its `README.md` and `docs/development.md`. Its Java library, tests and build files supply component evidence. Portal-specific integration and supplier recovery evidence remain outside that source. The operator's later scope decision appears in the [operator interaction](interaction.md).

## Expected output and scope

Deliver a source-located takeover assessment, an ownership proposal and the conditions the receiving team must resolve before acceptance. Keep observed component build evidence separate from portal integration, supplier recovery and release readiness. Record tests that could not be run and the evidence needed to clear each material finding. See the [product](product.md).
