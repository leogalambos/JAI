# JAI continuous integration

The source validation workflow runs offline product identity, provider policy,
documentation and registry checks, plus curated semantic control tests. The Pages
workflow validates and builds the public documentation independently of release.

## Routine and development test selection

The maintained [test categories and commands](../docs/operations/testing.md)
cover Python, Vitest and Node tests. Routine CI runs the `control` profile:

```sh
python3 scripts/run_tests.py --profile control
```

Source validation runs its Python scope; contract and desktop jobs use their
native `test:control` scripts. Build and built-contract checks remain in those
jobs. Complete layered histories and download qualification are explicit full
or environment-specific runs, rather than routine control tests.

During development select affected consumers and interfaces:

```sh
python3 scripts/run_tests.py --profile development --base HEAD --list
python3 scripts/run_tests.py --profile development --changed scripts/prepublish.py
```

Unknown impact widens verification and reports the reason. Update the maintained
catalogue and resource impacts with new dependencies. Use `--category contract`
to filter a profile, or `--scope python` / `--scope native` to choose a runtime.

Complete maintained cross-runtime verification is explicit:

```sh
python3 scripts/run_tests.py --profile full
```

Run the complete profile on stable sources when a broad change or release has
insufficient retained verification evidence. Preserve valid unaffected
evidence during subsequent targeted work. It requires all selected
environments, including native download integrations.

The release workflow is triggered only by a pushed `release@YY.MM.VV` tag. It
requires that the tagged commit is on `main` and that the tag matches committed
`VERSION`. Its bounded job installs source/documentation dependencies from
`requirements.txt`, checks current contracts and public documentation, then
constructs the source archive and SHA-256 checksum. It does not run comprehensive
regressions or install Office renderers. A separate job publishes those exact assets
only after validation succeeds. An existing release is never overwritten.

## Environment inputs

- `system-packages.txt` declares Ubuntu rendering and font dependencies.
- `../requirements.txt` supplies the fast source and documentation jobs.
- `../requirements-ci.txt` declares local regression dependencies.
- `../.github/actions/setup-qualification/action.yml` and
  `../scripts/check_ci_environment.py` describe the fuller renderer environment;
  the release workflow does not invoke that setup.

Direct pins and compatible dependency ranges are not a complete hash-locked
transitive environment. The SPDX inventory describes source files and declared
dependencies; it does not claim an observed installed dependency closure.

The release ZIP omits private inputs, local journals, private keys, generated
build trees, obsolete code and archived development reports. Test output stays
in CI rather than becoming product documentation. A release checksum identifies
bytes; business acceptance and release of an engagement's output remain separate
explicit decisions. Optional GitHub build attestations are external to JAI's L0
operator-signing mechanism.

## Local prepublication tests

Prepublication verification can combine accepted results with focused checks
of changed inputs, exact release artifacts and affected release automation.
Establish applicability using the relevant source, configuration and dependency
identities. If coverage is insufficient and comprehensive root Python
regression is required, the operator can run:

```sh
python3 scripts/prepublish.py --root .
```

This runs `python -u -m pytest -vv -x --tb=short --durations=20 tests` with the
selected interpreter. The complete root Python suite is selected, output is live,
and the first failure stops execution without being reported as success. There
is no mandatory aggregate runtime limit or a remote passed-receipt service.
Use a local environment with the declared test dependencies and required tools.

Local validation does not push a tag, create a GitHub Release or deploy Pages.
Performance measurements remain optional and are not publication prerequisites.
