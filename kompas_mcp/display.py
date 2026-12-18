"""Visibility readback and native selection, including temporary render cleanup."""
from contextlib import contextmanager
import sys
from .errors import ToolError

HIDE_FLAGS = {'planes': 'Planes', 'axes': 'Axis',
              'sketches': 'Sketches', 'origins': 'Places', 'surfaces': 'Surfaces',
              'curves': 'Curves', 'control_points': 'ControlPoints',
              'dimensions': 'Dimensions', 'designations': 'Designations', 'threads': 'Threads'}


class DisplayMixin:
    def visibility_flags(self):
        d3 = self.context()[1]
        return {key: not getattr(d3, 'IsHideAll'+suffix)() for key, suffix in HIDE_FLAGS.items()}

    def set_visibility(self, object_ids=None, visible=True, **flags):
        if set(flags)-set(HIDE_FLAGS):
            raise ToolError('Unknown visibility flag', 'invalid_arguments')
        doc, d3, part, model = self.context()
        objects = [(i, self.resolve(i, 'IModelObject')) for i in dict.fromkeys(object_ids or [])]
        rows = []
        for object_id, obj in objects:
            row = {'id': object_id, 'ok': False, 'requested_visible': visible}
            try:
                self.clear_error()
                row['native_return'] = d3.SetHiddenObjects([obj], visible)
                row['error'] = self.error()
            except Exception as exc:
                row['setter_unavailable'] = str(exc)
            try:
                row['hidden'] = obj.IsHidden()
                row['ok'] = row['hidden'] == (not visible)
                row['visible_state'] = obj.GetVisibleState()
                component = self.k.IPart(obj)
                if component:
                    row['staff_visible'] = component.IsStaffVisible()
            except Exception as exc:
                row['ok'] = False
                row['readback_unavailable'] = str(exc)
            rows.append(row)
        for key, show in flags.items():
            getattr(d3, 'SetHideAll'+HIDE_FLAGS[key])(not show)
        actual = self.visibility_flags()
        checks = [{'check': key, 'expected': show, 'actual': actual[key],
                   'status': 'passed' if actual[key] == show else 'failed'} for key, show in flags.items()]
        if objects or flags:
            doc.GetDocumentFrame().RefreshWindow()
        return {'ok': all(row['ok'] for row in rows) and all(c['status']=='passed' for c in checks),
                'objects': rows, 'global_visibility': actual, 'checks': checks,
                'note': 'Per-object visibility is read back, not inferred from SetHiddenObjects return. '
                        'Global hide flags, layers and ancestors can still hide an object.'}

    def selection_snapshot(self):
        manager = self.context()[1].GetSelectionManager()
        objects = manager.GetSelectedObjects() or []
        ids = [self.doc().GetObjectId(o, None) for o in objects]
        return manager, objects, ids

    def select_objects(self, object_ids=None, mode='replace'):
        if mode not in ('replace', 'add', 'remove', 'clear'):
            raise ToolError('Unknown selection mode', 'invalid_arguments')
        if mode == 'clear' and object_ids:
            raise ToolError('clear does not take object_ids', 'invalid_arguments')
        if mode != 'clear' and not object_ids:
            raise ToolError('object_ids required; use clear to clear selection', 'invalid_arguments')
        targets = [self.resolve(i) for i in dict.fromkeys(object_ids or [])]
        manager, before, previous_ids = self.selection_snapshot()
        wanted = set(object_ids or [])
        if mode == 'add': wanted |= set(previous_ids)
        elif mode == 'remove': wanted = set(previous_ids)-wanted
        elif mode == 'clear': wanted = set()
        returns = []
        if mode in ('replace', 'clear'): returns.append(manager.UnselectAll())
        if targets:
            returns.append((manager.Unselect if mode == 'remove' else manager.Select)(targets))
        _, selected, ids = self.selection_snapshot()
        matched = set(ids) == wanted
        return {'ok': matched, 'mode': mode, 'selected': [self.object_summary(o) for o in selected],
                'native_returns': returns, 'checks': [{'check': 'selection_readback',
                    'status': 'passed' if matched else 'failed', 'expected_ids': sorted(wanted, key=str), 'actual_ids': ids}]}

    @contextmanager
    def render_selection(self, clear):
        report = {'cleared': False, 'restored': None}
        if not clear:
            yield report
            return
        manager, previous, ids = self.selection_snapshot()
        try:
            if previous:
                manager.UnselectAll()
                if manager.GetSelectedObjects():
                    raise ToolError('Could not clear selection before rendering', 'selection_failed')
            report['cleared'] = True
            yield report
        finally:
            original_error = sys.exc_info()[1]
            try:
                manager.UnselectAll()
                if previous: manager.Select(previous)
                _, objects, actual = self.selection_snapshot()
                report['restored'] = set(actual) == set(ids)
                if not report['restored']:
                    raise RuntimeError('Selection readback does not match previous selection')
            except Exception as exc:
                raise ToolError('Could not restore selection after rendering', 'selection_restore_failed',
                                {'restoration_error': str(exc), 'render_error': str(original_error) if original_error else None}) from exc
