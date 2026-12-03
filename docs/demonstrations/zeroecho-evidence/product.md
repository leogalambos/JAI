# Provider configuration evidence disposition

## Decision for the Evidence Owner

Record qualified support for the scoped statement that the pinned source has BouncyCastle dependency declarations. Keep effective runtime version, provider selection and confinement open. The exact-source observations can guide the next evidence request. A wrong-build record, even if its claimed version agrees with the README, cannot establish behavior for this revision.

The assessment could support a documentation or declaration claim immediately, condition a source-based assertion on precise wording, or refer a runtime assertion. Use qualified support for source and refer the remainder. The authorization and build context for any further collection belong to their owners.

## Claim-to-evidence matrix

| Claim | Exact subject and method | Observed coverage | Disposition |
| --- | --- | --- | --- |
| Docs describe BouncyCastle 1.86 | `README.md`, exact revision, line 11 | The README attributes this version to the library | Supported as documentation |
| The library declares the dependency | `lib/build.gradle` line 47 and `ext/build.gradle` line 42, exact revision | Both API declarations name `bcpkix-jdk18on` and omit a literal version on the selected lines | Supported as declarations. Build-wide resolution remains open. |
| Tests explicitly name 1.86 | `samples/build.gradle` line 43 and `pki-server/build.gradle` line 53, exact revision | Both test scopes contain the literal version | Supported for those source scopes |
| Shared version constraint and source check | Common build conventions, exact revision | A 1.86 constraint is declared and the confinement check is registered for non-library modules | Supported as build configuration. No executed check result was supplied. |
| Runtime version and provider behavior | No attributable resolution or execution record for this build | Synthetic wrong-build receipt rejected | Indeterminate |
| Runtime confinement | No matching deployed dependency record or provider selection evidence | Source check is configured and unexecuted | Indeterminate |

The six exact Git objects were read without evaluating the build or running product code. The different module configurations answer different questions. Runtime resolution can depend on platforms, constraints, transitives, settings and the exact configuration selected at build time.

## Revision and referral

The pinned source and its chosen paths define the assessment scope. The adverse record was deliberately bound to an unrelated build, so it was rejected before any acceptance decision. The owner should obtain the exact artifact and revision, the corresponding selected Gradle configuration and resolved dependency report, and attributable evidence of provider selection for the intended invocation in an approved environment. The independent assessor then checks the identity, method and claim before updating the disposition. A different build requires its own identified evidence record.

[Standalone HTML decision pack](decision-pack.html)
