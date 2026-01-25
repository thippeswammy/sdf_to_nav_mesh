#!/usr/bin/env python3
import os
import sys
import argparse
import trimesh
import numpy as np
import subprocess
import hashlib
import uuid
import gc
import shutil

from .utils import Stopwatch, find_lvr2_tool, find_package_root, find_tutorial_packages, find_workspace_root
from .mesh import (clean_mesh_iterative, split_bowties, strip_non_manifold, 
                  align_ground, flatten_ground, filter_steep, stitch_boundaries, sanitize_normals)
from .gazebo import (generate_world_file, generate_launch_file, 
                    generate_model_config, generate_model_sdf)
from .core import extract_meshes_from_sdf, inject_h5_attributes_to_ply

PRESETS = {
    'indoor': {'max_edge': 0.2, 'primitive_resolution': 64},
    'outdoor': {'max_edge': 0.5, 'primitive_resolution': 32},
    'high-res': {'max_edge': 0.1, 'primitive_resolution': 128},
}

def process_single_world(input_sdf, args, package_root, pkg_main, pkg_sim):
    # Auto-derive name if not provided
    input_sdf = os.path.abspath(input_sdf)
    world_name = args.world_name
    if not world_name:
        world_name = os.path.splitext(os.path.basename(input_sdf))[0]
    
    # Sanitize world_name (remove common extensions if they leaked in)
    for ext in ['.sdf', '.world', '.ply', '.h5']:
        if world_name.lower().endswith(ext):
            world_name = world_name[:-len(ext)]
            break
    
    print(f"Processing: {world_name} (from {input_sdf})")
    max_edge = args.max_edge
    primitive_res = args.primitive_resolution
    if args.preset in PRESETS:
        max_edge = PRESETS[args.preset]['max_edge']
        primitive_res = PRESETS[args.preset]['primitive_resolution']

    # Primary output location: always use sdf_to_nav_mesh package root for PLY and H5
    output_ply = args.output_ply or os.path.join(package_root or ".", "maps", f"{world_name}.ply")
    output_h5 = os.path.splitext(output_ply)[0] + ".h5"
    # print(f"Output PLY 11: {output_ply}")
    # print(f"Output H5 11: {output_h5}")    
    os.makedirs(os.path.dirname(output_ply), exist_ok=True)
    os.makedirs(os.path.dirname(output_h5), exist_ok=True)

    with Stopwatch(f"Extraction: {world_name}"):
        mesh_data_list = extract_meshes_from_sdf(input_sdf, os.path.dirname(input_sdf), resolution=primitive_res, exclude_list=args.exclude)
    if not mesh_data_list: return

    print("Merging sub-meshes and welding vertices...")
    mesh = trimesh.util.concatenate([d['mesh'] for d in mesh_data_list])
    mesh.merge_vertices(merge_tex=True, merge_norm=True, digits_vertex=3)

    if args.align_ground: mesh = align_ground(mesh)
    if args.filter_steep != 0.0: mesh = filter_steep(mesh, args.filter_steep)
    
    try:
        components = mesh.split(only_watertight=False)
        if len(components) > 1:
            filtered = [c for c in components if len(c.faces) >= 10]
            if filtered: mesh = trimesh.util.concatenate(filtered)
            else: mesh = components[0]
            print(f"  Component filtering: Kept {len(filtered)}/{len(components)} components.")
    except: pass

    mesh = clean_mesh_iterative(mesh, iterations=3)
    if args.stitch_threshold > 0: mesh = stitch_boundaries(mesh, args.stitch_threshold)

    print(f"Subdividing mesh (max edge: {max_edge:.4f}m)...")
    try:
        est_faces = mesh.area / (max_edge**2) * 4
        if est_faces < 1000000: # Increased limit based on reference
            v, f = trimesh.remesh.subdivide_to_size(mesh.vertices, mesh.faces, max_edge)
            mesh = trimesh.Trimesh(vertices=v, faces=f, process=False)
            mesh.remove_unreferenced_vertices()
            mesh.fix_normals()
        else:
            print(f"  Warning: Skipping subdivision (Est. faces {int(est_faces)} > 1M) to prevent memory crash.")
    except Exception as e: print(f"Subdivision failed: {e}")

    if args.flatten_ground: mesh = flatten_ground(mesh, args.flatten_threshold)
    
    mesh.vertices = np.round(mesh.vertices, 3)
    mesh = trimesh.Trimesh(vertices=mesh.vertices, faces=mesh.faces, process=True)
    mesh = split_bowties(mesh)
    mesh = strip_non_manifold(mesh)
    mesh = sanitize_normals(mesh) # Added sanitization from mesh.py
    mesh.merge_vertices(merge_tex=False, merge_norm=False)
    mesh.remove_unreferenced_vertices()
    mesh.fix_normals()
    
    mesh.vertex_attributes['quality'] = np.ones(len(mesh.vertices), dtype=np.float32)

    if package_root:
        models_root = os.path.join(pkg_sim if pkg_sim else package_root, "models", world_name)
        meshes_dir = os.path.join(models_root, "meshes")
        os.makedirs(meshes_dir, exist_ok=True)
        model_ply = os.path.join(meshes_dir, f"{world_name}.ply")
        model_dae = os.path.join(meshes_dir, f"{world_name}.dae")
        mesh.export(model_ply, include_attributes=False)
        if mesh.visual.kind is None:
            mesh.visual = trimesh.visual.ColorVisuals(mesh=mesh, vertex_colors=[180, 180, 180, 255])
        mesh.export(model_dae)
        generate_model_config(os.path.join(models_root, "model.config"), world_name)
        generate_model_sdf(os.path.join(models_root, "model.sdf"), world_name)
        worlds_dir = os.path.join(pkg_sim if pkg_sim else package_root, "worlds")
        os.makedirs(worlds_dir, exist_ok=True)
        target_world = os.path.join(worlds_dir, f"{world_name}.sdf")
        generate_world_file(target_world, world_name)

    if os.path.exists(output_ply): os.remove(output_ply)
    if os.path.exists(output_h5): os.remove(output_h5)
    mesh.export(output_ply)

    if args.also_h5:
        lvr2_tool = find_lvr2_tool()
        if lvr2_tool:
            subprocess.check_call([lvr2_tool, "-i", output_ply, "-o", output_h5])
            content_hash = hashlib.sha1(open(output_ply, "rb").read()).hexdigest()
            mesh_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, content_hash)
            inject_h5_attributes_to_ply(output_ply, output_h5, mesh_uuid=mesh_uuid)
            
            try:
                 from ament_index_python.packages import get_package_share_directory
                 def robust_copy(src, dst):
                     src = os.path.abspath(src)
                     # If it's a symlink, check where it points
                     if os.path.islink(dst):
                         target = os.path.realpath(dst)
                         if target == src: return # Already linked correctly
                     
                     target = dst
                     os.makedirs(os.path.dirname(target), exist_ok=True)
                     if os.path.exists(target) and not os.path.isdir(target):
                         # If target is a symlink to somewhere else, remove the link
                         if os.path.islink(target) or os.path.abspath(target) != src:
                             os.remove(target)
                     
                     if not os.path.exists(target):
                         shutil.copy2(src, target)

                 # Copy BOTH .ply and .h5 to mesh_navigation_tutorials (Source)
                 if pkg_main:
                     robust_copy(output_ply, os.path.join(pkg_main, "maps", os.path.basename(output_ply)))
                    #  robust_copy(output_h5, os.path.join(pkg_main, "maps", os.path.basename(output_h5)))

                 # Copy BOTH .ply and .h5 to mesh_navigation_tutorials (Install/Share)
                 try:
                     share_dir = get_package_share_directory("mesh_navigation_tutorials")
                     if share_dir and os.path.exists(share_dir):
                         robust_copy(output_ply, os.path.join(share_dir, "maps", os.path.basename(output_ply)))
                        #  robust_copy(output_h5, os.path.join(share_dir, "maps", os.path.basename(output_h5)))
                 except: pass
                     
                 sim_share_dir = get_package_share_directory("mesh_navigation_tutorials_sim")
                 if sim_share_dir and os.path.exists(sim_share_dir):
                     world_file = f"{world_name}.sdf"
                     robust_copy(os.path.join(worlds_dir, world_file), os.path.join(sim_share_dir, "worlds", world_file))
                     install_model = os.path.join(sim_share_dir, "models", world_name)
                     if os.islink(install_model): install_model = os.path.realpath(install_model)
                     if os.path.exists(install_model): shutil.rmtree(install_model)
                     shutil.copytree(models_root, install_model)
            except: pass
        else:
            print("Warning: LVR2 tool not found, skipping .h5 generation.")
    else:
        # If not also_h5, we still want to copy the .ply to the tutorials package if it exists
        try:
             from ament_index_python.packages import get_package_share_directory
             def robust_copy(src, dst):
                 src = os.path.abspath(src)
                 if os.path.islink(dst):
                     target = os.path.realpath(dst)
                     if target == src: return
                 target = dst
                 os.makedirs(os.path.dirname(target), exist_ok=True)
                 if os.path.exists(target) and not os.path.isdir(target):
                     if os.path.islink(target) or os.path.abspath(target) != src:
                         os.remove(target)
                 if not os.path.exists(target):
                     shutil.copy2(src, target)

             if pkg_main:
                 robust_copy(output_ply, os.path.join(pkg_main, "maps", os.path.basename(output_ply)))

             try:
                 share_dir = get_package_share_directory("mesh_navigation_tutorials")
                 if share_dir and os.path.exists(share_dir):
                     robust_copy(output_ply, os.path.join(share_dir, "maps", os.path.basename(output_ply)))
             except: pass
                 
             sim_share_dir = get_package_share_directory("mesh_navigation_tutorials_sim")
             if sim_share_dir and os.path.exists(sim_share_dir):
                 world_file = f"{world_name}.sdf"
                 robust_copy(os.path.join(worlds_dir, world_file), os.path.join(sim_share_dir, "worlds", world_file))
                 install_model = os.path.join(sim_share_dir, "models", world_name)
                 if os.path.islink(install_model): install_model = os.path.realpath(install_model)
                 if os.path.exists(install_model): shutil.rmtree(install_model)
                 shutil.copytree(models_root, install_model)
        except: pass

    print(f"Successfully processed {world_name}")

def run_converter(kwargs):
    """Bridge for calling converter logic from ROS 2 launch files."""
    class MockArgs:
        def __init__(self, **entries): self.__dict__.update(entries)
    
    defaults = {
        'world_name': None, 'output_ply': None, 'preset': 'outdoor',
        'max_edge': 0.36, 'target_density': None, 'primitive_resolution': 64,
        'align_ground': False, 'flatten_ground': False, 'flatten_threshold': 0.1,
        'filter_steep': 0.0, 'stitch_threshold': 0.0, 'exclude': [], 'also_h5': False
    }
    # Only update defaults with provided kwargs if they are not None
    for k, v in kwargs.items():
        if v is not None:
            defaults[k] = v
            
    args = MockArgs(**defaults)
    
    package_root = find_package_root()
    pkg_main, pkg_sim = find_tutorial_packages(package_root)
    
    input_sdf = kwargs.get('input_sdf')
    if not input_sdf: return
    
    # Path resolution logic
    if os.path.isabs(input_sdf) and os.path.exists(input_sdf):
        # Use absolute path as is
        pass
    elif package_root:
        candidate = os.path.join(package_root, "worlds", input_sdf)
        if not candidate.endswith(".sdf") and not os.path.exists(candidate): candidate += ".sdf"
        if not os.path.exists(candidate) and pkg_sim:
            candidate = os.path.join(pkg_sim, "worlds", input_sdf)
            if not candidate.endswith(".sdf") and not os.path.exists(candidate): candidate += ".sdf"
        if os.path.exists(candidate): input_sdf = candidate

    if not os.path.exists(input_sdf):
        print(f"Error: Could not find {input_sdf}")
        return
        
    process_single_world(os.path.abspath(input_sdf), args, package_root, pkg_main, pkg_sim)

def main():
    parser = argparse.ArgumentParser(description="Convert Gazebo SDF to Mesh Navigation PLY/H5")
    parser.add_argument("input_sdf", nargs='?', help="Input SDF path or world name")
    parser.add_argument("output_ply", nargs='?', help="Output PLY path")
    parser.add_argument("--batch", "-b", action="store_true", help="Process all SDFs in package worlds directory")
    parser.add_argument("--world-name", help="Set world name for integrated export")
    parser.add_argument("--preset", choices=PRESETS.keys(), help="Use parameter preset")
    parser.add_argument("--max-edge", type=float, default=0.36)
    parser.add_argument("--target-density", type=float)
    parser.add_argument("--primitive-resolution", type=int, default=64)
    parser.add_argument("--align-ground", action="store_true")
    parser.add_argument("--flatten-ground", action="store_true")
    parser.add_argument("--flatten-threshold", type=float, default=0.1)
    parser.add_argument("--filter-steep", type=float, default=0.0)
    parser.add_argument("--stitch-threshold", type=float, default=0.0)
    parser.add_argument("--exclude", nargs='+', default=[])
    parser.add_argument("--also-h5", action="store_true", help="Generate .h5 file from .ply")
    args = parser.parse_args()

    package_root = find_package_root()
    pkg_main, pkg_sim = find_tutorial_packages(package_root)

    if args.batch:
        if not package_root: return
        worlds_dir = os.path.join(pkg_sim if pkg_sim else package_root, "worlds")
        sdfs = sorted([f for f in os.listdir(worlds_dir) if f.endswith(".sdf") and not f.endswith("_generated.sdf")])
        for sdf in sdfs:
            process_single_world(os.path.join(worlds_dir, sdf), args, package_root, pkg_main, pkg_sim)
        return

    input_sdf = args.input_sdf
    if not input_sdf:
        if not package_root: return
        worlds_dir = os.path.join(package_root, "worlds")
        sdfs = sorted([f for f in os.listdir(worlds_dir) if f.endswith(".sdf")])
        if not sdfs: return
        print("Available worlds:"); [print(f"  [{i}] {f}") for i, f in enumerate(sdfs)]
        try:
            choice = int(input("Select world index: "))
            input_sdf = os.path.join(worlds_dir, sdfs[choice])
            args.world_name = os.path.splitext(sdfs[choice])[0]
        except: return

    if os.path.exists(input_sdf):
        # Already a valid path
        pass
    elif not os.path.isabs(input_sdf) and package_root:
        candidate = os.path.join(package_root, "worlds", input_sdf)
        if not candidate.endswith(".sdf") and not os.path.exists(candidate): candidate += ".sdf"
        if not os.path.exists(candidate) and pkg_sim:
            candidate = os.path.join(pkg_sim, "worlds", input_sdf)
            if not candidate.endswith(".sdf") and not os.path.exists(candidate): candidate += ".sdf"
        if os.path.exists(candidate): input_sdf = candidate

    if not os.path.exists(input_sdf):
        print(f"Error: Could not find {input_sdf}")
        return
    process_single_world(os.path.abspath(input_sdf), args, package_root, pkg_main, pkg_sim)

if __name__ == "__main__":
    main()
