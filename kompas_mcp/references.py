"""Native IDs are opaque strings; wrappers are a disposable, scoped cache."""
from .errors import ToolError


class ReferencesMixin:
    def clear_object_cache(self, document_id=None):
        """Release cached wrappers, retaining observations for current topology."""
        if document_id is None:
            self._wrappers.clear()
        else:
            for key in list(self._wrappers):
                if key[0] == document_id:
                    del self._wrappers[key]

    def _drop_context(self, document_id, sketch_id=None):
        for key in list(self._wrappers):
            if key[:2] == (document_id, sketch_id):
                del self._wrappers[key]

    def _prune_documents(self, live):
        for cache in (self._wrappers, self._topology):
            for key in list(cache):
                if key[0] not in live:
                    del cache[key]
        if self.selected not in live:
            self.selected = None

    def _specific_interface(self, obj):
        """Use the SDK's object type, without decoding the serialized native ID."""
        api = self.k.IKompasAPIObject(obj)
        if not api:
            return obj
        object_type = api.GetType()
        # Historical SDK enum names differ from Linux interface names here.
        aliases = {'Part7': 'Part', 'Body7': 'Body',
                   'ParametriticConstraint': 'ParametricConstraint',
                   'CutExtrusion': 'Extrusion', 'CutRotated': 'Rotated'}
        for name, value in vars(self.C).items():
            if name.startswith('ksObject') and value == object_type:
                suffix = name[len('ksObject'):]
                interface = getattr(self.k, 'I' + aliases.get(suffix, suffix), None)
                if interface:
                    if isinstance(obj, interface):
                        return obj
                    result = interface(api)
                    if result:
                        return result
        # A generic interface still supports operations which request an
        # explicit cast. Do not guess an unrelated specialized interface.
        model = self.k.IModelObject(api)
        if model:
            return model
        drawing = self.k.IDrawingObject(api)
        return drawing if drawing else api

    def _is_topology(self, obj):
        return (hasattr(obj, 'GetModelObjectType') and
                obj.GetModelObjectType() in (self.C3.o3d_face, self.C3.o3d_edge, self.C3.o3d_vertex))

    def remember(self, obj, sketch=None, topology=False):
        if not obj:
            raise ToolError('KsAPI returned a null object')
        doc = self.doc()
        if sketch is not None:
            if not self.edit_context or self.edit_context[0] != sketch:
                raise ToolError('Sketch element IDs require its active edit context', 'wrong_context')
            doc = self.edit_context[1]
        native_id = doc.GetObjectId(obj, None)
        if not native_id:
            # E.g. IParametricConstraint in Linux v25. Do not manufacture an ID
            # or retain an unaddressable wrapper just to populate a response.
            return None
        obj = self._specific_interface(obj)
        key = (self.selected, sketch, native_id)
        cached = self._wrappers.get(key)
        if (cached is None or type(cached) is not type(obj) or
                getattr(cached, 'reference', None) != getattr(obj, 'reference', None)):
            self._wrappers[key] = obj
        if topology or self._is_topology(obj):
            self._topology[key] = self.geometry_stamp()
        return native_id

    def resolve(self, object_id, interface=None, allow_invalid=False, refresh=False):
        if not isinstance(object_id, str) or not object_id:
            raise ToolError('Expected a nonempty native ID string', 'invalid_arguments')
        doc = self.doc()
        sketch = self.edit_context[0] if self.edit_context else None
        owner = self.edit_context[1] if self.edit_context else doc
        key = (self.selected, sketch, object_id)
        if key in self._topology:
            stamp = self._topology[key]
            if stamp is None or stamp != self.geometry_stamp():
                self._wrappers.pop(key, None)
                self._topology.pop(key, None)
                raise ToolError('Geometry changed; inspect faces/edges/vertices again', 'stale_reference')
        obj = None if refresh else self._wrappers.get(key)
        valid = obj is not None and (not hasattr(obj, 'IsValid') or obj.IsValid())
        if not valid:
            self._wrappers.pop(key, None)
            found = owner.FindObjectById(object_id, None)
            if not found:
                raise ToolError('Object not found in this document/sketch', 'stale_reference')
            obj = self._specific_interface(found)
            if self._is_topology(obj) and key not in self._topology:
                raise ToolError('Inspect faces/edges/vertices before using topology IDs', 'stale_reference')
            self._wrappers[key] = obj
            valid = not hasattr(obj, 'IsValid') or obj.IsValid()
        if not allow_invalid and not valid:
            self._wrappers.pop(key, None)
            raise ToolError('Object is no longer valid', 'stale_reference')
        return self.cast(obj, interface) if interface and not isinstance(
            obj, getattr(self.k, interface)) else obj

    def invalidate_geometry(self):
        if self._call_cache is not None:
            self._call_cache.pop('geometry_stamp', None)
            self._call_cache.pop('context', None)
        # Only explicitly observed topology is accepted by resolve(). Once
        # invalidated, a native ID alone cannot bypass the need for inspection.
        for key in list(self._topology):
            if key[0] == self.selected:
                del self._topology[key]
                self._wrappers.pop(key, None)

    def object_summary(self, obj, kind=None, sketch=None, topology=False):
        key = self.remember(obj, sketch=sketch, topology=topology)
        result = {'id': key, 'kind': kind or type(obj).__name__}
        if key is None:
            result.update(addressable=False,
                          note='KsAPI returned no native ID; this result cannot be used as object_id')
        if sketch is not None:
            result['sketch_id'] = sketch
        if hasattr(obj, 'GetName'):
            result['name'] = obj.GetName()
        return result
