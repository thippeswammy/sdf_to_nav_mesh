import trimesh
import numpy as np
import collections

def clean_mesh_iterative(mesh, iterations=3, verbose=True):
    if verbose: print(f"  Starting iterative cleaning (max {iterations} iterations)...")
    if hasattr(mesh, 'remove_duplicate_faces'):
        mesh.remove_duplicate_faces()
    else:
        mesh.update_faces(mesh.unique_faces())
    mesh.remove_unreferenced_vertices()

    for i in range(iterations):
        dirty = False
        n_faces_start = len(mesh.faces)
        try:
            mesh.remove_degenerate_faces()
            if len(mesh.faces) < n_faces_start:
                 if verbose: print(f"    [Iter {i}] Removed {n_faces_start - len(mesh.faces)} degenerate faces.")
                 dirty = True
        except: pass
        mesh.remove_unreferenced_vertices()
        
        if i == iterations - 1:
             try:
                 edges = mesh.edges_sorted
                 unique_edges, counts = np.unique(edges, axis=0, return_counts=True)
                 non_manifold_edges = unique_edges[counts > 2]
                 if len(non_manifold_edges) > 0:
                     if verbose: print(f"    [Iter {i}] Found {len(non_manifold_edges)} non-manifold edges. Stripping faces...")
                     edge_hash = set([tuple(e) for e in non_manifold_edges])
                     face_edges = mesh.edges_sorted_face
                     mask = np.array([any(tuple(e) in edge_hash for e in fe) for fe in face_edges])
                     mesh.update_faces(~mask)
                     dirty = True
             except: pass
        if not dirty:
            if verbose: print(f"    [Iter {i}] Mesh converged.")
            break
    try:
        trimesh.repair.fix_winding(mesh)
        trimesh.repair.fix_normals(mesh)
        trimesh.repair.fix_inversion(mesh)
    except: pass
    return mesh

def split_bowties(mesh):
    v_to_f = collections.defaultdict(list)
    for f_idx, face in enumerate(mesh.faces):
        for v_idx in face: v_to_f[v_idx].append(f_idx)
    splits = {}
    for v_idx, face_indices in v_to_f.items():
        if len(face_indices) < 2: continue
        clusters = []
        faces_to_process = set(face_indices)
        while faces_to_process:
            seed = faces_to_process.pop()
            cluster, queue = {seed}, [seed]
            while queue:
                f1 = queue.pop()
                for f2 in list(faces_to_process):
                    shared = set(mesh.faces[f1]) & set(mesh.faces[f2])
                    if len(shared) >= 2 and v_idx in shared:
                        cluster.add(f2); faces_to_process.remove(f2); queue.append(f2)
            clusters.append(list(cluster))
        if len(clusters) > 1: splits[v_idx] = clusters
    if not splits: return mesh
    print(f"  [Repair] Splitting {len(splits)} bow-tie vertices...")
    new_v, new_f = list(mesh.vertices), mesh.faces.copy()
    for old_v, groups in splits.items():
        for group in groups[1:]:
            new_idx = len(new_v); new_v.append(mesh.vertices[old_v])
            for f_idx in group:
                new_f[f_idx] = [new_idx if v == old_v else v for v in new_f[f_idx]]
    return trimesh.Trimesh(vertices=new_v, faces=new_f, process=True)

def strip_non_manifold(mesh):
    counts = np.bincount(mesh.edges_unique_inverse)
    bad_edges = np.where(counts > 2)[0]
    if len(bad_edges) > 0:
        print(f"  [Repair] Stripping {len(bad_edges)} non-manifold edges...")
        is_bad_face = np.isin(mesh.edges_unique_inverse, bad_edges).reshape((-1, 3)).any(axis=1)
        mesh.update_faces(~is_bad_face)
        mesh.process()
    return mesh

def align_ground(mesh):
    print("Aligning ground normal and centering Z=0...")
    up_mask = mesh.face_normals[:, 2] > 0.5
    if np.any(up_mask):
        ground_normals = mesh.face_normals[up_mask]
        ground_areas = mesh.area_faces[up_mask]
        avg_normal = np.average(ground_normals, axis=0, weights=ground_areas)
        avg_normal /= np.linalg.norm(avg_normal)
        z_axis = np.array([0, 0, 1])
        if not np.allclose(avg_normal, z_axis):
             try:
                 rot = trimesh.geometry.align_vectors(avg_normal, z_axis)
                 mesh.apply_transform(rot)
             except: pass
        upward_faces = np.where(mesh.face_normals[:, 2] > 0.9)[0]
        if len(upward_faces) > 0:
            ground_z = np.median(mesh.vertices[mesh.faces[upward_faces]].flatten()[2::3])
            mesh.vertices[:, 2] -= ground_z
    return mesh

def flatten_ground(mesh, threshold=0.1):
    print(f"Flattening ground (threshold: {threshold}m)...")
    horiz_mask = np.abs(mesh.face_normals[:, 2]) > 0.99
    indices = np.unique(mesh.faces[horiz_mask])
    if len(indices) > 0:
        z_near_zero = np.abs(mesh.vertices[indices, 2]) < threshold
        mesh.vertices[indices[z_near_zero], 2] = 0.0
    return mesh

def filter_steep(mesh, threshold):
    print(f"Filtering steep faces (normal.z > {threshold})...")
    mask = mesh.face_normals[:, 2] > threshold
    mesh.update_faces(mask)
    return mesh

def stitch_boundaries(mesh, threshold):
    print(f"Stitching boundaries (threshold: {threshold}m)...")
    edges, counts = np.unique(mesh.edges_sorted, axis=0, return_counts=True)
    border_verts = np.unique(edges[counts == 1])
    if len(border_verts) > 0:
        res = trimesh.grouping.group_distance(mesh.vertices[border_verts], threshold)
        if isinstance(res, tuple) and len(res) == 2:
            centers, groups = res
            new_vertices = mesh.vertices.copy()
            for group in groups:
                if len(group) > 1:
                    actual = border_verts[group]
                    new_vertices[actual] = np.mean(new_vertices[actual], axis=0)
            mesh.vertices = new_vertices
            mesh.merge_vertices(merge_tex=True, merge_norm=True, digits_vertex=4)
    return mesh

def sanitize_normals(mesh):
    """Verbatim normal sanitization from reference script."""
    if mesh.vertex_normals is None or len(mesh.vertex_normals) != len(mesh.vertices):
        mesh.vertex_normals = trimesh.geometry.weighted_vertex_normals(
            len(mesh.vertices), mesh.faces, mesh.face_normals, mesh.face_angles)
    sanitized = mesh.vertex_normals.copy()
    invalid = ~np.all(np.isfinite(sanitized), axis=1)
    if np.any(invalid):
        sanitized[invalid] = [0.0, 0.0, 1.0]
    norms = np.linalg.norm(sanitized, axis=1)
    zero_norms = (norms < 1e-6)
    if np.any(zero_norms):
        sanitized[zero_norms] = [0.0, 0.0, 1.0]; norms[zero_norms] = 1.0
    sanitized /= norms.reshape((-1, 1))
    mesh.vertex_normals = sanitized
    return mesh
