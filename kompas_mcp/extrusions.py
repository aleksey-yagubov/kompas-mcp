"""Extrusion end conditions; public directions always follow the sketch normal."""
import math
from .errors import ToolError

END_TYPES = {
    'blind': 'etBlind', 'through_all': 'etThroughAll',
    'up_to_vertex': 'etUpToVertexTo', 'beyond_vertex': 'etUpToVertexFrom',
    'up_to_surface': 'etUpToSurfaceTo', 'beyond_surface': 'etUpToSurfaceFrom',
    'nearest_surface': 'etUpToNearSurface',
}
OBJECT_ENDS = {'up_to_vertex', 'beyond_vertex', 'up_to_surface', 'beyond_surface'}


class ExtrusionsMixin:
    @staticmethod
    def merge_extrusion_side(current, changes):
        merged = dict(current or {})
        if 'end_type' in changes and changes['end_type'] != merged.get('end_type'):
            merged = {}
        merged.update(changes)
        return merged

    def extrusion_settings(self, obj):
        direction = obj.GetDirection()
        cut = obj.GetOperationResult() == 2
        public = {2: 'both', 3: 'mid_plane'}.get(direction)
        if public is None:
            public = 'reverse' if bool(direction) != cut else 'normal'
        primary_normal = True if direction == 3 else (
            not cut if direction == 2 else direction == 0)
        modes = {getattr(self.C3, enum): name for name, enum in END_TYPES.items()}
        def side(normal):
            mode = modes.get(obj.GetExtrusionType(normal))
            result = {'end_type': mode,
                      'computed_depth_mm' if mode in ('through_all', 'nearest_surface') else 'depth': obj.GetDepth(normal)}
            if mode in OBJECT_ENDS:
                target = obj.GetDepthObject(normal)
                result['depth_object_id'] = self.remember(target) if target else None
            return result
        result = {'direction': public, 'primary': side(primary_normal)}
        if direction == 2:
            result['secondary'] = side(not primary_normal)
        return result

    def extrusion_plan(self, operation, direction, depth, end_type, depth_object_id, second):
        if direction not in ('normal', 'reverse', 'both', 'mid_plane'):
            raise ToolError('Unknown extrusion direction', 'invalid_arguments')
        if (direction == 'both') != (second is not None):
            raise ToolError('direction=both requires second; other directions do not take second', 'invalid_arguments')
        if direction == 'mid_plane' and end_type != 'blind':
            raise ToolError('mid_plane takes blind total depth', 'invalid_arguments')
        def side(mode, distance, target_id):
            if mode not in END_TYPES:
                raise ToolError('Unknown extrusion end_type', 'invalid_arguments')
            if (mode in OBJECT_ENDS) != bool(target_id):
                raise ToolError('depth_object_id required only for vertex/surface end conditions', 'invalid_arguments')
            if distance is None:
                if mode == 'blind':
                    raise ToolError('blind requires positive depth', 'invalid_arguments')
                distance = 0
            if not math.isfinite(distance) or distance < 0 or (mode == 'blind' and distance == 0):
                raise ToolError('Depth must be positive for blind, nonnegative offset otherwise', 'invalid_arguments')
            if mode in ('through_all', 'nearest_surface') and distance != 0:
                raise ToolError('through_all/nearest_surface do not take a depth or offset', 'invalid_arguments')
            target = self.resolve(target_id, 'IModelObject') if target_id else None
            return {'end_type': mode, 'depth': distance, 'target': target, 'depth_object_id': target_id}
        sides = [side(end_type, depth, depth_object_id)]
        if second is not None:
            sides.append(side(second.get('end_type', 'blind'), second.get('depth'), second.get('depth_object_id')))
        cut = operation == 'cut'
        native_direction = {'normal': int(cut), 'reverse': int(not cut), 'both': 2, 'mid_plane': 3}[direction]
        primary_normal = True if direction == 'mid_plane' else (
            not cut if direction == 'both' else native_direction == 0)
        return native_direction, primary_normal, sides

    def apply_extrusion_plan(self, obj, plan):
        direction, primary, sides = plan
        obj.SetDirection(direction)
        expected = {'GetDirection': direction}
        for i, side in enumerate(sides):
            normal = primary if i == 0 else not primary
            enum = getattr(self.C3, END_TYPES[side['end_type']])
            obj.SetExtrusionType(normal, enum)
            obj.SetDepth(normal, side['depth'])
            obj.SetDepthObject(normal, side['target'])
            expected[('GetExtrusionType', normal)] = enum
            if side['end_type'] not in ('through_all', 'nearest_surface'):
                expected[('GetDepth', normal)] = side['depth']
        return expected

    def extrusion_result(self, obj, plan, result):
        result['extrusion'] = self.extrusion_settings(obj)
        for key, side in zip(('primary', 'secondary'), plan[2]):
            if side['target']:
                actual = result['extrusion'][key].get('depth_object_id')
                same = actual == side['depth_object_id']
                result['checks'].append({'check': key+'_depth_object', 'status': 'passed' if same else 'failed',
                                         'expected': side['depth_object_id'], 'actual': actual})
                result['ok'] &= same
        return result

    def extrude(self, sketch_id, depth=None, name=None, operation='new', body_ids=None,
                end_type='blind', depth_object_id=None, direction='normal', second=None):
        plan = self.extrusion_plan(operation, direction, depth, end_type, depth_object_id, second)
        doc, d3, part, model = self.context()
        sketch = self.resolve(sketch_id, 'ISketch')
        bodies = self.operation_bodies(operation, body_ids)
        observation = self.boolean_geometry_before(bodies) if operation != 'new' else None
        obj = model.GetExtrusions().Add(self.C3.o3d_baseExtrusion)
        obj.SetName(name); obj.SetProfiles([sketch])
        op = {'new': 1, 'union': 0, 'cut': 2}[operation]
        obj.SetOperationResult(op)
        expected = self.apply_extrusion_plan(obj, plan)
        expected['GetOperationResult'] = op
        if bodies:
            choose = self.cast(obj, 'IChooseBodies')
            choose.SetChooseBodiesType(self.C3.ksManualEditing); choose.SetBodies(bodies)
        result = self.check(obj, obj.Update(), expected, rebuild=False)
        self.extrusion_result(obj, plan, result)
        result['direction_relative_to_sketch'] = direction
        result['object'] = self.object_summary(obj, 'extrusion')
        if observation is not None:
            result['checks'].append(self.boolean_geometry_check(*observation))
        return result
