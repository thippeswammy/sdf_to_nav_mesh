import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, LogInfo, OpaqueFunction
from launch.substitutions import LaunchConfiguration

def dispatcher(context, *args, **kwargs):
    """Bridge for calling converter logic from ROS 2 launch files."""
    world_path = context.launch_configurations.get('world_path', '')
    world_name = context.launch_configurations.get('world_name', '')
    
    # Resolve input file
    if world_path:
        input_file = world_path
    elif world_name:
        input_file = world_name
    else:
        input_file = "uneven_terrain_big"

    # SYNCHRONOUS CONVERSION
    try:
        from sdf_to_nav_mesh.converter import run_converter
        LogInfo(msg=f"[Converter Launch] Running mesh conversion for: {input_file}").execute(context)
        
        # Helper to get float or None
        def get_float(name):
            val = context.launch_configurations.get(name, '')
            return float(val) if val else None

        # Helper to get int or None
        def get_int(name):
            val = context.launch_configurations.get(name, '')
            return int(val) if val else None

        # Helper to get bool
        def get_bool(name):
            return context.launch_configurations.get(name, 'false').lower() == 'true'

        # Helper for exclude list
        exclude_str = context.launch_configurations.get('exclude', '')
        exclude_list = exclude_str.split() if exclude_str else []

        run_converter({
            'input_sdf': input_file,
            'world_name': world_name if world_name else None,
            'preset': context.launch_configurations.get('preset', 'outdoor'),
            'max_edge': get_float('max_edge'),
            'target_density': get_float('target_density'),
            'primitive_resolution': get_int('primitive_resolution'),
            'align_ground': get_bool('align_ground'),
            'flatten_ground': get_bool('flatten_ground'),
            'flatten_threshold': get_float('flatten_threshold'),
            'filter_steep': get_float('filter_steep'),
            'stitch_threshold': get_float('stitch_threshold'),
            'exclude': exclude_list,
            'also_h5': get_bool('also_h5')
        })
    except Exception as e:
        import traceback
        return [LogInfo(msg=f"[Converter Launch] Error: {e}\n{traceback.format_exc()}")]

    return [LogInfo(msg=f"[Converter Launch] Mesh conversion for '{world_name or input_file}' complete.")]

def generate_launch_description():
    # Arguments
    launch_args = [
        DeclareLaunchArgument("world_name", default_value="", description="Explicit world name (overrides filename derivation)"),
        DeclareLaunchArgument("world_path", default_value="", description="Full path to input SDF/World file or world filename"),
        DeclareLaunchArgument("preset", default_value="outdoor", description="Conversion preset"),
        
        # Conversion specific arguments
        DeclareLaunchArgument("max_edge", default_value="0.36", description="Maximum edge length for subdivision"),
        DeclareLaunchArgument("target_density", default_value="", description="Target vertex density per square meter"),
        DeclareLaunchArgument("primitive_resolution", default_value="64", description="Resolution for primitives"),
        DeclareLaunchArgument("align_ground", default_value="false", description="Align ground normal to +Z"),
        DeclareLaunchArgument("flatten_ground", default_value="false", description="Snap ground vertices to Z=0"),
        DeclareLaunchArgument("flatten_threshold", default_value="0.1", description="Z-range for ground flattening"),
        DeclareLaunchArgument("filter_steep", default_value="0.0", description="Filter out steep faces (normal.z > threshold)"),
        DeclareLaunchArgument("stitch_threshold", default_value="0.0", description="Distance for boundary stitching"),
        DeclareLaunchArgument("exclude", default_value="", description="Model names to exclude (space separated)"),
        DeclareLaunchArgument("also_h5", default_value="false", description="Whether to also generate .h5 file from .ply"),
    ]

    return LaunchDescription(launch_args + [OpaqueFunction(function=dispatcher)])
