// SPDX-License-Identifier: BSD-4-Clause
// Copyright (c) 2026 Leo Galambos and the Egothor team
// https://www.egothor.org
/** Sandboxed context-isolated preload exposes only the immutable application bridge. */
import { contextBridge, ipcRenderer } from 'electron';
import { createBridge } from './shell/bridge.js';
contextBridge.exposeInMainWorld('fabricExplorer', createBridge({ invoke: (channel, value) => ipcRenderer.invoke(channel, value) }));
