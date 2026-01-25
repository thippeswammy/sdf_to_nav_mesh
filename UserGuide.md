# User Guide - sdf_to_nav_mesh

This guide provides detailed information on how to use the `sdf_to_nav_mesh` tool to generate navigation assets from Gazebo SDF files.

## Table of Contents

1. [Core Features](#core-features)
2. [Launch Arguments](#launch-arguments)
3. [CLI Reference](#cli-reference)
4. [Advanced Usage](#advanced-usage)
5. [Utilities](#utilities)

---

## Core Features

- **SDF Geometry Extraction**: Parses Gazebo worlds or model files, handles nested models and high-resolution primitives (Box, Cylinder, Sphere).
- **Navigation Mesh Processing**:
  - Subdivision of large faces for better pathfinding.
  - Normal alignment and ground flattening.
  - Boundary stitching.
  - Steep face filtering.
- **Mesh Navigation Assets**:
  - Generates `.ply` files with proper vertex colors and metadata.
  - Synchronous generation of `.h5` attribute maps for `mesh_navigation`.
  - Automatic `.dae` (Collada) export for visual referencing.

---

## Launch Arguments

When using `ros2 launch sdf_to_nav_mesh generate_mesh.launch.py`, the following arguments are available:

### Input/Output

- `input_sdf`: [String] Full path to the input `.sdf` file or a world filename.
- `world_name`: [String] (Optional) Explicit name for output files. If omitted, derived from `input_sdf`.
- `also_h5`: [Boolean] Whether to generate the `.h5` file (default: `false`).

### Presets

- `preset`: [String] Standard presets for conversion (`outdoor`, `indoor`, etc.).

### Advanced Conversion

- `max_edge`: [Float] Maximum edge length for subdivision (default: `0.36`).
- `target_density`: [Float] Target vertex density per square meter.
- `primitive_resolution`: [Int] Resolution for generated primitive meshes (default: `64`).
- `align_ground`: [Boolean] Align the overall ground normal to the +Z axis.
- `flatten_ground`: [Boolean] Snap ground-aligned vertices to Z=0.
- `flatten_threshold`: [Float] Z-range for ground flattening (default: `0.1`).
- `filter_steep`: [Float] Filter out faces steeper than this threshold (normal.z).
- `stitch_threshold`: [Float] Distance for boundary stitching.
- `exclude`: [String] Space-separated list of model names to exclude from conversion.

---

## CLI Reference

### `sdf_to_mesh`

The primary command-line interface for conversion.

```bash
sdf_to_mesh --input_sdf my_world.sdf --world_name my_map --also_h5 true
```

### `inspect_h5`

A utility to inspect the contents and attributes of a generated `.h5` file.

```bash
inspect_h5 my_map.h5
```

---

## Advanced Usage

### Custom World Conversion

If you have a complex world with many obstacles but want to exclude specific robots or dynamic objects:

```bash
ros2 launch sdf_to_nav_mesh generate_mesh.launch.py \
  input_sdf:=my_complex_world.sdf \
  exclude:="husky robot_arm" \
  also_h5:=true
```

### Refining Map Precision

For small indoor environments where high precision is needed:

```bash
sdf_to_mesh --input_sdf house.sdf --max_edge 0.1 --target_density 100.0
```
