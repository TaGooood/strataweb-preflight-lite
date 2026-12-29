# StrataWeb Preflight Lite (Free Blender 4.2–5.3 WebGL/Three.js Auditor)

[![Blender 4.2 - 5.3](https://img.shields.io/badge/Blender-4.2%20%E2%80%93%205.3-orange)](https://www.blender.org/)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

**Free, open-source 1-click WebGL/Three.js preflight auditor right inside Blender's 3D Viewport sidebar (`N`).**

Catch mobile LCP killers, draw-call explosions, unapplied scales, oversized textures, and non-Principled materials *before* exporting your `.glb` to Three.js, React Three Fiber, or Webflow.

![1:1 Blender Camera Sync vs Live WebGL2 Comparison](assets/camera-sync-compare.png)

---

## Features (Free Lite v0.2.0)

- **Instant Triangle & Draw-Call Audit**: Counts evaluated triangles and material-slot draw calls across visible or selected meshes.
- **Unapplied Scale Detector**: Flags objects with non-`1.0` scales that distort normals or animations in glTF.
- **Material & Texture Budget Checks**: Detects non-Principled BSDF nodes (glTF export fallback risk) and textures exceeding your chosen `1024px` or `2048px` mobile budget.
- **Estimated GLB Budget**: Calculates raw and Draco-compressed GLB size estimates plus a clear `PASS` / `WARN` / `FAIL` mobile LCP grade.
- **Locale-Safe & Zero Telemetry**: Works on English, Chinese, Japanese, and other Blender UI locales (`node.type == 'BSDF_PRINCIPLED'`); zero outbound network requests.

---

## Installation (Blender 4.2 – 5.3.1)

1. Download **`strata_web_preflight_lite_v0.2.0.zip`** from the [Releases](releases/strata_web_preflight_lite_v0.2.0.zip) folder (or GitHub Releases tab).
2. Open Blender → **Edit → Preferences → Get Extensions** → click the top-right **`⌄`** menu → **Install from Disk...**
3. Select `strata_web_preflight_lite_v0.2.0.zip`.
4. Press **`N`** in the 3D Viewport → open the **StrataWeb Lite** tab → click **Run WebGL Preflight Audit**.

---

## Need the Full 1-Click Pipeline? (StrataWeb Exporter Pro v0.2)

If you want to go straight from Blender to a production-ready, zero-LCP interactive 3D cutaway webpage without writing Three.js boilerplate:

![StrataWeb Exporter v0.2 Live Output Demo](assets/demo.gif)

**[StrataWeb Exporter Pro v0.2](https://exporter.strata3d.dev)** adds:

| Capability | Preflight Lite (Free) | Exporter Pro ($29 Indie / $79 Studio) |
|---|---|---|
| WebGL Preflight Audit (Tris, Draw Calls, Scales, Textures) | Yes | Yes |
| **1-Click Auto-Fix** (Safe Multi-User Scale Apply + Texture Downscale) | — | Yes |
| **Dual Cycles AO Bake** (Vertex Color AO + glTF UV Occlusion Map) | — | Yes |
| **1:1 Blender Active Camera Sync** (Zero Jump Poster → WebGL2) | — | Yes |
| **Draco Compression + Wired `DRACOLoader`** (e.g. 2.89 MB → 743 KB) | — | Yes |
| **Sub-Assembly / Radial / Axial Explode + 3D Hotspots** | — | Yes |
| **0-FPS Idle Sleep + Air-Gapped Zero-CDN Self-Hosted Mode** | — | Yes |

- Live interactive 3D demo & full specs: **https://exporter.strata3d.dev**
- Custom B2B STEP/CAD interactive web cutaways: **https://strata3d.dev**
- Support: `ths5233v8@gmail.com`

---

## License

GNU General Public License v3.0 or later ([LICENSE](LICENSE)).
