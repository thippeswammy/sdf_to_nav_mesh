from setuptools import find_packages, setup

import glob
import os

package_name = 'sdf_to_nav_mesh'

data_files = [
    ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
    ('share/' + package_name, ['package.xml']),
]

# Helper to add directory contents to data_files
def add_directory(source_dir, target_subfolder):
    for root, dirs, files in os.walk(source_dir):
        if not files:
            continue
        
        # Calculate relative path from source_dir to include subdirectories
        rel_path = os.path.relpath(root, source_dir)
        if rel_path == '.':
            target_path = os.path.join('share', package_name, target_subfolder)
        else:
            target_path = os.path.join('share', package_name, target_subfolder, rel_path)
        
        file_list = [os.path.join(root, f) for f in files]
        data_files.append((target_path, file_list))

add_directory('launch', 'launch')
add_directory('worlds', 'worlds')
add_directory('maps', 'maps')
add_directory('models', 'models')

setup(
    name=package_name,
    version='1.0.0',
    packages=[package_name],
    data_files=data_files,
    install_requires=[
        'setuptools',
        'h5py',
        'numpy',
        'scipy',
        'shapely',
        'trimesh'
    ],
    zip_safe=True,
    maintainer='thippe',
    maintainer_email='thippe@example.com',
    description='Standalone tool to convert Gazebo SDF/World files to Mesh Navigation PLY and H5 maps.',
    license='BSD-3-Clause',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'sdf_to_mesh = sdf_to_nav_mesh.converter:main',
            'sdf_to_nav_mesh = sdf_to_nav_mesh.converter:main',
            'inspect_h5 = sdf_to_nav_mesh.inspect_hdf5:main'
        ],
    },
)
