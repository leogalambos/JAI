# Assignment and inputs

## Assignment

Advise the integrated release coordinator whether the pinned Bridge can ship with the proposed Radixor core. Test the exact artifact pairs against the same Lucene consumer, including an incomplete package and the rollback.

## Inputs

| Input | What it supplies |
| --- | --- |
| Pinned Bridge source and version catalogue | Identify its declared Radixor 1.0.0 dependency and Lucene 10.4.0 consumer environment. |
| Pinned Radixor source and published baseline artifact | Provide a locally compiled candidate and the known recovery pair. Record exact artifact identities and use one selected core per process. |
| Synthetic dictionary and token contract | Use a small local dictionary and the query “running houses”. The expected tokens are “run, house”. |

## Expected output and scope

Compare baseline, proposed core, missing core and restored baseline in fresh processes. Deliver a compatibility decision, version manifest, release order and rollback criteria. A local consumer probe does not qualify production release. See the [product](product.md).

## Source material

The exercise used the exact [Radixor candidate](https://github.com/leogalambos/Radixor/tree/433f2c24a8dde5cb839d178ffcf1e5e9b32566ff) and [Bridge candidate](https://github.com/leogalambos/Radixor-Bridge/tree/0e038c2258203f1e57a5b46efa34ef5c0bf07e9b). Start at the pinned README for build instructions.
