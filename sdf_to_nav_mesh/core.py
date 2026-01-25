import os
import trimesh
import numpy as np
import xml.etree.ElementTree as ET
import h5py
import hashlib
import uuid
from .utils import get_transform_from_pose

def get_last_pose(element):
    """Retrieve the last <pose> tag from an element, which is the SDF convention."""
    poses = element.findall("pose")
    return poses[-1].text if poses else None

def resolve_uri(uri, base_dir):
    if uri.startswith("file://"):
        path = uri.replace("file://", "")
        if not os.path.isabs(path): path = os.path.join(base_dir, path)
        return path
    elif uri.startswith("model://"):
        model_rel_path = uri.replace("model://", "")
        candidate = os.path.join(base_dir, "..", "models", model_rel_path)
        if os.path.exists(candidate): return candidate
        candidate = os.path.join(base_dir, model_rel_path)
        if os.path.exists(candidate): return candidate
        env_paths = os.environ.get("GAZEBO_MODEL_PATH", "").split(":")
        for p in env_paths:
            candidate = os.path.join(p, model_rel_path)
            if os.path.exists(candidate): return candidate
        env_paths = os.environ.get("IGN_GAZEBO_RESOURCE_PATH", "").split(":")
        for p in env_paths:
            candidate = os.path.join(p, model_rel_path)
            if os.path.exists(candidate): return candidate
        home = os.path.expanduser("~")
        candidate = os.path.join(home, ".gazebo", "models", model_rel_path)
        if os.path.exists(candidate): return candidate
        return None
    candidate = os.path.join(base_dir, uri)
    if os.path.exists(candidate): return candidate
    return uri

def inject_h5_attributes_to_ply(ply_path, h5_path, mesh_uuid=None):
    if not os.path.exists(h5_path): return
    try:
        mesh = trimesh.load(ply_path, force='mesh', process=False)
        with h5py.File(h5_path, 'r+') as f:
            if mesh_uuid:
                f.attrs['uuid'] = np.string_(str(mesh_uuid))
                mesh.metadata['uuid'] = str(mesh_uuid)
                mesh.metadata['obj_info'] = {'uuid': str(mesh_uuid)}
            attributes = ['roughness', 'height_diff', 'border']
            for attr in attributes:
                path = f"mesh/vertex_attributes/{attr}"
                if path in f:
                    data = f[path][:].flatten()
                    if len(data) == len(mesh.vertices):
                        mesh.vertex_attributes[attr] = data
            mesh.vertex_attributes['quality'] = np.ones(len(mesh.vertices), dtype=np.float32)
            mesh.face_attributes['quality'] = np.ones(len(mesh.faces), dtype=np.float32)
            mesh.export(ply_path)
    except Exception as e: print(f"  Failed attribute injection: {e}")

def create_high_res_primitive(geometry_node, resolution=64):
    box = geometry_node.find("box")
    if box is not None:
        size_node = box.find("size")
        if size_node is not None:
            size = [float(x) for x in size_node.text.split()]
            return trimesh.creation.box(extents=size)
    cylinder = geometry_node.find("cylinder")
    if cylinder is not None:
        r_node, l_node = cylinder.find("radius"), cylinder.find("length")
        if r_node is not None and l_node is not None:
            return trimesh.creation.cylinder(radius=float(r_node.text), height=float(l_node.text), sections=resolution)
    sphere = geometry_node.find("sphere")
    if sphere is not None:
        r_node = sphere.find("radius")
        if r_node is not None:
            subs = 3 if resolution < 32 else (4 if resolution < 64 else 5)
            return trimesh.creation.icosphere(radius=float(r_node.text), subdivisions=subs)
    plane = geometry_node.find("plane")
    if plane is not None:
        size_node = plane.find("size")
        if size_node is not None:
            size = [float(x) for x in size_node.text.split()]
            return trimesh.creation.box(extents=[size[0], size[1], 0.01])
    polyline = geometry_node.find("polyline")
    if polyline is not None:
        points = []
        for point in polyline.findall("point"):
            coords = [float(x) for x in point.text.split()]
            if len(coords) >= 2: points.append(coords[:2])
        height_node = polyline.find("height")
        height = float(height_node.text) if height_node is not None else 1.0
        if len(points) >= 3:
            try:
                from shapely.geometry import Polygon
                poly = Polygon(points)
                return trimesh.creation.extrude_polygon(poly, height)
            except ImportError: pass
    return None

def extract_meshes_from_sdf(sdf_path, base_dir, resolution=64, exclude_list=[]):
    try: tree = ET.parse(sdf_path)
    except: return []
    root = tree.getroot()
    scene_meshes = []
    models = root.findall(".//model")
    if root.tag == "model": models.append(root)
    for model in models:
        model_name = model.get("name") or ""
        if any(ex in model_name for ex in exclude_list): continue
        m_pose_text = get_last_pose(model)
        model_transform = get_transform_from_pose(m_pose_text)
        links = model.findall(".//link")
        for link in links:
            l_pose_text = get_last_pose(link)
            link_transform = get_transform_from_pose(l_pose_text)
            current_transform = np.dot(model_transform, link_transform)
            sources = link.findall("collision")
            if not sources: sources = link.findall("visual")
            for source in sources:
                geom = source.find("geometry")
                if geom is None: continue
                mesh_node = geom.find("mesh")
                if mesh_node is not None:
                    uri_elem = mesh_node.find("uri")
                    if uri_elem is not None:
                        mesh_path = resolve_uri(uri_elem.text, base_dir)
                        if mesh_path and os.path.exists(mesh_path):
                            try:
                                m = trimesh.load(mesh_path, force='mesh')
                                if isinstance(m, trimesh.Scene): m = trimesh.util.concatenate([g for g in m.geometry.values()])
                                scale_elem = mesh_node.find("scale")
                                if scale_elem is not None: m.apply_scale([float(x) for x in scale_elem.text.split()])
                                v_pose_text = get_last_pose(source)
                                if v_pose_text is not None: m.apply_transform(get_transform_from_pose(v_pose_text))
                                m.apply_transform(current_transform)
                                scene_meshes.append({'mesh': m, 'type': 'mesh', 'source_path': mesh_path})
                            except: pass
                m = create_high_res_primitive(geom, resolution=resolution)
                if m:
                    v_pose_text = get_last_pose(source)
                    if v_pose_text is not None: m.apply_transform(get_transform_from_pose(v_pose_text))
                    m.apply_transform(current_transform)
                    scene_meshes.append({'mesh': m, 'type': 'primitive', 'source_path': None})
    includes = root.findall(".//include")
    for include in includes:
        uri_elem = include.find("uri")
        if uri_elem is None: continue
        i_pose_text = get_last_pose(include)
        include_transform = get_transform_from_pose(i_pose_text)
        model_path = resolve_uri(uri_elem.text, base_dir)
        if model_path and os.path.exists(model_path):
            if os.path.isdir(model_path):
                config_path = os.path.join(model_path, "model.config")
                sdf_file = "model.sdf"
                if os.path.exists(config_path):
                    try:
                        c_root = ET.parse(config_path).getroot()
                        sdf_elem = c_root.find("sdf")
                        if sdf_elem is not None: sdf_file = sdf_elem.text
                    except: pass
                sub_meshes = extract_meshes_from_sdf(os.path.join(model_path, sdf_file), model_path, resolution=resolution)
                for data in sub_meshes:
                    data['mesh'].apply_transform(include_transform)
                    scene_meshes.append(data)
    return scene_meshes
