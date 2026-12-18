# Licensing policy

AI IT House is distributed under the BSD 4-Clause License.

Copyright (c) 2026, Leo Galambos and the Egothor team. Project website:
https://www.egothor.org

The authoritative legal text is `LICENSE` in the package root. The
installed common runtime also carries a copy so the applicable license
remains available after installation.

## Source header policy

Executable and source files carry the compact SPDX and copyright notice
where comments are normal for that format:

```text
SPDX-License-Identifier: BSD-4-Clause
Copyright (c) 2026 Leo Galambos and the Egothor team
```

The project website may appear on a separate line below the notice. It
is also identified in the package licence. Preserve applicable copyright
years and existing valid notices.

For executable scripts, a shebang stays on the first line. The compact
license notice follows it and must never make the script less directly
executable.

JSON and other machine formats that do not support comments receive no
synthetic header. Their licensing is inherited from the package-level
`LICENSE` file, except explicitly attributed third-party resources below.

## Third-party ArchiMate implementation resources

The pinned relationship-permission data and exchange schemas under
`.ai/runtime/ea/vendor/archimate-3.2/` retain their MIT licence and
upstream notices. Copyright holders are Phillip Beauvoir,
Jean-Baptiste Sarrodie and The Open Group. The accompanying `License.txt`
contains the complete permission and warranty notice; `provenance.json`
identifies the upstream revision, source paths and integrity digests.

These resources were obtained from the MIT-licensed Archi source
distribution. JAI does not require the Archi application. Bundling these
implementation resources does not imply Open Group certification, a
licence to redistribute restricted standard publications, or validation
against an unsupported language edition.

## Third-party Sigma build resources

The Fabric Explorer build recipe under
`apps/fabric-explorer/desktop/vendor/sigma/` includes the Sigma MIT licence
notice, upstream-derived `package.json`, and `label-programs.patch` under
MIT. The full notice is in `LICENSE.txt` and credits Alexis Jacomy,
Guillaume Plique and Benoît Simard. The recipe's `provenance.json` records
the pinned Sigma source revision and integrity digests.

## AI context policy

Skills, role references, agent prompts, command material, workflow
knowledge, and similar AI-consumed assets do not repeat the full BSD
license text. Repeating legal boilerplate there would consume context
tokens without adding task-relevant semantic content.

Such assets remain covered by the package license. Where a short header
would reduce semantic signal or prompt efficiency, it may be omitted
entirely. Executable helper scripts bundled with these assets follow the
source header policy.

## Human-facing text

Human-facing prose is kept at a target width of 72 characters per line.
Code blocks, Markdown tables, and indivisible URLs may exceed the target
when wrapping would alter their meaning or usability.


## Explicit copyright/website separation (26.10.4 clarification)

The holder attribution, project web address, and reservation of rights
are distinct statements. Their canonical presentation in both
distributed `LICENSE` copies is:

```text
Copyright (c) 2026, Leo Galambos and the Egothor team
Website of the Egothor team: https://www.egothor.org
All rights reserved.
```

This is a formatting and attribution clarification only; all four BSD
clauses, permission conditions, disclaimers and retained legal
provisions remain unchanged.
