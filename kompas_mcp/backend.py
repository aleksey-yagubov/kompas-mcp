"""All KsAPI access belongs to the server's one CAD worker thread."""
import ast
import base64
from contextlib import contextmanager, redirect_stdout, redirect_stderr
import importlib
import hashlib
import json
import io
import math
from pathlib import Path
import struct
import sys
import traceback

from .errors import ToolError
from .diagnostics import DiagnosticsMixin
from .properties import PropertiesMixin
from .references import ReferencesMixin
from .dimensions import DimensionsMixin
from .meshes import MeshesMixin
from .extrusions import ExtrusionsMixin
from .display import DisplayMixin


def png_content(data):
    data = bytes(data)
    if len(data) < 24 or data[:8] != b'\x89PNG\r\n\x1a\n' or data[12:16] != b'IHDR':
        raise ToolError('KsAPI did not return PNG', 'invalid_image')
    width, height = struct.unpack('>II', data[16:24])
    return {'type': 'image', 'mimeType': 'image/png', 'data': base64.b64encode(data).decode('ascii')}, width, height


class Backend(ReferencesMixin, PropertiesMixin, DiagnosticsMixin, DimensionsMixin, MeshesMixin, ExtrusionsMixin, DisplayMixin):
    def __init__(self, bin_dir):
        self.bin_dir = Path(bin_dir).expanduser().resolve()
        self.app = self.k = self.C = self.C3 = None
        self.selected = None; self._wrappers = {}; self._topology = {}
        self.namespace = {}
        self.edit_context = None
        self._call_cache = None

    @contextmanager
    def tool_call(self):
        # Reuse document wrappers only within one serialized tool call.
        # The next call must observe documents closed/opened through the GUI.
        self._call_cache = {}
        try:
            yield
        finally:
            self._call_cache = None

    def connect(self):
        if self.app is not None:
            return self.app
        if not (self.bin_dir / 'ksapi.py').is_file():
            raise ToolError(f'KsAPI not found at {self.bin_dir}; pass its directory with --kompas-bin', 'not_connected')
        sys.path.insert(0, str(self.bin_dir))
        self.k = importlib.import_module('ksapi')
        self.C = importlib.import_module('constants').constants
        self.C3 = importlib.import_module('constants3d').constants
        self.app = self.k.GetKompas()
        if not self.app:
            self.app = None
            raise ToolError('Start KOMPAS first; server never launches it automatically', 'not_connected')
        return self.app

    def cast(self, obj, interface):
        cls = getattr(self.k, interface)
        if isinstance(obj, cls):
            return obj
        result = cls(obj)
        if not result:
            raise ToolError(f'Object does not support {interface}', 'unsupported_interface')
        return result

    def refresh_documents(self):
        collection = self.connect().GetDocuments()
        current = {}
        for i in range(collection.GetCount()):
            doc = collection.GetItem(i)
            current[str(doc.reference)] = doc
        self._prune_documents(current)
        if self._call_cache is not None:
            self._call_cache['documents'] = current
            self._call_cache.pop('context', None)
            self._call_cache.pop('geometry_stamp', None)
        return current

    def doc_info(self, key, d):
        return {'id': key, 'name': d.GetName(), 'path': d.GetFullPath(), 'type': d.GetDocumentType(),
                'active': d.IsActive(), 'changed': d.IsChanged(), 'read_only': d.IsReadOnly()}

    def status(self):
        try:
            current = self.refresh_documents()
            return {'connected': True, 'documents': [self.doc_info(key,d) for key,d in current.items()],
                    'selected': self.selected, 'bin': str(self.bin_dir)}
        except ToolError as e:
            return {'connected': False, 'error': str(e)}

    def select_document(self, document_id):
        documents = self.refresh_documents()
        if document_id not in documents:
            raise ToolError('Unknown document reference; call status first', 'not_found')
        self.selected = document_id
        return self.doc_info(document_id, documents[document_id])

    def doc(self):
        documents = self._call_cache.get('documents') if self._call_cache is not None else None
        if documents is None or self.selected not in documents:
            documents = self.refresh_documents()
        if self.selected is None:
            raise ToolError('Choose a document explicitly with select_document', 'no_document')
        return documents[self.selected]

    def context(self):
        doc = self.doc()
        cached = self._call_cache.get('context') if self._call_cache is not None else None
        if cached is not None and cached[0] == self.selected:
            return cached[1]
        if doc.GetDocumentType() not in (4,5):
            raise ToolError('A part or assembly document is required', 'wrong_document_type')
        d3 = self.cast(doc, 'IKompasDocument3D'); part = d3.GetTopPart()
        context = doc, d3, part, part.GetModelContainer()
        if self._call_cache is not None:
            self._call_cache['context'] = (self.selected, context)
        return context

    def add_document(self, kind='part'):
        app=self.connect(); d=app.GetDocuments().AddWithDefaultSettings(4 if kind=='part' else 5, True)
        if not d:raise ToolError('Cannot create document')
        self.selected=str(d.reference)
        return self.doc_info(self.selected,d)

    def open_document(self, path, read_only=False):
        path=str(Path(path).expanduser().resolve())
        if not Path(path).is_file():raise ToolError('File not found','not_found')
        for key,d in self.refresh_documents().items():
            if d.GetFullPath()==path:
                self.selected=key
                return self.doc_info(key,d)
        d=self.app.GetDocuments().Open(path,True,read_only)
        if not d:raise ToolError('Cannot open document')
        self.selected=str(d.reference)
        return self.doc_info(self.selected,d)

    def save_document(self, path=None, overwrite=False):
        doc=self.doc()
        if path:
            dest=Path(path).expanduser().resolve()
            if dest.exists() and not overwrite and str(dest)!=doc.GetFullPath():
                raise ToolError('Destination exists; pass overwrite=true','destination_exists')
            if not dest.parent.is_dir():raise ToolError('Destination directory does not exist')
            ok=doc.SaveAs(str(dest))
        else:
            if not doc.GetFullPath():raise ToolError('Unsaved document requires path')
            ok=doc.Save()
        return {'ok':bool(ok),'path':doc.GetFullPath(),'changed':doc.IsChanged()}

    def close_document(self, discard_changes=False):
        d=self.doc()
        if d.IsChanged() and not discard_changes:
            raise ToolError('Save first or explicitly discard_changes=true','unsaved_changes')
        ok=d.Close(self.C.kdDoNotSaveChanges)
        if ok:self.refresh_documents()
        return {'ok':bool(ok)}

    def geometry_stamp(self):
        cached = self._call_cache.get('geometry_stamp') if self._call_cache is not None else None
        if cached is not None and cached[0] == self.selected:
            return cached[1]
        doc,d3,part,model=self.context()
        last=d3.GetLastFeature()
        stamp=(last.GetLabel(),last.GetUpdateStamp()) if last else None
        if self._call_cache is not None:
            self._call_cache['geometry_stamp']=(self.selected,stamp)
        return stamp

    def inspect(self, collection='features', object_id=None, offset=0, limit=50, sketch_id=None):
        if sketch_id is not None and self.edit_context is None:
            if object_id is None:
                raise ToolError('sketch_id requires object_id; use sketch_elements for listing')
            with self.edit(sketch_id,read_only=True):
                return self.inspect(collection,object_id,offset,limit)
        doc,d3,part,model=self.context()
        if object_id:
            obj=self.resolve(object_id,allow_invalid=True)
            result={'id':object_id,'kind':type(obj).__name__,'parameters':{}}
            getters=['GetName','IsValid','GetModelObjectType','GetDrawingObjectType','GetConstraintType',
                     'GetX1','GetY1','GetX2','GetY2','GetXc','GetYc','GetRadius','GetWidth','GetHeight','GetLength','GetAngle',
                     'GetOffset','GetDirection','GetRadius1','GetDistance1','GetDistance2','GetConstraintValue','IsFixed',
                     'GetPoints','GetPointsCount','IsClosed','GetStyle']
            for name in getters:
                if hasattr(obj,name):
                    try:result['parameters'][name]=getattr(obj,name)()
                    except Exception as e:result['parameters'][name]={'unavailable':str(e)}
            if hasattr(obj,'GetDepth'):result['parameters']['depth_mm']=obj.GetDepth(obj.GetDirection()!=1)
            if hasattr(obj,'GetExtrusionType'):result['parameters']['extrusion']=self.extrusion_settings(obj)
            if hasattr(obj,'GetPlacement'):result['parameters']['matrix']=obj.GetPlacement().GetMatrix3D()
            return result
        if collection=='components':
            items=part.GetParts();total=items.GetCount()
            objects=[self.cast(items.GetItem(i),'IPart') for i in range(offset,min(total,offset+limit))]
        elif collection=='features':
            pending=list(reversed(self.cast(part,'IFeature').GetSubFeatures(0,True,True) or []))
            seen=set();objects=[];total=0
            while pending:
                feature=self.cast(pending.pop(),'IFeature')
                if feature.reference in seen:continue
                seen.add(feature.reference)
                if offset<=total<offset+limit:objects.append(self._specific_interface(feature))
                total+=1
                pending.extend(reversed(feature.GetSubFeatures(0,True,True) or []))
        elif collection=='selection':objects=d3.GetSelectionManager().GetSelectedObjects() or []
        elif collection=='bodies':
            objects=self.cast(part,'IFeature').GetResultBodies() or []
        elif collection=='meshes':
            objects=model.GetObjects(self.C3.o3d_MeshObject3D) or []
        elif collection in ('faces','edges','vertices'):
            typ={'faces':self.C3.o3d_face,'edges':self.C3.o3d_edge,'vertices':self.C3.o3d_vertex}[collection]
            objects=model.GetObjects(typ) or []
            if collection=='edges':
                objects=[o for o in objects if not self.cast(o,'IEdge').IsSketchEdge()]
            if collection=='vertices':
                objects=[o for o in objects if not self.cast(o,'IVertex').IsSketchVertex()]
        else:raise ToolError('Unknown collection')
        if collection not in ('components','features'):
            total=len(objects);objects=objects[offset:offset+limit]
        interfaces={'faces':'IFace','edges':'IEdge','vertices':'IVertex','bodies':'IBody','components':'IPart','meshes':'IMeshObject3D'}
        result=[]
        for obj in objects:
            if collection in interfaces:obj=self.cast(obj,interfaces[collection])
            row=self.object_summary(obj,topology=collection in ('faces','edges','vertices'))
            if collection=='faces':row.update(planar=obj.IsPlanar(),area_mm2=obj.GetArea(self.C.ksLUnMM))
            if collection=='edges':row.update(straight=obj.IsStraight(),endpoints=[obj.GetPoint(True,0,0,0),obj.GetPoint(False,0,0,0)])
            if collection=='vertices':
                point=obj.GetPoint(0,0,0)
                row.update(point_mm=list(point[1:]) if point[0] else None)
            if collection=='meshes':row.update(geometry_type='polygonal_mesh',display_grid=obj.IsDisplayGrid(),
                note='Not an exact body. Empty inspect(bodies) does not mean the document has no geometry.')
            result.append(row)
        result={'objects':result,'total':total,'next_offset':offset+limit if offset+limit<total else None}
        if collection=='features':result['scope']='native operation tree, including nested/hidden nodes; root part excluded'
        return result

    def measurements(self, object_id=None):
        doc,d3,part,model=self.context();obj=self.resolve(object_id) if object_id else part
        result={'object_id':object_id,'units':{'length':'mm'}}
        try:
            if hasattr(obj,'GetGabarit'):
                box=obj.GetGabarit(False,False,0,0,0,0,0,0) if isinstance(obj,self.k.IPart) else obj.GetGabarit(0,0,0,0,0,0)
                valid=box[0] and all(math.isfinite(x) and abs(x)<1e100 for x in box[1:]) and all(box[i+1]<=box[i+4] for i in range(3))
                if valid:
                    result['bounds']=list(box)
                    result['size_mm']=[box[i+4]-box[i+1] for i in range(3)]
                else:result['bounds_unavailable']='Native API returned empty or invalid bounds; no size can be inferred.'
        except Exception as e:result['bounds_unavailable']=str(e)
        result['mass_calculation']=False
        result['units'].update(volume='mm^3',mass='g',area='mm^2')
        try:
            # For the whole document, calculate only the bodies whose values
            # are returned. A root-part calculation would be discarded.
            targets=(self.cast(part,'IFeature').GetResultBodies() or []) if object_id is None else [obj]
            if not targets:raise ToolError('No exact result bodies; polygonal meshes require separate measurements.')
            totals={'volume':0,'mass':0,'area':0}
            for target in targets:
                mass=self.cast(target,'IMassInertiaParam')
                mass.SetLengthUnits(self.C.ksLUnMM);mass.SetMassUnits(self.C.ksMUnGR)
                if not mass.Calculate():raise ToolError('Mass calculation failed')
                totals['volume']+=mass.GetVolume();totals['mass']+=mass.GetMass();totals['area']+=mass.GetArea()
                if 'length_unit_enum' not in result:
                    result['length_unit_enum']=mass.GetLengthUnits();result['mass_unit_enum']=mass.GetMassUnits()
            result.update(totals);result['mass_calculation']=True
            if object_id is None:
                result['measurement_source']='current_result_bodies';result['body_count']=len(targets)
        except Exception as e:result['mass_unavailable']=str(e)
        result['mass_properties_verification']='reported_by_api; may be cached after boolean operations'
        return result

    def geometry_signature(self, bodies=None):
        if bodies is None:
            faces=self.context()[3].GetObjects(self.C3.o3d_face) or []
        else:
            faces=(face for body in bodies
                   for face in self.cast(body,'IFeature').GetModelObjects([self.C3.o3d_face]) or [])
        rows=[]
        for raw in faces:
            face=self.cast(raw,'IFace')
            u=(face.GetParamUMin()+face.GetParamUMax())/2
            v=(face.GetParamVMin()+face.GetParamVMax())/2
            point=face.GetPoint(u,v,0,0,0)
            rows.append([face.GetSurface3DType(),round(face.GetArea(self.C.ksLUnMM),7),
                         *[round(x,7) for x in point[-3:]]])
        rows.sort()
        return {'faces':len(rows),'signature':hashlib.sha256(json.dumps(rows).encode()).hexdigest()}

    def boolean_geometry_before(self, bodies):
        selected={body.GetFinalBodyId() for body in bodies}
        current=self.cast(self.context()[2],'IFeature').GetResultBodies() or []
        targets=[];unaffected=set()
        for body in current:
            body_id=body.GetBodyId()
            if body_id in selected:targets.append(body)
            else:unaffected.add(body_id)
        return self.geometry_signature(targets),unaffected

    def boolean_geometry_check(self, before, unaffected):
        # A cut may return no operation result bodies; a union can replace
        # several targets with one new body. Read the current document bodies
        # and exclude untouched IDs instead of reusing consumed wrappers.
        bodies=self.cast(self.context()[2],'IFeature').GetResultBodies() or []
        after=self.geometry_signature([body for body in bodies if body.GetBodyId() not in unaffected])
        return {'check':'geometry_changed','status':'observed',
                'value':before['signature']!=after['signature'],'before':before,'after':after,
                'scope':'target bodies and their operation results',
                'note':'Coarse face signature; equality or difference alone does not establish operation success.'}

    def error(self):
        e=self.app.GetKompasError()
        return {'code':e.GetCode(),'description':e.GetDescription(),'is_3d':e.IsError3D(),
                'scope':'application_last_error; may be unrelated to this feature'} if e else None

    def clear_error(self):
        e=self.app.GetKompasError()
        if e:e.Clear()

    def check(self, obj, updated, expected=None, rebuild=True):
        checks=[{'check':'update','status':'passed' if updated else 'failed','value':updated}]
        if rebuild:
            rebuilt=self.context()[1].RebuildDocument()
            checks.append({'check':'rebuild','status':'passed' if rebuilt else 'failed','value':rebuilt})
        self.invalidate_geometry()
        feature=obj if isinstance(obj,self.k.IFeature) else self.k.IFeature(obj)
        if feature:
            diagnostic=self.feature_diagnostic(feature)
            checks.append({'check':'valid','status':'passed' if diagnostic['valid'] else 'failed'})
            checks.append({'check':'feature_error','status':'failed' if diagnostic['code'] else 'passed',
                           **diagnostic})
        else:
            if hasattr(obj,'IsValid'):checks.append({'check':'valid','status':'passed' if obj.IsValid() else 'failed'})
            checks.append({'check':'feature_error','status':'unavailable'})
        for name,value in (expected or {}).items():
            getter,args=(name,()) if isinstance(name,str) else (name[0],name[1:])
            actual=getattr(obj,getter)(*args)
            same=math.isclose(actual,value,abs_tol=1e-6,rel_tol=1e-8) if type(value) in (float,int) else actual==value
            checks.append({'check':getter,'status':'passed' if same else 'failed','expected':value,'actual':actual})
        return {'ok':not any(c['status']=='failed' for c in checks),'checks':checks,'error':self.error()}

    def rebuild(self):
        ok=self.context()[1].RebuildDocument();self.invalidate_geometry()
        return {'ok':bool(ok),'error':self.error()}

    def create_sketch(self, name, plane='XOY', offset=0, face_id=None):
        doc,d3,part,model=self.context()
        support=self.resolve(face_id,'IModelObject') if face_id else part.GetDefaultObject(getattr(self.C3,'o3d_plane'+plane))
        if offset:
            planes=self.cast(part,'IAuxiliaryGeomContainer').GetPlanes3D()
            support_offset=self.cast(planes.Add(self.C3.ksPlaneOffset),'IPlane3DByOffset')
            support_offset.SetName(name+' / offset plane');support_offset.SetBasePlane(support)
            support_offset.SetOffset(abs(offset));support_offset.SetDirection(offset>=0)
            if not support_offset.Update():raise ToolError('Offset plane construction failed',details=self.error())
            support=support_offset
        sketch=model.GetSketchs().Add();sketch.SetName(name);sketch.SetPlane(support)
        updated=sketch.Update();result=self.check(sketch,updated,rebuild=False)
        result['object']=self.object_summary(sketch,'sketch')
        result['origin_world_mm']=list(sketch.GetPoint3D(0,0,0,0,0)[-3:])
        origin=result['origin_world_mm']
        result['local_axes_world']={axis:[a-b for a,b in zip(sketch.GetPoint3D(x,y,0,0,0)[-3:],origin)] for axis,x,y in [('x',1,0),('y',0,1)]}
        return result

    def sketch_coordinates(self, sketch_id, point, to_world=True):
        sketch=self.resolve(sketch_id,'ISketch')
        result=sketch.GetPoint3D(point[0],point[1],0,0,0) if to_world else sketch.GetPointProjectionToXY(*point,0,0)
        return {'ok':bool(result[0]),'point':list(result[1:]),'coordinate_system':'world' if to_world else 'sketch','units':'mm'}

    @contextmanager
    def edit(self, sketch_id, read_only=False):
        if self.edit_context:raise ToolError('Nested sketch editing is not supported')
        sketch=self.resolve(sketch_id,'ISketch');fragment=sketch.BeginEdit(read_only)
        if not fragment:raise ToolError('Cannot enter sketch edit mode')
        self.edit_context=(sketch_id,fragment)
        try:yield sketch,fragment,self.cast(fragment.GetViewsAndLayersManager().GetViews().GetActiveView(),'IDrawingContainer')
        finally:
            self.edit_context=None
            try:
                if not sketch.EndEdit():
                    raise ToolError('Cannot finish sketch editing; changes may have occurred',
                                    'sketch_end_edit_failed',{'sketch_id':sketch_id,'error':self.error()})
            finally:
                self._drop_context(self.selected,sketch_id)
                if not read_only:self.invalidate_geometry()

    def sketch_elements(self, sketch_id):
        with self.edit(sketch_id,read_only=True) as (sketch,fragment,drawing):
            objects=[]
            kinds={'ILineSegment':'line','ICircle':'circle','IArc':'arc','IRectangle':'rectangle',
                   'IPolyLine2D':'polyline','IRadialDimension':'dimension'}
            for raw in drawing.GetObjects([self.C.ksAllObj]) or []:
                obj=self._specific_interface(raw)
                row=self.object_summary(obj,kinds.get(type(obj).__name__,type(obj).__name__),sketch_id)
                row['drawing_object_type']=raw.GetDrawingObjectType()
                row['constraints']=[]
                for con in raw.GetConstraints() or []:
                    constraint=self.object_summary(con,'constraint',sketch_id)
                    constraint.update(type=con.GetConstraintType(),valid=con.IsValid(),
                        point_index=con.GetIndex(),partner_index=con.GetPartnerIndex(),
                        segment_index=con.GetSegmentIndex(),partner_segment_index=con.GetPartnerSegmentIndex(),
                        value=con.GetConstraintValue(),expression=con.GetExpression(),variable=con.GetVariable(),
                        partners=[self.object_summary(p,sketch=sketch_id) for p in con.GetPartners() or []])
                    row['constraints'].append(constraint)
                objects.append(row)
            return {'objects':objects,'constraints_state':sketch.GetConstraintsState(),
                    'constraint_type_doc':'api/ksconstrainttypeenum.md'}

    def line_style(self, style=None, default=None):
        if style is not None and (type(style) is not int or style < -1):
            raise ToolError('style must be a native line style integer >= -1', 'invalid_arguments')
        return style if style is not None else default

    def draw(self, sketch_id, kind, parameters, style=None):
        style=self.line_style(style,self.C.ksCSNormal)
        specs={
          'line':('GetLineSegments',{'x1':'X1','y1':'Y1','x2':'X2','y2':'Y2'}),
          'circle':('GetCircles',{'x':'Xc','y':'Yc','radius':'Radius'}),
          'rectangle':('GetRectangles',{'x':'X','y':'Y','width':'Width','height':'Height'}),
          'arc':('GetArcs',{'x':'Xc','y':'Yc','radius':'Radius','start_angle':'Angle1','end_angle':'Angle2'})}
        if kind not in specs:raise ToolError('Unknown sketch primitive')
        get,fields=specs[kind]
        if set(parameters)!=set(fields):raise ToolError('Expected parameters: '+', '.join(fields),'invalid_arguments')
        if any(type(v) not in (int,float) or not math.isfinite(v) for v in parameters.values()):raise ToolError('Coordinates must be finite numbers','invalid_arguments')
        for field in ('radius','width','height'):
            if field in parameters and parameters[field]<=0:raise ToolError(f'{field} must be positive','invalid_arguments')
        with self.edit(sketch_id) as (sketch,fragment,drawing):
            obj=getattr(drawing,get)().Add();obj.SetStyle(style)
            for key,field in fields.items():getattr(obj,'Set'+field)(parameters[key])
            ok=obj.Update()
            checks=[{'check':'update','status':'passed' if ok else 'failed'},
                    {'check':'style','status':'passed' if obj.GetStyle()==style else 'failed','expected':style,'actual':obj.GetStyle()}]
            for key,field in fields.items():
                actual=getattr(obj,'Get'+field)()
                checks.append({'check':key,'expected':parameters[key],'actual':actual,'status':'passed' if math.isclose(actual,parameters[key],abs_tol=1e-6) else 'failed'})
            return {'ok':all(c['status']=='passed' for c in checks),'object':self.object_summary(obj,kind,sketch_id),'checks':checks}

    def _polyline_points(self, points):
        if not isinstance(points,(list,tuple)) or len(points)<2:
            raise ToolError('At least two XY points required','invalid_arguments')
        if any(not isinstance(p,(list,tuple)) or len(p)!=2 for p in points):
            raise ToolError('Each point must contain X and Y','invalid_arguments')
        coordinates=[v for p in points for v in p]
        if any(type(v) not in (int,float) or not math.isfinite(v) for v in coordinates):
            raise ToolError('Coordinates must be finite numbers','invalid_arguments')
        return coordinates

    def draw_polyline(self, sketch_id, points, closed=False, style=None):
        style=self.line_style(style,self.C.ksCSNormal)
        coordinates=self._polyline_points(points)
        with self.edit(sketch_id) as (sketch,fragment,drawing):
            obj=drawing.GetPolyLines2D().Add();obj.SetStyle(style)
            obj.SetPoints(coordinates);obj.SetClosed(closed)
            updated=obj.Update();actual=obj.GetPoints();actual_closed=obj.IsClosed()
            same=len(actual)==len(coordinates) and all(math.isclose(a,b,abs_tol=1e-6) for a,b in zip(actual,coordinates))
            checks=[{'check':'update','status':'passed' if updated else 'failed'},
                    {'check':'style','status':'passed' if obj.GetStyle()==style else 'failed','expected':style,'actual':obj.GetStyle()},
                    {'check':'points','status':'passed' if same else 'failed','expected':coordinates,'actual':actual},
                    {'check':'closed','status':'passed' if actual_closed==closed else 'failed','expected':closed,'actual':actual_closed}]
            return {'ok':all(c['status']=='passed' for c in checks),'object':self.object_summary(obj,'polyline',sketch_id),'checks':checks}

    def edit_element(self, object_id, sketch_id, parameters=None, delete=False, style=None):
        style=self.line_style(style)
        if delete and (parameters or style is not None):
            raise ToolError('delete cannot be combined with edits', 'invalid_arguments')
        with self.edit(sketch_id):
            obj=self.resolve(object_id)
            if delete:return {'ok':bool(obj.Delete())}
            if isinstance(obj,self.k.IPolyLine2D):
                parameters=parameters or {}
                if set(parameters)-{'points','closed'}:
                    raise ToolError('Polyline parameters: points, closed','invalid_arguments')
                if 'closed' in parameters and type(parameters['closed']) is not bool:
                    raise ToolError('closed must be boolean','invalid_arguments')
                expected={}
                if style is not None:obj.SetStyle(style);expected['GetStyle']=style
                if 'points' in parameters:expected['GetPoints']=self._polyline_points(parameters['points'])
                if 'closed' in parameters:expected['IsClosed']=parameters['closed']
                if 'GetPoints' in expected:obj.SetPoints(expected['GetPoints'])
                if 'IsClosed' in expected:obj.SetClosed(expected['IsClosed'])
                return self.check(obj,obj.Update(),expected,rebuild=False)
            allowed={'x1':'X1','y1':'Y1','x2':'X2','y2':'Y2','x':'Xc' if isinstance(obj,(self.k.ICircle,self.k.IArc)) else 'X','y':'Yc' if isinstance(obj,(self.k.ICircle,self.k.IArc)) else 'Y','radius':'Radius','width':'Width','height':'Height','start_angle':'Angle1','end_angle':'Angle2'}
            for key,value in (parameters or {}).items():
                if key not in allowed or not hasattr(obj,'Set'+allowed[key]):raise ToolError('Unsupported element parameter '+key)
                if type(value) not in (int,float) or not math.isfinite(value):raise ToolError('Expected finite number')
            expected={}
            if style is not None:obj.SetStyle(style);expected['GetStyle']=style
            for key,value in (parameters or {}).items():getattr(obj,'Set'+allowed[key])(value)
            expected.update({'Get'+allowed[k]:v for k,v in (parameters or {}).items()})
            return self.check(obj,obj.Update(),expected,rebuild=False)

    def operation_bodies(self, operation, body_ids):
        if operation=='new':
            if body_ids:raise ToolError('New body does not take target body_ids','invalid_arguments')
            return []
        bodies=[self.resolve(x,'IBody') for x in body_ids] if body_ids else self.cast(self.context()[2],'IFeature').GetResultBodies() or []
        if not bodies:raise ToolError('Boolean operation requires an existing body','invalid_arguments')
        if not body_ids and len(bodies)>1:
            raise ToolError('Multiple bodies: inspect bodies and supply explicit body_ids','invalid_arguments')
        return bodies

    def revolve(self, sketch_id, axis_id, angle, name, operation='new', reverse=False, body_ids=None):
        doc,d3,part,model=self.context()
        sketch=self.resolve(sketch_id,'ISketch');axis=self.resolve(axis_id)
        bodies=self.operation_bodies(operation,body_ids)
        observation=self.boolean_geometry_before(bodies) if operation!='new' else None
        obj=model.GetRotateds().Add(self.C3.o3d_baseRotated)
        obj.SetName(name);obj.SetProfile(sketch);obj.SetAxis(axis);obj.SetOperationResult({'new':1,'union':0,'cut':2}[operation]);obj.SetDirection(int(reverse));obj.SetAngle(not reverse,angle);obj.SetRotatedType(not reverse,0)
        if bodies:
            choose=self.cast(obj,'IChooseBodies');choose.SetChooseBodiesType(self.C3.ksManualEditing);choose.SetBodies(bodies)
        result=self.check(obj,obj.Update(),{('GetAngle',not reverse):angle,'GetOperationResult':{'new':1,'union':0,'cut':2}[operation]},rebuild=False)
        if observation is not None:
            result['checks'].append(self.boolean_geometry_check(*observation))
        result['object']=self.object_summary(obj,'revolve');return result

    def edge_feature(self, kind, edges, size, name):
        doc,d3,part,model=self.context();objects=[self.resolve(e,'IModelObject') for e in edges]
        obj=(model.GetFillets() if kind=='fillet' else model.GetChamfers()).Add();obj.SetName(name);obj.SetBaseObjects(objects)
        if kind=='fillet':obj.SetRadius1(size);expected={'GetRadius1':size}
        else:obj.SetDistance1(size);obj.SetDistance2(size);expected={'GetDistance1':size,'GetDistance2':size}
        result=self.check(obj,obj.Update(),expected,rebuild=False);result['object']=self.object_summary(obj,kind);return result

    def change_feature(self, object_id, depth=None, name=None, excluded=None, delete=False,
                       end_type=None, depth_object_id=None, direction=None, second=None):
        obj=self.resolve(object_id,allow_invalid=True);feature=self.k.IFeature(obj)
        if delete:
            if not feature:raise ToolError('Object has no feature interface')
            ok=feature.Delete()
            self.clear_object_cache(self.selected)
            self.invalidate_geometry()
            return {'ok':bool(ok),'deleted':object_id}
        expected={};plan=None
        if any(x is not None for x in (depth,end_type,depth_object_id,direction,second)):
            obj=self.cast(obj,'IExtrusion')
            current=self.extrusion_settings(obj)
            selected_direction=direction or current['direction']
            mode=end_type or current['primary']['end_type']
            distance=depth if depth is not None else (current['primary'].get('depth') if end_type is None or end_type==current['primary']['end_type'] else None)
            target=depth_object_id
            if target is None and (end_type is None or end_type==current['primary']['end_type']):
                target=current['primary'].get('depth_object_id')
            secondary=self.merge_extrusion_side(current.get('secondary'),second) if second is not None else None
            if secondary is None and selected_direction=='both':secondary=current.get('secondary')
            plan=self.extrusion_plan({0:'union',1:'new',2:'cut'}[obj.GetOperationResult()],
                                     selected_direction,distance,mode,target,secondary)
            expected=self.apply_extrusion_plan(obj,plan)
        if name is not None:obj.SetName(name);expected['GetName']=name
        if excluded is not None:
            if not feature:raise ToolError('Object has no feature interface')
            feature.SetExcluded(excluded)
        # Native setters + Update propagate geometric edits to dependants.
        # Variable writes are different: set_variable must rebuild the document.
        result=self.check(obj,obj.Update(),expected,rebuild=excluded is not None)
        if plan:self.extrusion_result(obj,plan,result)
        if excluded is not None:
            same=feature.IsExcluded()==excluded;result['checks'].append({'check':'excluded','status':'passed' if same else 'failed'});result['ok'] &= same
        return result

    def add_constraint(self, object_id, kind, sketch_id, partners=None, value=None, point_index=0, partner_index=0):
        binary={'parallel','perpendicular','coincident','tangent','equal_length','equal_radius'}
        if kind in binary and len(partners or [])!=1:
            raise ToolError('This constraint requires exactly one partner','invalid_arguments')
        if kind not in binary and partners:
            raise ToolError('This constraint does not take partners','invalid_arguments')
        if kind in ('length','radius','angle') and value is None:
            raise ToolError('Dimension value is required','invalid_arguments')
        if kind in ('length','radius') and value<=0:
            raise ToolError('Dimension value must be positive','invalid_arguments')
        mapping={'horizontal':'ksCHorizontal','vertical':'ksCVertical','parallel':'ksCParallel','perpendicular':'ksCPerpendicular',
                 'coincident':'ksCMergePoints','tangent':'ksCTangentTwoCurves','equal_length':'ksCEqualLength','equal_radius':'ksCEqualRadius','fixed':'ksCFixedPoint',
                 'length':'ksCFixedLenght','radius':'ksCFixedRadius','angle':'ksCFixedAngle'}
        if kind=='radius':return self.fixed_radius_dimension(object_id,'radius',value,sketch_id=sketch_id)
        enum=getattr(self.C,mapping[kind],None)
        if enum is None:raise ToolError(f'Constraint enum unavailable: {mapping[kind]}','unsupported')
        with self.edit(sketch_id) as (sketch,fragment,drawing):
            obj=self.resolve(object_id);others=[self.resolve(p,'IDrawingObject') for p in partners or []]
            if kind=='length' and value is not None:
                if not hasattr(obj,'SetLength'):raise ToolError('Fixed length requires a line segment')
                obj.SetLength(value)
                if not obj.Update():raise ToolError('Cannot set line length')
            if kind=='angle' and value is not None:
                if not hasattr(obj,'SetAngle'):raise ToolError('Fixed angle requires a line segment')
                obj.SetAngle(value)
                if not obj.Update():raise ToolError('Cannot set line angle')
            con=obj.NewConstraint();con.SetConstraintType(enum);con.SetIndex(point_index);con.SetPartnerIndex(partner_index)
            if others:con.SetPartners(others)
            if value is not None:con.SetConstraintValue(value)
            self.clear_error()
            ok=con.Create();creation_error=self.error()
            valid=con.IsValid();state=sketch.GetConstraintsState()
            error_ok=not creation_error or not creation_error['code']
            result={'ok':bool(ok) and valid and error_ok and state!=self.C.ksStateUnresolvedRedundancy,
              'object':self.object_summary(con,'constraint',sketch_id),'creation_error':creation_error,
              'checks':[{'check':'created','status':'passed' if ok else 'failed','value':bool(ok)},
                        {'check':'constraint_valid','status':'passed' if valid else 'failed','value':bool(valid)},
                        {'check':'creation_error','status':'passed' if error_ok else 'failed','error':creation_error},
                        {'check':'solver_state','status':'failed' if state==self.C.ksStateUnresolvedRedundancy else 'observed','value':state}],
              'note':'Create, constraint validity and solver state are separate observations. '
                     'A failed check does not imply rollback or absence of a geometrical relation.'}
            if value is not None and kind in ('length','angle'):
                actual=getattr(obj,'GetLength' if kind=='length' else 'GetAngle')()
                same=math.isclose(actual,value,abs_tol=1e-6)
                result['checks'].append({'check':kind,'expected':value,'actual':actual,'status':'passed' if same else 'failed'})
                result['ok'] &= same
            return result

    def fixed_radius_dimension(self, object_id, kind, value, sketch_id, name=''):
        if value is None or value<=0:raise ToolError('Positive dimension value is required','invalid_arguments')
        with self.edit(sketch_id) as (sketch,fragment,drawing):
            obj=self.resolve(object_id)
            symbols=self.cast(fragment.GetViewsAndLayersManager().GetViews().GetActiveView(),'ISymbols2DContainer')
            if kind=='radius':
                if not hasattr(obj,'GetRadius'):raise ToolError('Radius requires circle/arc')
                obj.SetRadius(value)
                if not obj.Update():raise ToolError('Cannot update radius',details=self.error())
                dim=symbols.GetRadialDimensions().Add();dim.SetBaseObject(obj)
                dim.SetXc(obj.GetXc());dim.SetYc(obj.GetYc());dim.SetRadius(value);dim.SetAngle(45)
            else:raise ToolError('Unsupported dimension kind')
            if not dim.Update():raise ToolError('Dimension construction failed')
            con=dim.NewConstraint();con.SetConstraintType(self.C.ksCFixedDim)
            self.clear_error();ok=con.Create();creation_error=self.error()
            checks=[{'check':'dimension_constraint','status':'passed' if ok else 'failed'},
                    {'check':'creation_error','status':'failed' if creation_error and creation_error['code'] else 'passed','error':creation_error},
                    {'check':'constraint_valid','status':'passed' if con.IsValid() else 'failed'},
                    {'check':'dimension_valid','status':'passed' if dim.IsValid() else 'failed'},
                    {'check':'geometry_valid','status':'passed' if obj.IsValid() else 'failed'}]
            for name,actual in (('geometry_radius',obj.GetRadius()),('dimension_radius',dim.GetRadius())):
                checks.append({'check':name,'status':'passed' if math.isclose(actual,value,abs_tol=1e-6,rel_tol=1e-8) else 'failed',
                               'expected':value,'actual':actual})
            state=sketch.GetConstraintsState()
            checks.append({'check':'solver_state','status':'failed' if state==self.C.ksStateUnresolvedRedundancy else 'observed','value':state})
            result={'ok':not any(c['status']=='failed' for c in checks),
                    'dimension':self.object_summary(dim,'dimension',sketch_id),'checks':checks,'creation_error':creation_error}
            return result

    def add_component(self, path, name, position=None, fixed=False):
        doc,d3,part,model=self.context()
        if doc.GetDocumentType()!=5:raise ToolError('Select an assembly','wrong_document_type')
        path=Path(path).expanduser().resolve()
        if not path.is_file():raise ToolError('Component file does not exist')
        obj=part.GetParts().AddFromFile(str(path),True,True)
        if not obj:raise ToolError('Component insertion failed')
        obj.SetName(name);obj.SetFixed(False)
        if position:obj.GetPlacement().SetOrigin(*position);obj.UpdatePlacement(True)
        obj.SetFixed(fixed)
        result=self.check(obj,obj.Update());result['object']=self.object_summary(obj,'component')
        actual=obj.GetPlacement().GetOrigin(0,0,0);result['position_mm']=list(actual[-3:])
        same=bool(actual[0]) and all(math.isclose(a,b,abs_tol=1e-6) for a,b in zip(actual[-3:],position or [0,0,0]))
        checks=[{'check':'position','status':'passed' if same else 'failed'},
                {'check':'fixed','status':'passed' if obj.IsFixed()==fixed else 'failed'}]
        result['checks'].extend(checks);result['ok'] &= all(c['status']=='passed' for c in checks)
        return result

    def move_component(self, object_id, position, rotation=None, fixed=None):
        obj=self.resolve(object_id,'IPart')
        previous_fixed=obj.IsFixed();target_fixed=previous_fixed if fixed is None else fixed
        completed=False
        try:
            obj.SetFixed(False)
            place=obj.GetPlacement();origin_set=place.SetOrigin(*position)
            rotation_set=place.SetEulerAngles(*rotation) if rotation is not None else True
            expected_matrix=place.GetMatrix3D()
            updated=obj.UpdatePlacement(True);rebuilt=self.context()[1].RebuildDocument()
            completed=True
        finally:
            self.invalidate_geometry()
            fresh=self.resolve(object_id,'IPart',refresh=True)
            fresh.SetFixed(target_fixed if completed else previous_fixed)
        # Read a fresh interface after rebuilding: a changed component can return
        # False from UpdatePlacement on v25 even when the new placement persists.
        place=fresh.GetPlacement();actual=place.GetOrigin(0,0,0);matrix=place.GetMatrix3D()
        same=bool(actual[0]) and all(math.isclose(a,b,abs_tol=1e-6) for a,b in zip(actual[-3:],position))
        oriented=all(math.isclose(a,b,abs_tol=1e-6) for a,b in zip(matrix[:12],expected_matrix[:12]))
        checks=[{'check':'set_origin','status':'passed' if origin_set else 'failed'},
                {'check':'update_placement_return','status':'observed','value':updated,'note':'v25 can return false despite an applied placement; fresh placement is checked after rebuild'},
                {'check':'rebuild','status':'passed' if rebuilt else 'failed'},
                {'check':'position','status':'passed' if same else 'failed'},
                {'check':'rotation','status':'passed' if rotation_set and oriented else 'failed'},
                {'check':'valid','status':'passed' if fresh.IsValid() else 'failed'}]
        actual_fixed=fresh.IsFixed()
        checks.append({'check':'fixed','status':'passed' if actual_fixed==target_fixed else 'failed',
                       'expected':target_fixed,'actual':actual_fixed})
        return {'ok':all(c['status']!='failed' for c in checks),'position_mm':list(actual[-3:]),'matrix':matrix,'checks':checks,'error':self.error()}

    def add_mate(self, first, second, kind, name, value=0):
        doc,d3,part,model=self.context()
        if doc.GetDocumentType()!=5:raise ToolError('Select an assembly')
        first_obj=self.resolve(first);second_obj=self.resolve(second)
        enum=getattr(self.C3,{'coincident':'mc_Coincidence','parallel':'mc_Parallel','perpendicular':'mc_Perpendicular','concentric':'mc_Concentric','distance':'mc_Distance','angle':'mc_Angle'}[kind])
        obj=d3.GetMateConstraints().Add(enum);obj.SetName(name);obj.SetBaseObject1(first_obj);obj.SetBaseObject2(second_obj);obj.SetParamValue(value)
        result=self.check(obj,obj.Update(),{'GetParamValue':value});result['object']=self.object_summary(obj,'mate');return result

    def plane(self, plane='XOY', component_id=None):
        part=self.resolve(component_id,'IPart') if component_id else self.context()[2]
        return self.object_summary(part.GetDefaultObject(getattr(self.C3,'o3d_plane'+plane)),'plane')

    def axis(self, axis='Z', component_id=None):
        part=self.resolve(component_id,'IPart') if component_id else self.context()[2]
        value=getattr(self.C3,{'X':'o3d_axisOX','Y':'o3d_axisOY','Z':'o3d_axisOZ'}[axis])
        return self.object_summary(part.GetDefaultObject(value),'axis')

    @staticmethod
    def validate_camera(parameters):
        if sum((parameters.get('view','current')!='current',
                parameters.get('normal_to') is not None, parameters.get('direction') is not None))>1:
            raise ToolError('Choose only one of view, normal_to, direction','invalid_arguments')
        if sum((bool(parameters.get('fit')), parameters.get('fit_objects') is not None,
                parameters.get('scale') is not None))>1:
            raise ToolError('Choose only one of scale, fit=true, fit_objects','invalid_arguments')

    def camera(self, **parameters):
        self.validate_camera(parameters)
        self.connect()
        changing=parameters.get('view','current')!='current' or any(parameters.get(k) is not None for k in ('normal_to','direction','scale','perspective')) or parameters.get('fit') or parameters.get('fit_objects')
        if not changing:return self._camera(**parameters)
        settings=self.app.GetSystemSettings();smooth=settings.IsModelSmoothMotion()
        try:
            if smooth:settings.SetModelSmoothMotion(False)
            return self._camera(**parameters)
        finally:
            if smooth:settings.SetModelSmoothMotion(True)

    def _camera(self, view='current', normal_to=None, direction=None, up=None, fit=False, scale=None, perspective=None, fit_objects=None):
        doc,d3,part,model=self.context();manager=d3.GetViewProjectionManager()
        if normal_to:
            obj=self.resolve(normal_to)
            if not manager.OrientationNormalTo(obj):raise ToolError('Cannot orient normal to this object')
        elif direction is not None:
            up=up or [0,0,1]
            def unit(v):
                n=math.sqrt(sum(x*x for x in v))
                if n<1e-12:raise ToolError('Direction vectors must be nonzero and nonparallel','invalid_arguments')
                return [x/n for x in v]
            def cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
            z=unit([-v for v in direction]);x=unit(cross(up,z));y=cross(z,x)
            matrix=[x[0],x[1],x[2],0,y[0],y[1],y[2],0,z[0],z[1],z[2],0,0,0,0,1]
            manager.SetMatrix3D(matrix,manager.GetScale())
        elif view!='current':
            enum=getattr(self.C3,{'front':'ksVPFront','back':'ksVPRear','top':'ksVPUp','bottom':'ksVPDown','left':'ksVPLeft','right':'ksVPRight','iso':'ksVPIsometric'}[view])
            match=None
            for i in range(manager.GetCount()):
                p=manager.GetViewProjection(i)
                if p.GetViewProjectonType()==enum:match=p;break
            if match is None:raise ToolError('Standard projection not available','unsupported')
            match.SetCurrent(True);match.Update()
        changed_orientation=view!='current' or normal_to is not None or direction is not None
        if scale is not None:manager.SetScale(scale)
        if perspective is not None:d3.SetPerspective(perspective)
        if fit:doc.GetDocumentFrame().ZoomPrevNextOrAll(0)
        if fit_objects:
            selected=d3.GetSelectionManager();previous=selected.GetSelectedObjects() or []
            objects=[self.resolve(x) for x in fit_objects]
            try:
                selected.UnselectAll();selected.Select(objects)
                doc.GetDocumentFrame().ExecuteKompasCommand(self.C.ksCMZoomSelected,False)
            finally:
                selected.UnselectAll()
                if previous:selected.Select(previous)
        if changed_orientation or fit or fit_objects or scale is not None or perspective is not None:
            doc.GetDocumentFrame().RefreshWindow()
        return {'matrix':manager.GetMatrix3D(),'scale':manager.GetScale(),'perspective':d3.IsPerspective()}

    def render_view(self, dpi=96, clear_selection=True, **camera):
        self.validate_camera(camera)
        doc=self.doc()
        params=self.cast(doc.GetInterface(self.C.ksObjectRasterConvertParameters),'IRasterConvertParameters')
        params.SetRasterFormat(self.C.ksRasterFormatPNG);params.SetColorBPP(self.C.ksColorBPP_24)
        params.SetResolution(dpi);params.SetReturnResultAsArrayBytes(True)
        with self.render_selection(clear_selection) as selection:
            state=self.camera(**camera)
            if not doc.SaveAsToRasterFormat('',params):raise ToolError('PNG export failed',details=self.error())
            arrays=params.GetResultArrayBytes()
            if not arrays:raise ToolError('Empty PNG result')
            content=[];sizes=[]
            for array in arrays:
                img,w,h=png_content(array);content.append(img);sizes.append({'width':w,'height':h})
        return {'ok':True,'dpi':dpi,'camera':state,'selection':selection,'images':sizes,'_images':content}

    def execute_python(self, code):
        self.connect();doc,d3,part,model=self.context();images=[]
        def emit_png(data):images.append(png_content(data)[0])
        self.namespace.update(ksapi=self.k,C=self.C,C3=self.C3,app=self.app,doc=doc,doc3d=d3,part=part,model=model,ctx=self,emit_png=emit_png)
        output=io.StringIO();result=None;error=None
        try:
            tree=ast.parse(code,'<mcp-python>','exec')
            with redirect_stdout(output),redirect_stderr(output):
                if tree.body and isinstance(tree.body[-1],ast.Expr):
                    last=tree.body.pop();exec(compile(tree,'<mcp-python>','exec'),self.namespace)
                    result=eval(compile(ast.Expression(last.value),'<mcp-python>','eval'),self.namespace)
                    self.namespace['_']=result
                else:exec(compile(tree,'<mcp-python>','exec'),self.namespace)
        except BaseException:
            error=traceback.format_exc(limit=8)
        finally:self.invalidate_geometry()
        return {'ok':error is None,'result':repr(result)[:20000],'output':output.getvalue()[:40000],'error':error,
                'verification':'not_performed','_images':images}

    def reset_python(self):
        self.namespace.clear();return {'ok':True}
