# sdf_to_nav_mesh

Standalone tool to convert Gazebo SDF/World files to Mesh Navigation PLY and H5 maps.

## Features

- Extracts geometry from SDF files (including nested models and high-resolution primitives).
- Merges, cleans, and subdivides meshes for optimal navigation use.
- Automatically generates `.h5` attribute maps using `lvr2_hdf5_mesh_tool`.
- Injects necessary attributes (roughness, height_diff, border, quality) into the PLY/H5 file.

## Requirements

- `trimesh`
- `numpy`
- `h5py`
- `shapely`
- `lvr2` (for H5 generation)

## Installation (ROS 2)

```bash
colcon build --packages-select sdf_to_nav_mesh
source install/setup.bash
```

## Usage

```bash
ros2 run sdf_to_nav_mesh converter <input_sdf> <output_ply> [options]
```

### Options

- `--max-edge <float>`: Maximum edge length after subdivision (default: 0.36m).
- `--target-density <float>`: Target vertex density (calculated as vertices per square meter).
- `--primitive-resolution <int>`: Resolution for geometric primitives like cylinders/spheres (default: 64).
- `--single-layer`: Force thorough iterative cleaning (useful for complex models).
- `--exclude <name1> <name2> ...`: Exclude specific models by name.

## Utilities

### HDF5 Inspection

To view the internal structure and attributes of an HDF5 map file:

```bash
python3 src/sdf_to_nav_mesh/sdf_to_nav_mesh/inspect_hdf5.py <path_to_h5>
```

This is useful for verifying that navigation attributes (roughness, height_diff, etc.) are correctly mapped to the mesh vertices.
