"""Driving sketch dimensions: fixed geometry constraint before named variable."""
import math

from .errors import ToolError


class DimensionsMixin:
    def add_dimension(self, sketch_id, object_id, kind, variable, expression=None,
                      value=None, partner_id=None, offset=10):
        if expression is not None and value is not None:
            raise ToolError('Supply value or expression, not both', 'invalid_arguments')
        if expression is not None and not expression.strip():
            raise ToolError('Expression must not be empty', 'invalid_arguments')
        if value is not None and (value <= 0 or (kind == 'angle' and value >= 180)):
            raise ToolError('Positive dimension required; angles must be below 180 degrees', 'invalid_arguments')
        if (kind == 'angle') != bool(partner_id):
            raise ToolError('partner_id is required only for angle', 'invalid_arguments')
        root = self.context()[2]
        if not root.IsVariableNameValid(variable):
            raise ToolError('Invalid variable name', 'invalid_arguments')
        if self.cast(root, 'IFeature').GetVariableByName(False, False, variable):
            raise ToolError('Variable already exists; choose a new dimension variable name', 'already_exists')
        self.property_target(sketch_id, writable=True)
        self.clear_error()
        with self.edit(sketch_id) as (sketch, fragment, drawing):
            obj = self.resolve(object_id)
            partner = self.resolve(partner_id, 'ILineSegment') if partner_id else None
            symbols = self.cast(fragment.GetViewsAndLayersManager().GetViews().GetActiveView(), 'ISymbols2DContainer')
            if kind == 'length':
                obj = self.cast(obj, 'ILineSegment')
                length = obj.GetLength()
                if length <= 1e-9:
                    raise ToolError('Cannot dimension a zero-length line', 'invalid_arguments')
                x1, y1, x2, y2 = obj.GetX1(), obj.GetY1(), obj.GetX2(), obj.GetY2()
                dim = symbols.GetLineDimensions().Add()
                dim.SetX1(x1); dim.SetY1(y1); dim.SetX2(x2); dim.SetY2(y2)
                dim.SetX3((x1+x2)/2 - (y2-y1)/length*offset)
                dim.SetY3((y1+y2)/2 + (x2-x1)/length*offset)
                dim.SetOrientation(self.C.ksLinDParallel)
            elif kind == 'radius':
                if not isinstance(obj, (self.k.ICircle, self.k.IArc)):
                    raise ToolError('Radius requires a circle or arc', 'invalid_arguments')
                dim = symbols.GetRadialDimensions().Add()
                dim.SetBaseObject(obj); dim.SetXc(obj.GetXc()); dim.SetYc(obj.GetYc())
                dim.SetRadius(obj.GetRadius()); dim.SetAngle(45)
            elif kind == 'angle':
                obj = self.cast(obj, 'ILineSegment')
                # A deliberately narrow, verified construction: oriented rays
                # from the same start, positive counterclockwise angle < 180.
                if not (math.isclose(obj.GetX1(), partner.GetX1(), abs_tol=1e-7) and
                        math.isclose(obj.GetY1(), partner.GetY1(), abs_tol=1e-7)):
                    raise ToolError('Angle lines must share their start point', 'invalid_arguments')
                angle = (obj.GetAngle()-partner.GetAngle()) % 360
                if not 1e-7 < angle < 180-1e-7:
                    raise ToolError('Expected counterclockwise angle from partner to object between 0 and 180 degrees', 'invalid_arguments')
                dim = symbols.GetAngleDimensions().Add(self.C.ksDrADimension)
                dim.SetBaseObject1(partner); dim.SetBaseObject2(obj)
                dim.SetXc(obj.GetX1()); dim.SetYc(obj.GetY1()); dim.SetRadius(abs(offset))
                dim.SetAngle1(partner.GetAngle()); dim.SetAngle2(obj.GetAngle())
                dim.SetX1(partner.GetX2()); dim.SetY1(partner.GetY2())
                dim.SetX2(obj.GetX2()); dim.SetY2(obj.GetY2())
            else:
                raise ToolError('Unsupported dimension kind', 'invalid_arguments')
            if not dim.Update():
                raise ToolError('Cannot create dimension', details=self.error())
            dimension = self.object_summary(dim, 'dimension', sketch_id)
            if kind == 'length':
                # Explicit links avoid Associate() choosing nearby unrelated geometry.
                for index in (0, 1):
                    con = dim.NewConstraint(); con.SetConstraintType(self.C.ksCMergePoints)
                    con.SetIndex(index); con.SetPartners([obj]); con.SetPartnerIndex(index)
                    if not con.Create():
                        raise ToolError('Cannot associate dimension with line endpoints', details=dimension)
            fixed = dim.NewConstraint(); fixed.SetConstraintType(self.C.ksCFixedDim)
            if not fixed.Create():
                raise ToolError('Cannot create driving constraint; geometry may be overconstrained',
                                'constraint_failed', {'dimension': dimension, 'error': self.error()})
            named = dim.NewConstraint(); named.SetConstraintType(self.C.ksCDimWithVariable)
            named.SetVariable(variable)
            if not named.Create():
                raise ToolError('Cannot create dimension variable', 'constraint_failed',
                                {'dimension': dimension, 'error': self.error()})
        # Create() replaces any preassigned expression with the current size.
        # Bind the expression to the resulting 3D sketch variable after EndEdit.
        result = (self.set_variable(variable, object_id=sketch_id, expression=expression, value=value)
                  if expression is not None or value is not None else {'ok': True, 'checks': []})
        v = self.cast(self.resolve(sketch_id), 'IFeature').GetVariableByName(False, False, variable)
        info = self.variable_info(v)
        with self.edit(sketch_id, read_only=True) as (sketch, fragment, drawing):
            obj = self.resolve(object_id)
            if kind == 'angle':
                actual = (obj.GetAngle()-self.resolve(partner_id).GetAngle()) % 360
            else:
                actual = getattr(obj, 'GetLength' if kind == 'length' else 'GetRadius')()
            state = sketch.GetConstraintsState()
        matches = math.isclose(actual, info['value'], abs_tol=1e-6, rel_tol=1e-8)
        result['checks'].extend([
            {'check': 'driving_variable', 'status': 'failed' if info['information'] else 'passed'},
            {'check': 'geometry_dimension', 'status': 'passed' if matches else 'failed',
             'expected': info['value'], 'actual': actual, 'units': 'degrees' if kind == 'angle' else 'mm'},
            {'check': 'solver_state', 'status': 'failed' if state == self.C.ksStateUnresolvedRedundancy else 'observed', 'value': state}])
        result['ok'] &= matches and not info['information'] and state != self.C.ksStateUnresolvedRedundancy
        result.update(dimension=dimension, sketch_id=sketch_id, variable=info)
        return result
