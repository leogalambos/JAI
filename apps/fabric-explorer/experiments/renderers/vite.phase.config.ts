// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
// https://www.egothor.org
/** Disposable early-observer asset, built separately so startup attribution precedes harness evaluation. */
import { defineConfig } from 'vite';
export default defineConfig({ build: { emptyOutDir: false, lib: { entry: 'src/phase-bootstrap.ts', name: 'RendererProbePhases', formats: ['iife'], fileName: () => 'phase-bootstrap.js' }, sourcemap: false } });
