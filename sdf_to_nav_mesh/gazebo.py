import os

def generate_world_file(world_path, world_name):
    print(f"Generating World file: {world_path}")
    content = f"""<?xml version="1.0" ?>
<sdf version="1.6">
  <world name="{world_name}">
    <physics name="1ms" type="ignored">
      <max_step_size>0.001</max_step_size>
      <real_time_factor>1.0</real_time_factor>
    </physics>

    <plugin
      filename="libignition-gazebo-physics-system.so"
      name="gz::sim::systems::Physics">
    </plugin>
    <plugin
      filename="libignition-gazebo-sensors-system.so"
      name="ignition::gazebo::systems::Sensors">
      <render_engine>ogre2</render_engine>
    </plugin>
    <plugin
      filename="libignition-gazebo-scene-broadcaster-system.so"
      name="ignition::gazebo::systems::SceneBroadcaster">
    </plugin>
    <plugin
      filename="libignition-gazebo-user-commands-system.so"
      name="gz::sim::systems::UserCommands">
    </plugin>
    <plugin 
      filename="libignition-gazebo-imu-system.so"
      name="ignition::gazebo::systems::Imu">
    </plugin>

    <light type="directional" name="sun">
      <cast_shadows>true</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>1 1 1 1</diffuse>
      <specular>0.5 0.5 0.5 1</specular>
      <attenuation>
        <range>1000</range>
        <constant>0.9</constant>
        <linear>0.01</linear>
        <quadratic>0.001</quadratic>
      </attenuation>
      <direction>-0.5 0.1 -0.9</direction>
    </light>

    <include>
      <uri>model://{world_name}</uri>
    </include>
    
    <scene>
      <grid>false</grid>
    </scene>
  </world>
</sdf>
"""
    with open(world_path, "w") as f: f.write(content)

def generate_launch_file(launch_path, world_name):
    print(f"Generating Launch file: {launch_path}")
    content = f"""import os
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
            launch_arguments={{
                "world_name": "{world_name}",
                "preset": preset,
            }}.items()
        )
    ])
"""
    with open(launch_path, "w") as f: f.write(content)

def generate_model_config(path, name):
    content = f"""<?xml version="1.0"?>
<model>
  <name>{name}</name>
  <version>1.0</version>
  <sdf version="1.6">model.sdf</sdf>
  <author>
    <name>Auto Generated</name>
  </author>
  <description>Auto generated map model</description>
</model>
"""
    with open(path, "w") as f: f.write(content)

def generate_model_sdf(path, name):
    content = f"""<?xml version="1.0" ?>
<sdf version="1.6">
<model name="{name}">
  <static>true</static>
  <link name="link">
    <collision name="collision">
      <geometry>
        <mesh>
          <scale>1 1 1</scale>
          <uri>meshes/{name}.dae</uri>
        </mesh>
      </geometry>
    </collision>
    <visual name="visual">
      <geometry>
        <mesh>
          <scale>1 1 1</scale>
          <uri>meshes/{name}.dae</uri>
        </mesh>
      </geometry>
    </visual>
  </link>
</model>
</sdf>
"""
    with open(path, "w") as f: f.write(content)
