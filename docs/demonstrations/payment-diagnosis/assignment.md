# Assignment and inputs

Use ordinary Codex diagnosis to reproduce a payment authorization defect, compare history and a working analogue, and control the ordering of responses and deadlines. Preserve legitimate decline behavior and ask the operator before making a correction. The exercise permits local fixture work. Customer impact and provider access are outside the available evidence.

## Original demo materials

This exercise used the bundled [invoice-service project](https://github.com/leogalambos/JAI/tree/868180906da0977c28b3104db9e7cdeebd6f04dd/.ai/runtime/demo/projects/invoice-service). Open `START.md` and `README.md`. The payment wrapper and demo gateway are in `app/payments.py`, and the relevant seeded tests are in `tests/test_payments.py`. Prepare the fixture with `$workflow-demo project invoice-service --to DIRECTORY` to obtain its seeded history. The prepared source matched the bundled files. Transient Python bytecode caches were excluded.

The fixture’s demo gateway approves every charge after a variable delay. The wrapper returns an approval or a decline. The [incident diagnosis walkthrough](../../examples/incident-diagnosis.md) supplies the fictional context and the requirement to distinguish deadline outcomes and business declines. Its example decisions are illustrative. See the [operator interaction](interaction.md) for decisions made in this run.
