# Assignment and inputs

## Assignment

Use ordinary JAI research to compare three representations for invoice amounts. Obtain agreement on exactness and timing before collecting data, seal the experiment plan, and have a separate analyst assess the measured results. Reach a disposition with the operator while retaining the application default.

## Inputs

The exercise used a fresh copy of the [bundled invoice-service project](https://github.com/leogalambos/JAI/tree/868180906da0977c28b3104db9e7cdeebd6f04dd/.ai/runtime/demo/projects/invoice-service). Open `START.md`, `README.md` and `app/invoices.py`. Prepare the fixture with `$workflow-demo project invoice-service --to DIRECTORY`. The prepared source matched the bundled files with transient bytecode caches excluded.

The demo computes line totals and a volume discount. The implementation applies the discount above €1,000, while the README describes €1,000 or more. The experiment used the strict implementation condition as a declared assumption. It evaluated a separate synthetic corpus, with half-even rounding agreed by the operator for the exercise. The [research command walkthrough](../../reference/command-walkthroughs.md#research) provides the procedure. The [operator interaction](interaction.md) records the actual scope and disposition.

## Expected output and scope

Deliver the sealed experiment, observed correctness and timings, independent assessment and a recommendation on whether to trial a candidate. Compare exact cent results with a reference, including quantities, half-cent rounding and the discount boundary. Treat microbenchmark performance as local evidence, without changing application defaults or inferring service throughput. See the [product](product.md).
