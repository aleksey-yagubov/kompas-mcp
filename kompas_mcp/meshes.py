"""File-based STL components. No NumPy, no implicit CAD conversion or mesh repair."""
from collections import Counter
import hashlib
import math
from pathlib import Path
import re
import struct

from .errors import ToolError


def bounds(points):
    return {'min': [min(p[i] for p in points) for i in range(3)],
            'max': [max(p[i] for p in points) for i in range(3)]}


def load_mesh(path, units, tolerance):
    source = Path(path).expanduser().resolve()
    data = source.read_bytes()
    scale = {'mm': 1, 'cm': 10, 'm': 1000}[units]
    count = struct.unpack_from('<I', data, 80)[0] if len(data) >= 84 else -1
    if len(data) == 84 + 50*count:
        vertices = [struct.unpack_from('<3f', data, 84+50*i+12+12*j)
                    for i in range(count) for j in range(3)]
    else:
        # Also handles the ASCII output returned by Linux v25 despite SetFormatBinary.
        text = data.decode('ascii')
        rows = re.findall(r'^\s*vertex\s+(\S+)\s+(\S+)\s+(\S+)\s*$', text, re.M | re.I)
        if not rows or len(rows) % 3:
            raise ToolError('Invalid or empty STL', 'invalid_mesh')
        vertices = [tuple(map(float, row)) for row in rows]
    if not vertices or any(not math.isfinite(v) for p in vertices for v in p):
        raise ToolError('STL is empty or has nonfinite coordinates', 'invalid_mesh')
    vertices = [tuple(v*scale for v in p) for p in vertices]
    triangles = [vertices[i:i+3] for i in range(0, len(vertices), 3)]
    parents = list(range(len(triangles)))
    def find(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]; i = parents[i]
        return i
    owners = {}; keys = []
    for i, tri in enumerate(triangles):
        row = []
        for p in tri:
            key = tuple(round(x/tolerance) for x in p)
            row.append(key)
            if key in owners:
                a, b = find(i), find(owners[key])
                if a != b: parents[a] = b
            else: owners[key] = i
        keys.append(row)
    groups = {}
    for i in range(len(triangles)):
        groups.setdefault(find(i), []).append(i)
    return source, hashlib.sha256(data).hexdigest(), triangles, keys, list(groups.values())


class MeshesMixin:
    def mesh_components(self, path, units, weld_tolerance_mm=1e-6, offset=0, limit=100):
        source, digest, triangles, keys, groups = load_mesh(path, units, weld_tolerance_mm)
        rows = []
        for index in range(offset, min(len(groups), offset+limit)):
            faces = groups[index]; edges = Counter(); degenerate = 0
            for i in faces:
                a, b, c = keys[i]
                degenerate += len({a,b,c}) != 3
                edges.update(tuple(sorted(e)) for e in ((a,b),(b,c),(c,a)))
            rows.append({'component_id': index, 'triangles': len(faces),
                         'bounds_mm': bounds([p for i in faces for p in triangles[i]]),
                         'boundary_edges': sum(n == 1 for n in edges.values()),
                         'nonmanifold_edges': sum(n > 2 for n in edges.values()),
                         'triangles_with_repeated_vertices': degenerate})
        return {'path': str(source), 'source_sha256': digest, 'source_units': units,
                'weld_tolerance_mm': weld_tolerance_mm, 'triangles': len(triangles),
                'components': rows, 'total': len(groups),
                'next_offset': offset+limit if offset+limit < len(groups) else None,
                'bounds_mm': bounds([p for tri in triangles for p in tri]),
                'verification': 'Components share vertices rounded to a tolerance grid. Counts do not check self-intersections, winding or prove a valid solid. Component IDs apply only to this file hash, units and tolerance; no geometry is repaired.'}

    def extract_mesh_components(self, path, units, source_sha256, component_ids, output_path,
                                weld_tolerance_mm=1e-6, transform=None, overwrite=False):
        source, digest, triangles, keys, groups = load_mesh(path, units, weld_tolerance_mm)
        if digest != source_sha256:
            raise ToolError('STL changed; repeat mesh_components', 'stale_reference')
        if not component_ids or any(i < 0 or i >= len(groups) for i in component_ids):
            raise ToolError('Unknown component index', 'invalid_arguments')
        dest = Path(output_path).expanduser().resolve()
        if dest == source:
            raise ToolError('Output must differ from source', 'invalid_arguments')
        if dest.suffix.lower() != '.stl' or not dest.parent.is_dir():
            raise ToolError('Expected .stl in an existing directory', 'invalid_arguments')
        if dest.exists() and not overwrite:
            raise ToolError('Destination exists', 'destination_exists')
        t = transform if transform is not None else [1,0,0,0, 0,1,0,0, 0,0,1,0]
        if len(t) != 12 or any(not math.isfinite(v) for v in t):
            raise ToolError('Expected finite 3x4 rigid transform', 'invalid_arguments')
        r = [t[i:i+3] for i in (0,4,8)]
        det = (r[0][0]*(r[1][1]*r[2][2]-r[1][2]*r[2][1])
               -r[0][1]*(r[1][0]*r[2][2]-r[1][2]*r[2][0])
               +r[0][2]*(r[1][0]*r[2][1]-r[1][1]*r[2][0]))
        if (not math.isclose(det, 1, abs_tol=1e-6) or
            any(not math.isclose(sum(a*b for a,b in zip(r[i],r[j])), float(i==j), abs_tol=1e-6)
                for i in range(3) for j in range(3))):
            raise ToolError('Transform must be a rotation + translation in mm, without reflection or scaling', 'invalid_arguments')
        selected = sorted({i for group in component_ids for i in groups[group]})
        result = [[tuple(sum(r[j][k]*p[k] for k in range(3))+t[4*j+3] for j in range(3))
                   for p in triangles[i]] for i in selected]
        records = []
        for a,b,c in result:
            u=[b[i]-a[i] for i in range(3)];v=[c[i]-a[i] for i in range(3)]
            n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
            length=math.sqrt(sum(x*x for x in n));n=[x/length for x in n] if length else [0,0,0]
            records.append(struct.pack('<12fH',*n,*a,*b,*c,0))
        with dest.open('wb' if overwrite else 'xb') as stream:
            stream.write(b'KOMPAS MCP; coordinates in millimetres'.ljust(80,b'\0'))
            stream.write(struct.pack('<I',len(records)))
            stream.writelines(records)
        return {'ok': True, 'path': str(dest), 'units': 'mm', 'source_sha256': digest,
                'component_ids': sorted(set(component_ids)), 'triangles': len(result),
                'bounds_mm': bounds([p for tri in result for p in tri]),
                'note': 'Binary STL, float32 coordinates. Open with open_document for a native preview; save_document explicitly to create M3D. No conversion to exact geometry or mesh repair performed.'}
