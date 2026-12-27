// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
/** Actual pinned SDK option/factory contracts; static GL constants do not simulate a GPU or native render. */
import { expect, it, vi } from 'vitest';
vi.hoisted(() => { Object.defineProperty(globalThis, 'WebGL2RenderingContext', { configurable: true, value: { FLOAT: 5126, UNSIGNED_BYTE: 5121, UNSIGNED_SHORT: 5123, TRIANGLES: 4 } }); });
import { createCanvas, prepareCanvas } from '../src/renderer/canvas/index.js';
import { MultiDirectedGraph } from 'graphology';
import type { CanvasRendererFactory } from '../src/renderer/canvas/sdk.js';
import { canvasOptions, createSigmaRenderer } from '../src/renderer/canvas/sdk.js';
import { pathCurved, pathLoop } from 'sigma/rendering';
import { resolveSettings } from 'sigma/settings';
import { curveAnchor } from '../src/renderer/canvas/geometry.js';
function pathName(path: { name: string }) { return path.name; }

it('keeps independently constructed SDK options detached from subsequent display edits', () => {
  const current = canvasOptions();
  const fresh = canvasOptions();
  expect(current).not.toBe(fresh);
  expect(current.settings).not.toBe(fresh.settings);
  expect(current.styles?.edges).not.toBe(fresh.styles?.edges);
  expect(current.primitives?.edges?.paths).not.toBe(fresh.primitives?.edges?.paths);
  expect(fresh).toMatchObject({ settings: { enableCameraMouseRotation: false, stagePadding: 48 } });
  Object.assign(current.settings!, { stagePadding: 0, enableNodeDrag: true });
  expect(fresh.settings).toMatchObject({ stagePadding: 48, enableNodeDrag: false });
});

it('uses real public SDK paths/arrows and settings for independently pickable directed parallel/self edges', () => {
  const options = canvasOptions();
  expect(options).toMatchObject({ settings: { itemSizesReference: 'screen', enableNodeDrag: false, enableEdgeEvents: true } });
  const settings = resolveSettings(options.settings ?? {});
  expect(settings.enableEdgeEvents).toBe(true); expect(settings.enableNodeDrag).toBe(false); expect(settings.enableCameraRotation).toBe(false);
  expect(options.primitives?.nodes?.labelPrograms).toBe(false); expect(settings.nodeLabelEvents).toBe(false); expect(settings.renderLabels).toBe(false); expect(settings.renderEdgeLabels).toBe(false);
  expect(options.primitives?.edges?.paths?.map(pathName)).toEqual(['straight', 'curved', 'loop']); expect(options.primitives?.edges?.defaultHead).toBe('arrow');
  expect(options.styles?.edges).toMatchObject({ path: 'straight', parallelPath: 'curved', selfLoopPath: 'loop', head: 'arrow', parallelSpread: 0.35 });
});
it('matches pinned SDK parallel spread and loop-radius computations through the maintained public SDK API', () => {
  const path = pathCurved(); const curvatures = [0, 1, 2].map(index => path.spread!.compute(index, 3, 0.35)); expect(curvatures).toEqual([-0.35, 0, 0.35]);
  const anchors = curvatures.map(curvature => curveAnchor({ x: 0, y: 0 }, { x: 100, y: 0 }, curvature)); expect(new Set(anchors.map(point => point.y)).size).toBe(3);
  expect(pathLoop().spread!.compute(0, 2, 0.35)).toBe(4); expect(pathLoop().spread!.compute(1, 2, 0.35)).toBe(5);
});

it('rejects an invalid DOM host before attaching owned resources or attempting renderer construction', () => {
  const select = vi.fn();
  const factory = vi.fn<CanvasRendererFactory>();
  const invalid = null as unknown as HTMLElement;
  expect(() => prepareCanvas(invalid, select, undefined, factory)).toThrow('Invalid graph canvas container');
  expect(() => createCanvas(invalid, select, undefined, factory)).toThrow('Invalid graph canvas container');
  expect(factory).not.toHaveBeenCalled();
  expect(select).not.toHaveBeenCalled();
  expect(() => createSigmaRenderer(new MultiDirectedGraph(), invalid, canvasOptions())).toThrow();
});
