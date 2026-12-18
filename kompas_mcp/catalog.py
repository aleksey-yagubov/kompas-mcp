from dataclasses import dataclass
from .schema import validate
from .errors import ToolError

S={'type':'string'}
N={'type':'number'}
P={'type':'number','exclusiveMinimum':0}
B={'type':'boolean'}
V={'type':'array','items':N,'minItems':3,'maxItems':3}
IDS={'type':'array','items':S,'minItems':1}
PARAMS={'type':'object'}
def enum(*values):return {'type':'string','enum':list(values)}

@dataclass
class Tool:
    name: str
    description: str
    properties: dict
    required: list
    method: str
    read_only: bool=False
    def schema(self):return {'type':'object','properties':self.properties,'required':self.required,'additionalProperties':False}
    def wire(self):return {'name':self.name,'description':self.description,'inputSchema':self.schema(),
        'annotations':{'readOnlyHint':self.read_only,'destructiveHint':not self.read_only,'openWorldHint':self.name=='execute_python'}}

def definitions():
    tools=[]
    def add(name,desc,props=None,required=(),method=None,read=False):
        tools.append(Tool(name,desc,props or {},list(required),method or name,read))
    add('status','Состояние подключения, список документов с нативными reference (строковые id) и выбранный документ MCP. Выбор вкладки в UI не меняет рабочий документ MCP; КОМПАС не запускается.',read=True)
    add('select_document','Явно выбрать рабочий документ для последующих операций.',{'document_id':S},['document_id'])
    add('search_docs','Поиск по локальной официальной справке KsAPI, Python-сигнатурам и инструментам.',{'query':S,'limit':{'type':'integer','minimum':1,'maximum':30}},['query'],read=True)
    add('read_doc','Прочитать документ по id из поиска. next_offset позволяет продолжить.',{'id':S,'offset':{'type':'integer','minimum':0},'length':{'type':'integer','minimum':1,'maximum':30000}},['id'],read=True)
    add('add_document','Создать и выбрать новую деталь/сборку.',{'kind':enum('part','assembly')})
    add('open_document','Открыть и выбрать файл; повторно использует уже открытый документ.',{'path':S,'read_only':B},['path'])
    add('save_document','Явно сохранить выбранный документ. Несохранённому нужен path.',{'path':S,'overwrite':B})
    add('close_document','Закрыть выбранный документ. Несохранённые изменения требуют discard_changes=true.',{'discard_changes':B})
    add('inspect','Объекты выбранного документа или параметры object_id. features — полное дерево; meshes — полигональные объекты, которые не входят в bodies. ID — строка КОМПАСа; для элемента эскиза задайте sketch_id. vertices возвращает вершины с point_mm. После изменений заново получите грани/рёбра/вершины.',{'collection':enum('features','bodies','meshes','faces','edges','vertices','components','selection'),'object_id':S,'sketch_id':S,'offset':{'type':'integer','minimum':0},'limit':{'type':'integer','minimum':1,'maximum':200}},read=True)
    add('measurements','Габариты и доступные массовые характеристики. Результат указывает единицы API.',{'object_id':S},read=True)
    add('plane','Получить ссылку на координатную плоскость детали/компонента.',{'plane':enum('XOY','XOZ','YOZ'),'component_id':S},read=True)
    add('axis','Получить координатную ось детали/компонента для вращения или сопряжения.',{'axis':enum('X','Y','Z'),'component_id':S},read=True)
    add('list_variables','Переменные детали, операции или вставки компонента: значения, формулы, признаки external/information, доступность и ссылки на другие документы. Без object_id — корневая деталь/сборка. Имена берите из ответа, не угадывайте.',{'object_id':S,'external_only':B,'offset':{'type':'integer','minimum':0},'limit':{'type':'integer','minimum':1,'maximum':500}},read=True)
    add('set_variable','Изменить переменную: value, expression (формула КОМПАСа с заранее созданными переменными) или link — взаимно исключающие. create=true создаёт пользовательскую переменную детали/сборки. external=true/false делает её внешней/внутренней; external и note можно менять без значения. object_id задаёт операцию/вставку, имена брать из list_variables. ok — проверка записи; rebuild_ok и diagnostics — отдельное состояние модели.',{'name':S,'object_id':S,'value':N,'expression':S,'create':B,'note':S,'external':B,'link':{'type':'object','properties':{'document':S,'variable':S},'required':['document','variable'],'additionalProperties':False}},['name'])
    add('get_material','Прочитать материал и плотность в кг/м³. Без object_id — корневая деталь.',{'object_id':S},read=True)
    add('set_material','Задать название материала и плотность в кг/м³ с проверкой чтением. Это не выбор из справочника материалов. Без object_id — корневая деталь.',{'material':S,'density_kg_m3':P,'object_id':S},['material','density_kg_m3'])
    add('get_appearance','Цвет, режим наследования и параметры отображения детали/тела/грани. Без object_id — корневая деталь.',{'object_id':S},read=True)
    add('set_appearance','Изменить цвет #RRGGBB, прозрачность (0..1 по API) или наследование. Явный цвет/прозрачность включают own. Без object_id — корневая деталь.',{'object_id':S,'color':S,'transparency':{'type':'number','minimum':0,'maximum':1},'color_mode':enum('own','owner','source','layer')})
    add('diagnose_model','Коды ошибок, действительность и все установленные флаги каждого узла дерева. Без классификации предупреждений. Не перестраивает; ok/complete означают полноту сбора, а не исправность модели.',{'object_id':S,'limit':{'type':'integer','minimum':1,'maximum':5000}},read=True)
    add('check_geometry','Штатная проверка открытых рёбер, самопересечений и пересечений граней. Без object_ids — результирующие тела. Создаёт и удаляет временный объект проверки; может изменить признак изменения документа.',{'object_ids':IDS,'limit':{'type':'integer','minimum':1,'maximum':500}})
    add('rebuild','Перестроить выбранный документ и вернуть ошибку КОМПАСа.')
    add('create_sketch','Создать именованный эскиз. plane — координатная плоскость, face_id — альтернативная опора; offset в мм.',{'name':S,'plane':enum('XOY','XOZ','YOZ'),'offset':N,'face_id':S},['name'])
    add('sketch_coordinates','Перевод между локальной системой эскиза и мировой. point содержит XYZ; при to_world используются XY.',{'sketch_id':S,'point':V,'to_world':B},['sketch_id','point'],read=True)
    add('sketch_elements','Получить все объекты эскиза, включая размеры, их ограничения и состояние решателя. Временно входит в редактирование.',{'sketch_id':S},['sketch_id'])
    line_style={'style':{'type':'integer','minimum':-1,'description':'Нативный номер стиля: 1 основная, 2 тонкая, 3 осевая, 4 штриховая, 5 обрыва, 6 вспомогательная, 7 утолщённая, 8 пунктир 2, 9 штриховая основная, 10 осевая основная, 11 тонкая для штриховки, 12–25 ISO, 26 пунктирная; -1 скрытая кривая, 0 невидимая для таблицы. Пользовательский стиль должен существовать в документе. При создании по умолчанию 1; при редактировании неуказанный стиль сохраняется.'}}
    add('draw','Создать примитив в эскизе. line: x1,y1,x2,y2; circle: x,y,radius; rectangle: x,y,width,height; arc: x,y,radius,start_angle,end_angle. мм/градусы.',{'sketch_id':S,'kind':enum('line','circle','rectangle','arc'),'parameters':PARAMS,**line_style},['sketch_id','kind','parameters'])
    add('draw_polyline','Создать одну нативную полилинию по локальным XY-точкам за один вход в редактирование; closed замыкает контур. Возвращает один object.id.',{'sketch_id':S,'points':{'type':'array','minItems':2,'items':{'type':'array','items':N,'minItems':2,'maxItems':2}},'closed':B,**line_style},['sketch_id','points'])
    add('edit_element','Изменить параметры или удалить элемент указанного эскиза. object_id — нативный ID внутри sketch_id.',{'sketch_id':S,'object_id':S,'parameters':PARAMS,'delete':B,**line_style},['object_id','sketch_id'])
    add('add_constraint','Ограничение/размер указанного sketch_id; ID элементов относятся к этому эскизу. Для связей укажите partners; point_index/partner_index — точки по справке KsAPI. Размеры в мм, углы в градусах.',{'sketch_id':S,'object_id':S,'kind':enum('horizontal','vertical','parallel','perpendicular','coincident','tangent','equal_length','equal_radius','fixed','length','radius','angle'),'partners':IDS,'value':N,'point_index':{'type':'integer','minimum':0},'partner_index':{'type':'integer','minimum':0}},['object_id','kind','sketch_id'])
    add('add_dimension','Управляющий размер эскиза с новой именованной variable. length — длина отрезка; radius — радиус окружности/дуги; angle — угол против часовой стрелки от partner_id к object_id (отрезки с общим началом, 0<угол<180°). expression связывает с переменными детали; либо value, либо текущий размер. мм/градусы. Проверяет размер самой геометрии.',{'sketch_id':S,'object_id':S,'kind':enum('length','radius','angle'),'variable':S,'expression':S,'value':P,'partner_id':S,'offset':P},['sketch_id','object_id','kind','variable'])
    end_type=enum('blind','through_all','nearest_surface','up_to_vertex','beyond_vertex','up_to_surface','beyond_surface')
    extrusion_side={'end_type':end_type,'depth':{'type':'number','minimum':0,'description':'мм: глубина >0 для blind; отступ >=0 до/за объектом. Для through_all/nearest_surface не задавать.'},'depth_object_id':S}
    extrusion_options={**extrusion_side,'direction':enum('normal','reverse','both','mid_plane'),'second':{'type':'object','properties':extrusion_side,'additionalProperties':False}}
    add('extrude','Выдавливание: new/union/cut. Все 7 end_type; по умолчанию blind требует depth. До/за поверхностью или вершиной нужен depth_object_id. direction относительно нормали эскиза, по умолчанию normal; both требует second с независимыми параметрами обратного направления; mid_plane — blind с общей depth. После Update возвращает фактические режимы.',{'sketch_id':S,'name':S,'operation':enum('new','union','cut'),'body_ids':IDS,**extrusion_options},['sketch_id','name'])
    add('revolve','Вращение профиля вокруг axis_id; угол в градусах.',{'sketch_id':S,'axis_id':S,'angle':{'type':'number','exclusiveMinimum':0,'maximum':360},'name':S,'operation':enum('new','union','cut'),'reverse':B,'body_ids':IDS},['sketch_id','axis_id','angle','name'])
    add('edge_feature','Фаска равных катетов или скругление на явно выбранных рёбрах. size в мм.',{'kind':enum('chamfer','fillet'),'edges':IDS,'size':P,'name':S},['kind','edges','size','name'])
    add('change_feature','Изменить имя, подавление, удалить операцию или настроить выдавливание: end_type, depth, depth_object_id, direction, second как у extrude. Неуказанные параметры сохраняются; при смене режима задайте необходимые глубину/опору. После Update возвращает фактические режимы.',{'object_id':S,'name':S,'excluded':B,'delete':B,**extrusion_options},['object_id'])
    add('add_component','Вставить внешний файл в выбранную сборку. position — локальные XYZ мм.',{'path':S,'name':S,'position':V,'fixed':B},['path','name'])
    add('move_component','Задать локальное положение компонента и необязательные углы Эйлера v,fi,fau (градусы). Временно снимает фиксацию на время перемещения/перестроения, затем задаёт fixed; без fixed сохраняет прежнюю фиксацию. При исключении восстанавливает прежнюю фиксацию. Сопряжения не отключает.',{'object_id':S,'position':V,'rotation':V,'fixed':B},['object_id','position'])
    add('add_mate','Сопряжение двух явно выбранных объектов сборки; value — мм или градусы.',{'first':S,'second':S,'kind':enum('coincident','parallel','perpendicular','concentric','distance','angle'),'name':S,'value':N},['first','second','kind','name'])
    camera={'view':enum('current','iso','front','back','top','bottom','left','right'),'normal_to':S,'direction':V,'up':V,'fit':{**B,'description':'Вписать весь документ. fit=true несовместим с scale и fit_objects.'},'scale':{**P,'description':'Явный масштаб; несовместим с fit=true и fit_objects.'},'perspective':B,'fit_objects':{**IDS,'description':'Вписать указанные объекты; несовместим с fit=true и scale.'}}
    from .display import HIDE_FLAGS
    add('set_visibility','Изменить/прочитать видимость. Пообъектный результат — по IsHidden; native_return отдельно. Флаги true показывают категорию, false скрывают. MCP вызывает только setter указанных категорий. В Linux v25 чтение designations может повторять dimensions; отказ обратного чтения возвращается в checks. Без аргументов читает общие флаги.',{'object_ids':IDS,'visible':B,**{key:B for key in HIDE_FLAGS}})
    add('select_objects','Выделить объекты в GUI: replace заменяет выделение, add дополняет, remove снимает с указанных, clear снимает всё без object_ids. Проверяет фактический список.',{'object_ids':IDS,'mode':enum('replace','add','remove','clear')})
    add('camera','Прочитать/изменить камеру. По умолчанию current. direction — направление взгляда, up — верх; normal_to — плоскость/плоская грань. Новый вид остаётся в UI.',camera)
    add('render_view','Получить PNG напрямую из КОМПАСа. dpi — точек на дюйм, не размер в пикселях. Для обзора агентом используйте 96 (по умолчанию), для мелких деталей 144–192; высокий DPI сильно замедляет экспорт и блокирует GUI КОМПАСа. По умолчанию временно снимает выделение и восстанавливает его даже при ошибке; clear_selection=false сохраняет подсветку в PNG. Параметры камеры как у camera.',{**camera,'clear_selection':B,'dpi':{'type':'integer','minimum':24,'maximum':600,'description':'Точек на дюйм. Обычно 96; 144–192 для деталей. Не ширина изображения в пикселях.'}})
    mesh={'path':S,'units':enum('mm','cm','m'),'weld_tolerance_mm':P}
    add('mesh_components','Связные компоненты готового STL-файла, габариты в мм, число треугольников и кратность рёбер. Явно задайте единицы исходных координат. Вершины объединяются по округлению на сетку допуска (по умолчанию 1e-6 мм). Это не полная проверка сетки. Для объекта в КОМПАСе сначала сохраните STL через GUI с нужными параметрами экспорта.',{**mesh,'offset':{'type':'integer','minimum':0},'limit':{'type':'integer','minimum':1,'maximum':1000}},['path','units'],read=True)
    add('extract_mesh_components','Сохранить выбранные компоненты STL в отдельный STL с координатами в мм. Передайте hash, единицы и тот же допуск из mesh_components. transform — необязательная матрица 3×4 построчно [R00,R01,R02,tx,...], поворот и перенос в мм. Для предпросмотра результата используйте open_document и render_view.',{**mesh,'source_sha256':S,'component_ids':{'type':'array','items':{'type':'integer','minimum':0},'minItems':1},'output_path':S,'transform':{'type':'array','items':N,'minItems':12,'maxItems':12},'overwrite':B},['path','units','source_sha256','component_ids','output_path'])
    add('execute_python','Произвольный Python в постоянном контексте процесса. Доступны ksapi,C,C3,app,doc,doc3d,part,model,ctx,emit_png. Не песочница; геометрия автоматически не проверяется.',{'code':{'type':'string','maxLength':200000}},['code'])
    add('reset_python','Очистить пользовательские переменные Python; не закрывает документы.')
    return tools

class Catalog:
    def __init__(self,backend,docs):
        self.backend,self.docs=backend,docs
        self.tools={t.name:t for t in definitions()}
    def list(self):return [t.wire() for t in self.tools.values()]
    def call(self,name,arguments):
        t=self.tools.get(name)
        if not t:raise ToolError('Unknown tool','unknown_tool')
        validate(arguments,t.schema())
        if name=='search_docs':return self.docs.search(**arguments)
        if name=='read_doc':return self.docs.read(**arguments)
        # Arbitrary Python may close/open documents directly through KsAPI.
        if name=='execute_python':return self.backend.execute_python(**arguments)
        with self.backend.tool_call():
            return getattr(self.backend,t.method)(**arguments)
