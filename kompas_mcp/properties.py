"""Convenience tools for native variables, material and appearance."""
import math
import re
from pathlib import Path

from .errors import ToolError


def color_to_native(color):
    if not isinstance(color, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
        raise ToolError('color must be #RRGGBB', 'invalid_arguments')
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return r | g << 8 | b << 16


def color_from_native(color):
    return '#%02X%02X%02X' % (color & 255, color >> 8 & 255, color >> 16 & 255)


class PropertiesMixin:
    def property_check(self, obj, rebuild=True):
        result = self.check(obj, obj.Update(), rebuild=rebuild)
        # Root-part Update may return False after an immediate property change.
        # Retain the return as an observation; callers MUST verify fresh values.
        result['checks'][0]['status'] = 'observed'
        result['checks'][0]['note'] = 'Property changes are verified by readback and, where requested, rebuild.'
        result['ok'] = not any(c['status'] == 'failed' for c in result['checks'])
        if result['error'] and result['error']['code']:
            result['ok'] = False
        return result

    def property_target(self, object_id=None, writable=False):
        doc, d3, part, model = self.context()
        obj = self.resolve(object_id, allow_invalid=True) if object_id else part
        if writable:
            if doc.IsReadOnly():
                raise ToolError('Selected document is read-only', 'read_only')
            feature = self.k.IFeature(obj)
            if feature and feature.GetState() & (0x1 | 0x40 | 0x1000 | 0x8000):
                raise ToolError('Object is locked or read-only', 'read_only')
        return obj

    @staticmethod
    def variable_info(v):
        return {'name': v.GetName(), 'value': v.GetValue(), 'expression': v.GetExpression(),
                'note': v.GetNote(), 'read_only': v.IsReadOnly(), 'external': v.IsExternal(),
                'information': v.IsInformation(),
                'type': v.GetVariableType(), 'parameter_note': v.GetParameterNote(),
                'link': {'document': v.GetLinkDocumentName(), 'variable': v.GetLinkVariableName()}}

    def list_variables(self, object_id=None, external_only=False, offset=0, limit=100):
        feature = self.cast(self.property_target(object_id), 'IFeature')
        total = feature.GetVariablesCount(external_only, False)
        rows = []
        for i in range(offset, min(total, offset + limit)):
            v = feature.GetVariable(external_only, False, i)
            if not v:
                raise ToolError('Variable disappeared; refresh list', 'stale_reference')
            rows.append(self.variable_info(v))
        return {'variables': rows, 'total': total,
                'next_offset': offset + limit if offset + limit < total else None,
                'units': 'native parameter units (normally mm/degrees); user variables may be dimensionless'}

    def set_variable(self, name, object_id=None, value=None, expression=None, create=False,
                     note=None, external=None, link=None):
        assignments = sum(x is not None for x in (value, expression, link))
        if assignments > 1 or (create and assignments != 1):
            raise ToolError('Supply one of value, expression or link; creation requires one', 'invalid_arguments')
        if not assignments and external is None and note is None:
            raise ToolError('Supply value, expression, link, external or note', 'invalid_arguments')
        if not name.strip() or (expression is not None and not expression.strip()):
            raise ToolError('Name and expression must not be empty', 'invalid_arguments')
        if link is not None:
            source = Path(link['document']).expanduser().resolve()
            if not source.is_file() or not link['variable'].strip():
                raise ToolError('Link requires an existing source document and variable name', 'invalid_arguments')
            link = {'document': str(source), 'variable': link['variable']}
        obj = self.property_target(object_id, writable=True)
        feature = self.cast(obj, 'IFeature')
        variable = feature.GetVariableByName(False, False, name)
        if variable and create:
            raise ToolError('Variable already exists; omit create to edit it', 'already_exists')
        if variable and variable.IsReadOnly():
            raise ToolError('Variable is read-only', 'read_only')
        # IsInformation is also true for user variables computed by a formula.
        # It does not by itself forbid replacing that formula. Let KsAPI validate
        # assignments; report native errors and verify the result below.
        owner = None
        if not variable:
            if not create:
                raise ToolError('Variable not found; use list_variables or explicitly create=true', 'not_found')
            owner = self.cast(obj, 'IPart')
            if not owner.IsVariableNameValid(name):
                raise ToolError('Invalid variable name', 'invalid_arguments')
        root_feature = self.cast(self.context()[2], 'IFeature')
        before_names = {v.GetName() for v in root_feature.GetVariables(False, False) or []} if expression is not None else set()
        setter_errors = []
        def assign(stage, action):
            self.clear_error()
            ok = action()
            error = self.error()
            if ok is False or (error and error['code']):
                setter_errors.append({'stage': stage, 'error': error, 'returned': ok})
            return ok
        self.clear_error()
        if not variable:
            variable = owner.AddVariable(name, value if value is not None else 0, note or '')
            if not variable:
                raise ToolError('Cannot create variable', details=self.error())
        if expression is not None:
            assign('expression', lambda: variable.SetExpression(expression))
        elif value is not None:
            # SetValue alone may leave an old formula active. Replace it explicitly.
            assign('expression', lambda: variable.SetExpression(format(value, '.17g')))
            assign('value', lambda: variable.SetValue(value))
        elif link is not None:
            assign('link', lambda: variable.SetLink(link['document'], link['variable']))
        if note is not None:
            assign('note', lambda: variable.SetNote(note))
        if external is not None:
            assign('external', lambda: variable.SetExternal(external))
        setter_error = setter_errors[0]['error'] if setter_errors else None
        model_obj = self.cast(obj, 'IModelObject')
        updated = model_obj.Update()
        rebuilt = self.context()[1].RebuildDocument()
        self.invalidate_geometry()
        result = {'ok': not setter_errors,
                  'checks': [{'check':'update','status':'observed','value':bool(updated)},
                             {'check':'rebuild','status':'observed','value':bool(rebuilt)}],
                  'setter_error': setter_error, 'setter_errors': setter_errors,
                  'error': self.error(), 'rebuild_ok': bool(rebuilt),
                  'note': 'ok verifies variable assignment, not model health or successful formula evaluation. See rebuild_ok and diagnostics separately.'}
        actual = feature.GetVariableByName(False, False, name)
        if not actual:
            result.update(ok=False, variable=None)
            return result
        row = self.variable_info(actual)
        same = True
        if assignments:
            if value is not None:
                same = math.isclose(row['value'], value, rel_tol=1e-8, abs_tol=1e-8)
            elif expression is not None:
                same = row['expression'].strip() == expression.strip()
            else:
                same = (row['link']['variable'] == link['variable'] and
                        Path(row['link']['document']).resolve() == Path(link['document']))
            result['checks'].append({'check': 'variable_readback', 'status': 'passed' if same else 'failed'})
        if note is not None:
            matches = row['note'] == note
            result['checks'].append({'check': 'note_readback', 'status': 'passed' if matches else 'failed'})
            same &= matches
        if external is not None:
            matches = row['external'] == external
            result['checks'].append({'check': 'external_readback', 'status': 'passed' if matches else 'failed'})
            same &= matches
        result['ok'] &= same
        result['variable'] = row
        if expression is not None:
            after_names = {v.GetName() for v in root_feature.GetVariables(False, False) or []}
            unexpected = sorted(after_names - before_names - {name})
            result['automatically_created_variables'] = unexpected
            result['checks'].append({'check': 'implicit_variables', 'status': 'failed' if unexpected else 'passed',
                                     'note': 'Unknown names may be auto-created by KOMPAS with default values. Create dependencies explicitly first.'})
            result['ok'] &= not unexpected
            result['checks'].append({'check': 'expression_evaluation', 'status': 'observed', 'value': row['value'],
                                     'note': 'Native evaluated value; not independently evaluated by the server.'})
        # Rebuild failures and pre-existing errors are model diagnostics, not
        # evidence that the independently checked variable assignment failed.
        result['diagnostics'] = self.diagnose_model()
        return result

    def material_interface(self, obj):
        part = self.k.IPart(obj)
        return part if part else self.cast(obj, 'IMassInertiaParam')

    def get_material(self, object_id=None):
        mat = self.material_interface(self.property_target(object_id))
        density = mat.GetDensity()
        return {'object_id': object_id, 'material': mat.GetMaterial(),
                'density_kg_m3': density * 1000,
                'native_density': density, 'native_density_unit': 'g/cm^3',
                'note': 'Linux v25 units verified on a 1000 mm^3 test cube; SDK text says g/mm^3 but disagrees with runtime.'}

    def set_material(self, material, density_kg_m3, object_id=None):
        if not material.strip():
            raise ToolError('Material name must not be empty', 'invalid_arguments')
        obj = self.property_target(object_id, writable=True)
        mat = self.material_interface(obj)
        model_obj = self.cast(obj, 'IModelObject')
        self.clear_error()
        accepted = mat.SetMaterial(material, density_kg_m3 / 1000)
        result = self.property_check(model_obj)
        actual = self.get_material(object_id)
        same = actual['material'] == material and math.isclose(actual['density_kg_m3'], density_kg_m3, rel_tol=1e-8, abs_tol=1e-6)
        result['checks'].extend([
            {'check': 'set_material', 'status': 'passed' if accepted else 'failed'},
            {'check': 'material_readback', 'status': 'passed' if same else 'failed',
             'expected': {'material': material, 'density_kg_m3': density_kg_m3}, 'actual': actual}])
        result['ok'] &= bool(accepted) and same
        result['material'] = actual
        if not same:
            result['note'] = 'Material was not confirmed by readback. Linux v25 body-level getters may retain inherited values; changes may have occurred. Do not treat this as a verified assignment.'
        return result

    def get_appearance(self, object_id=None):
        return self.appearance_info(self.property_target(object_id), object_id)

    def appearance_info(self, obj, object_id=None):
        color = self.cast(obj, 'IColorParam')
        native = color.GetColor()
        modes = {-1: 'unknown', 0: 'own', 1: 'owner', 2: 'source', 3: 'layer'}
        result = {'object_id': object_id, 'color': color_from_native(native),
                  'color_native': native, 'color_mode': modes.get(color.GetUseColor(), 'unknown'),
                  'transparency': color.GetTransparency()}
        for prop in ('Ambient', 'Diffuse', 'Specularity', 'Shininess', 'Emission'):
            result[prop.lower()] = getattr(color, 'Get' + prop)()
        result['note'] = 'Stored settings; inherited colors and view settings can change the rendered appearance.'
        return result

    def set_appearance(self, object_id=None, color=None, transparency=None, color_mode=None):
        if color is None and transparency is None and color_mode is None:
            raise ToolError('Supply color, transparency or color_mode', 'invalid_arguments')
        native = color_to_native(color) if color is not None else None
        if color_mode not in (None, 'own') and (color is not None or transparency is not None):
            raise ToolError('Explicit appearance requires color_mode=own', 'invalid_arguments')
        obj = self.property_target(object_id, writable=True)
        params = self.cast(obj, 'IColorParam')
        model_obj = self.cast(obj, 'IModelObject')
        mode = color_mode or 'own'
        self.clear_error()
        params.SetUseColor({'own': 0, 'owner': 1, 'source': 2, 'layer': 3}[mode])
        if native is not None:
            params.SetColor(native)
        if transparency is not None:
            params.SetTransparency(transparency)
        result = self.property_check(model_obj, rebuild=False)
        actual = self.appearance_info(obj, object_id)
        expected = {'color_mode': mode}
        if color is not None:
            expected['color'] = color.upper()
        if transparency is not None:
            expected['transparency'] = transparency
        for key, value in expected.items():
            if key == 'color_mode' and actual[key] == 'unknown' and object_id is None and value == 'own' and (color is not None or transparency is not None):
                result['checks'].append({'check': 'color_mode_readback', 'status': 'unavailable',
                                         'note': 'Root part reports useColorUnknown; own color and transparency are verified separately.'})
                continue
            same = math.isclose(actual[key], value, abs_tol=1e-8) if isinstance(value, (int, float)) else actual[key] == value
            result['checks'].append({'check': key + '_readback', 'status': 'passed' if same else 'failed', 'expected': value, 'actual': actual[key]})
            result['ok'] &= same
        self.doc().GetDocumentFrame().RefreshWindow()
        result['appearance'] = actual
        return result
