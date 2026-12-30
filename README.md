# StrataWeb WebGL Preflight

[![Blender 4.2 - 5.3](https://img.shields.io/badge/Blender-4.2%20%E2%80%93%205.3-orange)](https://www.blender.org/)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

**Free, open-source (GPL-3.0-or-later) WebGL & glTF 2.0 scene preflight auditor inside Blender's 3D Viewport sidebar (`N`).**

Catch mobile triangle spikes, draw-call explosions, unapplied scales, non-Principled materials, missing UV maps, and oversized textures *before* exporting `.glb` / `.gltf` assets to Three.js, React Three Fiber, Godot, or mobile WebGL.

![StrataWeb WebGL Preflight running in Blender 5.3.1](assets/preview_webgl_preflight.png)

---

## Features (v0.3.0)

- **Evaluated Triangle & Draw-Call Audit**: Counts evaluated triangles (with modifiers via depsgraph) and material-slot draw calls against configurable mobile/desktop budgets (`PASS` / `WARN` / `FAIL`).
- **Top 5 Heaviest Meshes**: Ranks your heaviest mesh objects by triangle count with 1-click viewport selection so you can isolate polygon bottlenecks immediately.
- **1-Click Flagged Mesh Selection**: Dedicated viewport selection operators for meshes with unapplied scales, non-Principled BSDF materials (locale-safe `node.type == 'BSDF_PRINCIPLED'`), oversized image textures (`> 1024 px` / `2048 px` / `4096 px`), and missing UV maps.
- **Multi-User Safe Scale Fixer**: Applies non-`1.0` object scales safely even when mesh datablocks are shared across multiple objects (automatically unlinking shared mesh data where needed, with full `Undo` support and live re-audit).
- **GLB Payload Estimates**: Calculates estimated raw and Draco-compressed `.glb` sizes plus missing Vertex AO attribute counts.
- **Pure Python & 100% Offline**: Native Blender 4.2+ extension (`blender_manifest.toml`, no legacy `bl_info`), zero external dependencies, zero network requests, zero telemetry.

---

## Installation (Blender 4.2 – 5.3+)

1. Download **`strata_webgl_preflight-0.3.0.zip`** from the [GitHub Releases](https://github.com/TaGooood/strataweb-preflight-lite/releases) page (or `releases/strata_webgl_preflight-0.3.0.zip`).
2. Open Blender → **Edit → Preferences → Get Extensions** → click the top-right **`⌄`** menu → **Install from Disk...**
3. Select `strata_webgl_preflight-0.3.0.zip` and confirm installation.
4. Press **`N`** in the 3D Viewport → open the **WebGL Preflight** tab → click **Run WebGL Preflight Audit**.

---

## Building from Source

```bash
blender --command extension build --source-dir strata_webgl_preflight
blender --command extension validate strata_webgl_preflight-0.3.0.zip
```

---

## Support & Bug Reports

Found an edge-case `.blend` scene or have a feature request? Open an issue at:
https://github.com/TaGooood/strataweb-preflight-lite/issues

---

## License

GNU General Public License v3.0 or later ([LICENSE](LICENSE)).
