# SDF to NavMesh Conversion Guide

This guide explains how to use the `sdf_to_nav_mesh` tool to convert Gazebo/Ignition/Gz SDF world files into high-quality navigation meshes for the **Mesh Navigation** stack.

## Architecture & Workflow

The conversion process involves extracting geometry from SDF tags, cleaning the resulting triangle mesh, and generating the necessary hierarchical data structures (H5) for navigation.

```mermaid
graph TD
    SDF["SDF/World File"] -->|Extract| Trimesh["Trimesh (Python)"]
    Trimesh -->|Weld/Clean| CleanMesh["Clean Triangle Mesh"]
    CleanMesh -->|Subdivide| RefinedMesh["Refined Navigation Mesh"]
    RefinedMesh -->|LVR2 HDF5 Tool| H5["HDF5 Attribute Map"]
    RefinedMesh -->|Export| PLY["PLY Mesh File"]
    H5 -->|Inject| PLY
    PLY -->|Load| MeshNav["Mesh Navigation Stack"]
```

## Features

- **Nested Model Support**: Automatically resolves and extracts meshes from `<include>` and `<model>` tags.
- **High-Resolution Primitives**: Replaces low-poly Gazebo primitives (Boxes, Cylinders, Spheres) with high-resolution triangulated versions for smoother navigation.
- **Automatic Cleaning**: Handles degenerate faces, non-manifold edges, and bowtie vertices that often break collision detection.
- **Subdivision**: Ensures the navigation mesh has a uniform vertex density, which is critical for accurate costmap generation.

## Usage

### Direct Execution (Standalone)

If you have the package installed in your Python environment:

```bash
python3 -m sdf_to_nav_mesh <input.sdf> <output.ply>
```

### ROS 2 Execution

```bash
ros2 run sdf_to_nav_mesh sdf_to_nav_mesh <input.sdf> <output.ply>
```

## Advanced Options

| Option | Description | Default |
|--------|-------------|---------|
| `--max-edge` | Maximum allowed edge length (meters) | `0.36` |
| `--target-density` | Target vertex density (vertices/m²) | Calculated |
| `--primitive-resolution` | Number of segments for primitives | `64` |
| `--single-layer` | Use aggressive cleaning for complex meshes | `False` |
| `--align-ground` | Level the mesh ground normal to +Z | `False` |
| `--flatten-ground` | Snap ground vertices to Z=0 | `False` |
| `--flatten-threshold`| Z-range for ground flattening | `0.1` |
| `--filter-steep` | Filter faces with normal.z < threshold | `0.0` |
| `--stitch-threshold` | Aggressively stitch border edges | `0.0` |

## Integration with Mesh Navigation

To use the generated mesh in your `mbf_mesh_nav` configuration:

1. Ensure the `.ply` and `.h5` files are in the same directory.
2. Update your `mesh_map` parameters:

   ```yaml
   mesh_map:
     mesh_file: "path/to/your/output.ply"
   ```

---
*For more information, see the [Mesh Navigation Documentation](https://naturerobots.github.io/mesh_navigation_docs/).*
