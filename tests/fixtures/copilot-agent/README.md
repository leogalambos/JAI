# Microsoft Copilot manifest schema test fixtures

These test-only files retain the exact published JSON schemas consulted on 2026-12-19. They are excluded from the runtime distribution by the maintained test-fixture exclusion. The schemas are Microsoft copyright works covered by the MIT licence in `LICENSE.txt`, obtained from https://github.com/microsoft/json-schemas/blob/live/LICENSE.

- `app-manifest-1.28.schema.json` — https://developer.microsoft.com/json-schemas/teams/v1.28/MicrosoftTeams.schema.json — SHA-256 `cce967bb1c77641634ce30353f2a699c44cf245e695d2c7a34bb8be771877c3d`.
- `declarative-agent-1.9.schema.json` — https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.9/schema.json — SHA-256 `102abde77894ed0d30c5e097a1b17181a16527865fdcd2f824e2578799abd3a5`.

The published JSON declares draft-04 while using draft-06 features such as `const` and `propertyNames`. Microsoft’s upstream declarative-agent schema in its `json-schemas` repository identifies draft-06, with the same parsed content apart from the draft URI when consulted. Tests apply a draft-06 validator and additionally enforce the provider’s documented instructions requirement and skill folder/package constraints. Local schema compliance does not establish Microsoft package acceptance or execution.
