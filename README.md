# Quick Mesh Playblast (Blender)

Non-destructive playblast add-on for animation review, silhouette checks, and camera Depth-of-Field (DOF) previews in Blender 4.2+. Saves and restores all scene, shading, camera, and visibility settings automatically.

## Video

Demo video link will be added here.

## Features

- **Five Render Presets**:
  - `Viewport OpenGL (Mesh)`: Direct camera-view OpenGL capture matching Workbench shading without per-frame scene re-sync.
  - `Viewport EEVEE (Shaders)`: OpenGL capture in EEVEE Rendered mode for shader and transparency previews.
  - `Workbench (Fast GPU)`: Solid mesh, MatCap, and Cavity.
  - `EEVEE Next (Pure GPU)`: Real-time shaders, lighting, and DOF at 8 samples.
  - `Cycles OptiX Fast`: GPU ray tracing with OptiX denoiser at 8 samples.
- **Proximity Cropping for Heavy Meshes**: Attaches a temporary Geometry Nodes modifier (`QPB_TempCrop`) to heavy deforming meshes above a configurable vertex threshold during Viewport captures, then removes it on finish.
- **Render Visibility Sync**: Matches static and animated `hide_render` visibility (including Blender 4.2-4.5+ slotted Actions) during Viewport OpenGL captures.
- **Shading & Silhouette Modes**: `Clay Sculpt`, `Neutral Studio Grey`, `Material Colors`, and `Black Silhouette`.
- **Resolution & Scope**: Preserves scene aspect ratio (landscape or portrait) at `1080p`, `720p`, or `Scene` resolution, with `All Meshes` or `Selected Character / Meshes Only` isolation.
- **Camera Focus Helpers**: Focus active camera on the selected object, compute exact camera-to-object distance, and set `f-stop`.
- **Non-Destructive Restoration & Automation**: Restores scene settings inside `try/finally`, supports operator frame/suffix overrides, and writes `_last_playblast.json` per output folder.

## Installation

### Blender 4.2+ (Extension)
1. Download the release `.zip` (or compress the repository folder as `quick_mesh_playblast.zip`).
2. Open `Edit > Preferences > Get Extensions`.
3. Open the top-right menu (`Install from Disk...`) and select the `.zip` file.

### Manual Folder Install
1. Copy the `quick_mesh_playblast` folder into your Blender add-ons directory:
   - Windows: `%APPDATA%\Blender Foundation\Blender\<version>\scripts\addons\`
   - macOS: `~/Library/Application Support/Blender/<version>/scripts/addons/`
   - Linux: `~/.config/blender/<version>/scripts/addons/`
2. Restart Blender and enable **Quick Mesh Playblast (Anim & Focus Preview)**.

## Usage

1. Open `View3D > Sidebar (N) > Playblast`.
2. Select a render engine preset and mesh style (`Clay Sculpt` or `Black Silhouette`).
3. Optionally select a character/object and click `Focus Selected` to preview DOF.
4. Click `Render Playblast (MP4)` or `Render Current Frame (PNG)`.

## License

GNU General Public License v3.0 (GPL-3.0). See [LICENSE](LICENSE).

## Author

Pablo Tamariz — Character Rigger, Character Animator, Technical Animator
- Portfolio: https://pablotamariz.com
- GitHub: https://github.com/PabloTamarizCajas
- LinkedIn: https://www.linkedin.com/in/pablotamariz
- ArtStation: https://www.artstation.com/pablotamariz
