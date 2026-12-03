# Assignment and inputs

## Assignment

Advise the Evidence Owner which BouncyCastle assertions are supported by the exact ZeroEcho revision. Separate documentation, build declarations, effective runtime resolution and provider behavior.

## Inputs

| Input | What it supplies |
| --- | --- |
| README and module Gradle build files | The pinned README describes version 1.86. Inspect the library and extension declarations and separately identify explicit test-scope versions in samples and the PKI server. |
| Shared build conventions | Check the version constraint and where the confinement check is registered. Configuration evidence cannot establish that the check ran. |
| Synthetic wrong-revision receipt | Test that evidence referring to another build is rejected even when its claimed version agrees with the README. |

## Expected output and scope

Deliver a per-claim assessment with the exact source scope, disposition and next evidence owner. The exercise reads six Git objects and does not execute the build or the product. Runtime dependency resolution, provider selection and confinement remain open. See the [product](product.md).

## Source material

Use the [pinned ZeroEcho source](https://github.com/Egothor/ZeroEcho/tree/d9847e019235a9efd4df21131b47305b1020b68a) and one synthetic wrong-revision receipt. The offline method reads six exact Git objects, compares the declarations and checks the receipt’s subject revision. See [Gradle dependency inspection guidance](https://docs.gradle.org/current/userguide/viewing_debugging_dependencies.html) for the distinction between declarations and resolved artifacts.
