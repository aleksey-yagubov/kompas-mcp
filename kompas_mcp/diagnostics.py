"""Structured diagnostics; SDK messages are kept separate from inferred causes."""
from functools import lru_cache
from pathlib import Path
import re

from .errors import ToolError


@lru_cache(maxsize=8)
def constant_descriptions(bin_dir):
    result = {}
    for filename in ('constants.py', 'constants3d.py'):
        path = Path(bin_dir) / filename
        if not path.exists():
            continue
        for line in path.read_text().splitlines():
            match = re.match(r'\s*(\w+)\s*=\s*(-?0x[\da-fA-F]+|-?\d+)\s*#\s*(.+)', line)
            if match:
                name, value, description = match.groups()
                result[name] = (int(value, 0), description.strip(), filename)
    return result


@lru_cache(maxsize=8)
def feature_state_constants(bin_dir):
    flags = []
    known = 0
    for name, (value, description, _) in constant_descriptions(bin_dir).items():
        if name.startswith('ksFS') and not name.startswith('ksFSM') and value > 0 and value & (value - 1) == 0:
            known |= value
            flags.append((name, value, description))
    return flags, known


class DiagnosticsMixin:
    @lru_cache(maxsize=512)
    def describe_code(self, code, prefix='et3d'):
        for name, (value, description, source) in constant_descriptions(str(self.bin_dir)).items():
            if name.startswith(prefix) and value == code:
                return {'symbol': name, 'description': description, 'description_source': source}
        return {'symbol': None, 'description': None, 'description_source': None}

    def feature_diagnostic(self, obj):
        feature = obj if isinstance(obj, self.k.IFeature) else self.k.IFeature(obj)
        if not feature:
            raise ToolError('Object has no IFeature interface', 'unsupported_interface')
        code, state = feature.GetObjectError(), feature.GetState()
        constants, known = feature_state_constants(str(self.bin_dir))
        flags = [{'symbol': name, 'description': description, 'value': value}
                 for name, value, description in constants if state & value]
        valid, excluded = feature.IsValid(), feature.IsExcluded()
        rolled_back = feature.IsRollBacked()
        return {'name': feature.GetName(), 'label': feature.GetLabel(),
                'code': code, **self.describe_code(code), 'state': state, 'state_flags': flags,
                'unknown_state_bits': state & ~known, 'valid': valid,
                'excluded': excluded, 'rolled_back': rolled_back,
                'message_scope': 'feature; SDK code description, not a reconstructed kernel trace'}

    def diagnose_model(self, object_id=None, limit=500):
        """Walk the native operation tree, including unsupported modelling types."""
        root = self.resolve(object_id, allow_invalid=True) if object_id else self.context()[2]
        pending = [self.cast(root, 'IFeature')]
        seen = set()
        rows, errors, unavailable = [], 0, []
        while pending and len(seen) < limit:
            feature = pending.pop()
            key = feature.reference
            if key in seen:
                continue
            seen.add(key)
            try:
                row = self.feature_diagnostic(feature)
                row['object_id'] = self.remember(feature)
                rows.append(row)
                errors += row['code'] != 0
            except Exception as exc:
                unavailable.append({'reference': str(key), 'reason': str(exc)})
            try:
                pending.extend(reversed(feature.GetSubFeatures(0, True, True) or []))
            except Exception as exc:
                unavailable.append({'reference': str(key), 'scope': 'children', 'reason': str(exc)})
        complete = not pending and not unavailable
        return {'ok': complete, 'complete': complete, 'scanned': len(seen),
                'errors': errors, 'objects': rows,
                'unavailable': unavailable, 'limit': limit,
                'scope': 'selected feature and descendants' if object_id else 'selected document operation tree',
                'global_error': self.error(),
                'note': 'ok/complete describe diagnostic collection, not model correctness. errors counts nonzero GetObjectError codes in returned objects. State flags have no server-assigned severity. Global error may be stale or unrelated. No rebuild or geometry integrity check is performed.'}

    def check_geometry(self, object_ids=None, limit=100):
        doc, d3, part, model = self.context()
        targets = [self.resolve(i, 'IModelObject') for i in object_ids] if object_ids else self.cast(part, 'IFeature').GetResultBodies() or []
        meshes = [o for o in targets if o.GetModelObjectType() == self.C3.o3d_MeshObject3D]
        if not object_ids:
            meshes = model.GetObjects(self.C3.o3d_MeshObject3D) or []
        if meshes:
            return {'ok': False, 'status': 'unavailable', 'results': [],
                    'targets': [{'id': self.remember(o), 'geometry_type': 'polygonal_mesh'} for o in meshes],
                    'note': 'Native checker coverage for polygonal meshes is not verified. No geometry check was run; an empty result must not be treated as a valid mesh. Select exact bodies explicitly to check them.'}
        if not targets:
            raise ToolError('No result bodies to check', 'no_geometry')
        collection = self.cast(part, 'IMeasurementContainer').GetCheckGeometries()
        before = collection.GetCount()
        checker = collection.Add()
        if not checker:
            raise ToolError('Cannot create native geometry checker')
        result = None
        cleanup = {}
        try:
            checker.SetObjects(targets)
            # Specify every switch; never depend on a saved user configuration.
            enabled = {'BoundaryEdges', 'FacesIntersection', 'FaceSelfIntersection'}
            for kind in ('BoundaryEdges', 'FacesIntersection', 'FaceSelfIntersection', 'GeometryTolerance',
                         'SpikesAndCutes', 'TinyObjects', 'Parallel', 'Gabarits'):
                getattr(checker, 'SetCheck' + kind)(kind in enabled)
            checker.SetExcludeHiddenObjects(False)
            checker.SetExcludeStandartParts(False)
            checker.SetExcludeLayoutGeometry(False)
            native = checker.CheckGeometry()
            if not native:
                raise ToolError('Native geometry check returned no result', details=self.error())
            count = native.GetResultCount()
            rows = []
            for i in range(min(count, limit)):
                typ = native.GetResultType(i)
                descriptions = constant_descriptions(str(self.bin_dir))
                name = next((n for n, (v, _, _) in descriptions.items()
                             if n.startswith('ksCheck') and n.endswith('Result') and v == typ), None)
                objects = native.GetErrorObjects(i) or []
                primitives = native.GetErrorPrimitives(i) or []
                points = native.GetErrorPoints(i) or []
                rows.append({'type': typ, 'symbol': name,
                             'description': descriptions[name][1] if name else None,
                             'additional_type': native.GetAdditionResultType(i),
                             'value': native.GetErrorValue(i),
                             'objects': [self.object_summary(o, topology=True) for o in objects[:limit]],
                             'primitives': [self.object_summary(o, topology=True) for o in primitives[:limit]],
                             'points_raw': points[:limit * 3],
                             'details_truncated': len(objects) > limit or len(primitives) > limit or len(points) > limit * 3})
            result = {'ok': count == 0, 'total': count, 'results': rows, 'truncated': count > limit,
                      'checks': sorted(enabled), 'target_count': len(targets),
                      'scope': 'open edges, face self-intersections and intersections between faces; not every kernel defect'}
        except Exception as exc:
            result = {'ok': False, 'error': str(exc), 'global_error': self.error()}
        finally:
            # Pending checks can return False from Delete despite being removed.
            try:
                returned = self.cast(checker, 'IFeature').Delete()
                after = collection.GetCount()
                cleanup = {'removed': after == before, 'delete_return': bool(returned),
                           'count_before': before, 'count_after': after}
            except Exception as exc:
                cleanup = {'removed': False, 'error': str(exc)}
            if not cleanup['removed']:
                cleanup['object_id'] = self.remember(checker)
            if result is not None:
                result['cleanup'] = cleanup
                result['ok'] &= cleanup['removed']
        return result
