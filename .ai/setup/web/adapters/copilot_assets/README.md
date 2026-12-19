# Copilot application icons

These source-owned PNG projections use the existing BSD-4-Clause JAI logo (`docs/assets/images/logo-mark.svg`). The 192 × 192 color icon has the original gold mark centered at 96 × 96 on a navy #17263f background. The 32 × 32 outline icon has the same mark in white centered at 24 × 24 on a transparent background. Microsoft requires these two sizes and file format for application manifests. Packaging reads these prepared assets directly and has no SVG renderer dependency. The agent manifest records their digests and the originating logo digest.

The assets were generated offline using SVG rasterization and PNG composition. The complete BSD licence accompanies every embedded skill and covers the JAI application assets.
