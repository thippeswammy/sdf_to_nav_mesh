# sdf_to_nav_mesh

A standalone ROS 2 tool to convert Gazebo SDF/World files into Navigation Mesh assets (.ply, .dae, .h5).

## Features

- **Automatic Conversion**: Extract geometry from SDF files and generate high-resolution navigation meshes.
- **HDF5 Support**: Automatically inject metadata into PLY files and generate HDF5 maps for Mesh Navigation.
- **Flexible Launch**: Built-in launch files for integrated conversion or example scenarios.
- **CLI Tools**: Easy-to-use console scripts `sdf_to_mesh` and `inspect_h5`.

## Installation

### Prerequisites

- ROS 2 (Humble or newer recommended)
- Python 3 with `h5py`, `numpy`, `scipy`, `trimesh`, `shapely`

### Build

From your Colcon workspace:

```bash
colcon build --packages-select sdf_to_nav_mesh
source install/setup.bash
```

## Quick Start

To generate a mesh from an SDF file:

```bash
ros2 launch sdf_to_nav_mesh generate_mesh.launch.py input_sdf:=/path/to/your/world.sdf
```

Or use the CLI tool:

```bash
sdf_to_mesh --input_sdf /path/to/your/world.sdf
```

For more details, see the [UserGuide.md](UserGuide.md).
