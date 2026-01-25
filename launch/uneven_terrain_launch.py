import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

def generate_launch_description():
    pkg_sdf_to_nav_mesh = get_package_share_directory("sdf_to_nav_mesh")
    
    preset = LaunchConfiguration("preset", default="outdoor")
    
    return LaunchDescription([
        DeclareLaunchArgument("preset", default_value="outdoor"),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(pkg_sdf_to_nav_mesh, "launch", "integrated_navigation_launch.py")
            ),
            launch_arguments={
                "world_name": "uneven_terrain",
                "preset": preset,
            }.items()
        )
    ])
