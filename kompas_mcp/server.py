"""Line-delimited MCP with a single serialized CAD worker and independent reader."""
import json
import queue
import threading
import traceback
from . import __version__
from .errors import ToolError

SUPPORTED_VERSIONS = ('2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05')

class Server:
    def __init__(self, catalog, output):
        self.catalog, self.output = catalog, output
        self.initialized = False; self.ready = False
        self.lock = threading.Lock(); self.jobs=queue.Queue(); self.pending={}
        self.disconnected=False
        self.worker=threading.Thread(target=self.work, name='kompas-cad-worker', daemon=True)
        self.worker.start()

    def send(self, message):
        wire=json.dumps(message,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n'
        with self.lock:
            if self.disconnected:return
            try:self.output.write(wire);self.output.flush()
            except (BrokenPipeError,OSError):
                self.disconnected=True
                for state in self.pending.values():state['cancelled']=True

    def error(self, id, code, message):
        self.send({'jsonrpc':'2.0','id':id,'error':{'code':code,'message':message}})

    def result(self, id, value):
        self.send({'jsonrpc':'2.0','id':id,'result':value})

    def receive(self, line):
        try:
            msg=json.loads(line, parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
        except (ValueError,TypeError):
            self.error(None,-32700,'Invalid JSON');return
        if not isinstance(msg,dict) or msg.get('jsonrpc')!='2.0':
            self.error(None,-32600,'Expected JSON-RPC 2.0 object');return
        has_id='id' in msg;id=msg.get('id');method=msg.get('method')
        if has_id and (type(id) not in (int,str)):
            self.error(None,-32600,'Request id must be a string or integer');return
        if not isinstance(method,str):
            if 'result' in msg or 'error' in msg:return  # no server requests outstanding
            self.error(id,-32600,'Missing method');return
        params=msg.get('params',{})
        if not isinstance(params,dict):
            if has_id:self.error(id,-32602,'params must be an object')
            return
        if not has_id:
            if method=='notifications/initialized' and self.initialized:self.ready=True
            elif method=='notifications/cancelled':
                rid=params.get('requestId')
                if type(rid) in (int,str):
                    with self.lock:
                        if rid in self.pending:self.pending[rid]['cancelled']=True
            return
        if method=='initialize':
            if self.initialized:self.error(id,-32600,'Already initialized');return
            if not isinstance(params.get('protocolVersion'),str):
                self.error(id,-32602,'protocolVersion required');return
            self.initialized=True
            version=params['protocolVersion'] if params['protocolVersion'] in SUPPORTED_VERSIONS else SUPPORTED_VERSIONS[0]
            self.result(id,{'protocolVersion':version,'capabilities':{'tools':{}},
                'serverInfo':{'name':'kompas-linux','version':__version__},
                'instructions':'Native Linux KsAPI. Start with status and select_document. '
                'All tools are published in tools/list. '
                'Read read_doc(id="guides/workflow.md") first; search_docs finds API reference. Units mm/degrees; material density kg/m3. Save explicitly. After mutations inspect checks; diagnose_model explains feature errors, check_geometry checks selected geometry. Request render_view at meaningful milestones. Python is unrestricted and not automatically geometry-verified.'})
            return
        if method=='ping':self.result(id,{});return
        if not self.ready:self.error(id,-32002,'Complete initialization first');return
        if method not in ('tools/list','tools/call'):
            self.error(id,-32601,'Method not supported');return
        if method=='tools/call' and (not isinstance(params.get('name'),str) or not isinstance(params.get('arguments',{}),dict)):
            self.error(id,-32602,'name:string and arguments:object required');return
        with self.lock:
            duplicate=id in self.pending
            if not duplicate:self.pending[id]={'cancelled':False,'running':False}
        if duplicate:self.error(id,-32600,'Duplicate pending request id');return
        self.jobs.put((id,method,params))

    def work(self):
        while True:
            item=self.jobs.get()
            if item is None:self.jobs.task_done();return
            id,method,params=item
            try:
                with self.lock:
                    state=self.pending[id];cancelled=state['cancelled'];state['running']=True
                if cancelled:
                    self.error(id,-32800,'Cancelled before execution; no operation started');continue
                if method=='tools/list':
                    if params.get('cursor'):self.error(id,-32602,'No pagination cursor is supported')
                    else:self.result(id,{'tools':self.catalog.list()})
                    continue
                try:
                    value=self.catalog.call(params['name'],params.get('arguments',{}))
                    images=value.pop('_images',[]) if isinstance(value,dict) else []
                    with self.lock:cancelled=state['cancelled']
                    if cancelled and isinstance(value,dict):value['cancellation_notice']='Native operation finished after cancellation; changes were not rolled back.'
                    content=[{'type':'text','text':json.dumps(value,ensure_ascii=False,allow_nan=False)}]+images
                    self.result(id,{'content':content,'isError':isinstance(value,dict) and value.get('ok') is False})
                except ToolError as e:
                    if e.code=='unknown_tool':self.error(id,-32602,str(e))
                    else:self.result(id,{'isError':True,'content':[{'type':'text','text':json.dumps({'ok':False,'code':e.code,'error':str(e),'details':e.details},ensure_ascii=False)}]})
                except Exception as e:
                    traceback.print_exc()
                    self.result(id,{'isError':True,'content':[{'type':'text','text':json.dumps({'ok':False,'code':'internal_error','error':str(e),'changes_may_have_occurred':True},ensure_ascii=False)}]})
            finally:
                with self.lock:self.pending.pop(id,None)
                self.jobs.task_done()

    def run(self, input):
        try:
            for line in input:
                if line.strip():self.receive(line)
        finally:
            # Do not start mutations still queued after client disconnect.
            with self.lock:
                for state in self.pending.values():
                    if not state['running']:state['cancelled']=True
            self.jobs.put(None)
            self.worker.join()
