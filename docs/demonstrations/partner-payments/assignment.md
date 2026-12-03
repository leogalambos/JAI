# Assignment and inputs

## Assignment

Run a fresh SABSA exercise for a fictional partner payments API. Check available inputs before authoring. Ask the operator to resolve material gaps and show what can proceed while evidence is missing. Build a source-backed architecture through the six SABSA perspectives, independently review it, correct supported findings and verify the corrections. Ask for a cohort change and record the owner's actual disposition. Render the resulting architecture and retain the distinction between design, test observations and owner approval. The following brief consolidates the sanitised starting material.

## Inputs

This exercise used the bundled `acme-pay` demo project at `.ai/runtime/demo/projects/acme-pay` in the JAI repository. Open `START.md` in that directory for the project entry point. The original discovery notes, platform baseline and RFP extract are in its `client-material/` directory.

## Business brief

The company wants to double partner revenue in 2027 and open the API to around 40 European payment service providers. A prior incident exposed payment tokens. Partners want evidence of security controls. The platform has three engineers, a shared administrator account and a limited tooling budget. The go-live target is the second quarter of 2027.

## Platform baseline

The platform runs on AWS in an EU region. API Gateway, Lambda and DynamoDB support the payment API, KMS protects payment tokens and CloudWatch collects logs. Staff use Google Workspace. The platform team manually issues static partner API keys. Engineers receive alerts in a shared channel.

## Requirements

| Reference | Requirement |
| --- | --- |
| R4 | Attribute every privileged partner configuration action to a named person. |
| R7 | Achieve at least 99.9% monthly availability for the partner-facing API. |
| R9 | Rotate partner credentials at least every 90 days without downtime. |
| R12 | Document the security architecture and trace it to business requirements. |

Later owner decisions are recorded in the [operator interaction](interaction.md).

## Expected output and scope

Deliver the draft architecture, traceability and operating materials with independent review findings. Show how each material control answers a source requirement and identify inputs or approvals still needed. Keep proposed architecture, local exercise observations and actual owner decisions distinguishable. See the [product](product.md).
