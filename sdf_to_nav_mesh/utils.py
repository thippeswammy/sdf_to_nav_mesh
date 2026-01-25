import os

def find_lvr2_tool():
    """Find the lvr2_hdf5_mesh_tool in common locations and workspace."""
    import shutil
    # 1. Check PATH
    tool = shutil.which("lvr2_hdf5_mesh_tool")
    if tool: return tool
    
    # 2. Check common system paths
    paths = ["/usr/bin/lvr2_hdf5_mesh_tool", "/usr/local/bin/lvr2_hdf5_mesh_tool"]
    for p in paths:
        if os.path.exists(p): return p
        
    # 3. Check workspace roots
    ws = find_workspace_root()
    if ws:
        # Search build and install dirs
        candidates = [
            os.path.join(ws, "build/lvr2/bin/lvr2_hdf5_mesh_tool"),
            os.path.join(ws, "install/lvr2/lib/lvr2/bin/lvr2_hdf5_mesh_tool"),
            os.path.join(ws, "install/lvr2/bin/lvr2_hdf5_mesh_tool"),
        ]
        for c in candidates:
            if os.path.exists(c): return c
            
    return "lvr2_hdf5_mesh_tool" # Fallback to path

def find_workspace_root():
    """Find the ROS 2 workspace root (parent of 'src')."""
    curr = os.path.dirname(os.path.abspath(__file__))
    for _ in range(15):
        if os.path.exists(os.path.join(curr, "src")):
            return curr
        parent = os.path.dirname(curr)
        if parent == curr: break
        curr = parent
    return None

def find_package_root():
    """Find the source root of the current package."""
    ws = find_workspace_root()
    if ws:
        target = os.path.join(ws, "src", "sdf_to_nav_mesh")
        if os.path.exists(target): return target
        # Search for it in src
        for root, dirs, files in os.walk(os.path.join(ws, "src")):
            if "package.xml" in files:
                # Check if it's the right package
                with open(os.path.join(root, "package.xml"), "r") as f:
                    if "<name>sdf_to_nav_mesh</name>" in f.read():
                        return root
    
    # Fallback to install
    try:
        from ament_index_python.packages import get_package_share_directory
        return get_package_share_directory("sdf_to_nav_mesh")
    except:
        return None

def find_tutorial_packages(package_root):
    """Find the tutorial packages strictly in the source workspace if possible."""
    ws = find_workspace_root()
    pkg_main = None
    pkg_sim = None

    if ws:
        src_root = os.path.join(ws, "src")
        # Try direct known paths first
        candidates = [
            os.path.join(src_root, "mesh_navigation_tutorials", "mesh_navigation_tutorials"),
            os.path.join(src_root, "mesh_navigation_tutorials"),
        ]
        for c in candidates:
            if os.path.exists(os.path.join(c, "package.xml")):
                pkg_main = c
                break
        
        candidates_sim = [
            os.path.join(src_root, "mesh_navigation_tutorials", "mesh_navigation_tutorials_sim"),
            os.path.join(src_root, "mesh_navigation_tutorials_sim"),
        ]
        for c in candidates_sim:
            if os.path.exists(os.path.join(c, "package.xml")):
                pkg_sim = c
                break

    # 2. Fallback to ament_index (share directory in install space)
    if not pkg_main or not pkg_sim:
        try:
            from ament_index_python.packages import get_package_share_directory
            if not pkg_main: pkg_main = get_package_share_directory("mesh_navigation_tutorials")
            if not pkg_sim: pkg_sim = get_package_share_directory("mesh_navigation_tutorials_sim")
        except:
            pass

    return pkg_main, pkg_sim

def resolve_uri(uri, base_dir):
    if uri.startswith("model://"):
        model_name = uri.replace("model://", "").split("/")[0]
        # Search in GAZEBO_MODEL_PATH or standard locations
        paths = [
            os.path.expanduser("~/.gazebo/models"),
            "/usr/share/gazebo-11/models",
            os.path.join(os.path.dirname(os.path.dirname(base_dir)), "models")
        ]
        if 'GAZEBO_MODEL_PATH' in os.environ:
            paths.extend(os.environ['GAZEBO_MODEL_PATH'].split(':'))
        
        for p in paths:
            full_path = os.path.join(p, uri.replace("model://", ""))
            if os.path.exists(full_path): return full_path
    
    if uri.startswith("file://"):
        return uri.replace("file://", "")
    
    return os.path.abspath(os.path.join(base_dir, uri))

class Stopwatch:
    def __init__(self, name):
        self.name = name
    def __enter__(self):
        import time
        self.start = time.time()
        print(f"[{self.name}] START")
        return self
    def __exit__(self, type, value, traceback):
        import time
        print(f"[{self.name}] END - Duration: {time.time() - self.start:.4f}s")

def get_transform_from_pose(pose_text):
    import trimesh
    import numpy as np
    if not pose_text: return np.eye(4)
    vals = [float(x) for x in pose_text.split()]
    if len(vals) == 6:
        x, y, z, r, p, yaw = vals
        mat = trimesh.transformations.euler_matrix(r, p, yaw)
        mat[:3, 3] = [x, y, z]
        return mat
    return np.eye(4)
