#!/usr/bin/env python3
"""Build local Python symbol cards without importing KsAPI; optional official corpus."""
import argparse
import ast
import concurrent.futures
import datetime
import hashlib
from html.parser import HTMLParser
import json
import re
from pathlib import Path
import time
import sys
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
BASE = 'https://help.ascon.ru/KOMPAS_SDK/25/ru-RU/'

class Page(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.links=[]; self.skip=0
    def handle_starttag(self, tag, attrs):
        if tag in ('script','style'): self.skip += 1
        if tag in ('p','div','br','tr','h1','h2','h3','li'): self.parts.append('\n')
        if tag == 'a':
            a=dict(attrs)
            if 'href' in a:self.links.append(a['href'])
    def handle_endtag(self, tag):
        if tag in ('script','style'):self.skip=max(0,self.skip-1)
        if tag in ('td','th'):self.parts.append(' | ')
        if tag in ('p','div','tr','h1','h2','li'):self.parts.append('\n')
    def handle_data(self, data):
        if not self.skip:self.parts.append(data)
    def text(self):
        lines=[' '.join(l.split()) for l in ''.join(self.parts).splitlines()]
        lines=[l for l in lines if l and l!='\ufeff']
        # Keep actual help content; drop common site navigation when identifiable.
        start=next((i for i,l in enumerate(lines) if 'Scroll' in l),0)
        title=lines[0] if lines else ''
        if start:lines=[title]+lines[start+1:]
        end=next((i for i,l in enumerate(lines) if l.startswith('©')),len(lines))
        return '\n'.join(l for l in lines[:end] if l and l!='|')

def local(bin_dir):
    out=ROOT/'docs/api';out.mkdir(parents=True,exist_ok=True)
    src=Path(bin_dir)/'ksapi.py';tree=ast.parse(src.read_text())
    stamp=hashlib.sha256(src.read_bytes()).hexdigest()
    for c in tree.body:
        if not isinstance(c,ast.ClassDef):continue
        lines=[f'# Python {c.name}', '', f'Источник: {src}; SHA256: {stamp}', '', 'Сигнатуры установленной Python-обёртки. Наличие метода не подтверждает поддержку конкретного документа. Выходные параметры ctypes могут возвращаться кортежем.', '']
        for m in c.body:
            if not isinstance(m,ast.FunctionDef) or m.name.startswith('_'):continue
            lines.extend([f'## {m.name}', '', '```python', f'{m.name}({ast.unparse(m.args)})', '```'])
            returns=[ast.unparse(n.value) for n in ast.walk(m) if isinstance(n,ast.Return) and n.value]
            lines.extend(['Возврат обёртки: '+ '; '.join(returns), '', f'Справка: {BASE}ksapi_{c.name.lower()}_{m.name.lower()}.html', ''])
        (out/f'python-{c.name}.md').write_text('\n'.join(lines))
    for name in ('constants','constants3d'):
        text=(Path(bin_dir)/(name+'.py')).read_text()
        (out/(name+'.md')).write_text(f'# {name}\n\nИменованные константы поставляемого SDK; выбирайте enum по документации метода.\n\n```python\n{text}\n```\n')

def crawl(workers=4, max_pages=20000):
    out=ROOT/'docs/api';out.mkdir(parents=True,exist_ok=True)
    manifest_path=ROOT/'docs/api-manifest.json'
    previous=json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    seen=set();pending={'ksapi_applicate.html'};manifest={}; failures={}
    pending.update(previous.get('failures',{}))
    # Native enum definitions are part of the usable API reference, even where
    # help pages render their type names without hyperlinks.
    for p in out.glob('ksapi_*.md'):
        pending.update(m.lower()+'.html' for m in re.findall(r'\b(?:ks|Kompas)[A-Za-z0-9_]*Enum\b',p.read_text()))
    def fetch(name):
        path=out/name.replace('.html','.md')
        old=previous.get('pages',{}).get(name)
        if old and path.exists():return old
        for attempt in range(3):
            try:
                request=urllib.request.Request(BASE+name,headers={'User-Agent':'kompas-mcp-docs/0.1'})
                with urllib.request.urlopen(request,timeout=25) as r: raw=r.read().decode('utf-8',errors='replace')
                page=Page();page.feed(raw)
                links=set()
                external=set()
                for link in page.links:
                    u=urllib.parse.urljoin(BASE+name,link).split('#')[0]
                    if u.startswith(BASE):
                        n=u[len(BASE):].split('?')[0]
                        if n.startswith('ksapi_') and n.endswith('.html'):links.add(n)
                        elif n.endswith('.html'):external.add(u)
                text=page.text()
                path.write_text(f'# {name[:-5]}\n\nИсточник: {BASE+name}\nВерсия: 25. Получено: {datetime.date.today()}\n\n{text}\n')
                return {'url':BASE+name,'file':path.name,'links':sorted(links),'related_pages':sorted(external)}
            except Exception as e:
                if attempt==2:raise
                time.sleep(attempt+1)
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        while pending and len(seen)<max_pages:
            batch=sorted(pending)[:max(1,workers*4)];pending.difference_update(batch);seen.update(batch)
            futures={pool.submit(fetch,n):n for n in batch}
            for f in concurrent.futures.as_completed(futures):
                n=futures[f]
                try:
                    info=f.result();manifest[n]=info;pending.update(set(info['links'])-seen)
                except Exception as e:failures[n]=str(e)
            report={'base':BASE,'pages':manifest,'failures':failures,'remaining':sorted(pending),'complete':not pending and not failures}
            if not pending or len(seen)%128 < len(batch):
                tmp=manifest_path.with_suffix('.tmp')
                tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');tmp.replace(manifest_path)
            print(f'pages={len(manifest)} failed={len(failures)} queued={len(pending)}',flush=True)

def enrich():
    out=ROOT/'docs/api'
    for p in out.glob('ksapi_*_methods.md'):
        prefix=p.stem.removesuffix('_methods')
        for line in p.read_text().splitlines():
            match=re.match(r'^([A-Za-z][A-Za-z0-9_]*)\s*[-–]\s*(.+)$',line)
            if not match:continue
            target=out/f'{prefix}_{match[1].lower()}.md'
            if target.exists():
                text=target.read_text();text=re.sub(r'^# [^\n]+',f'# {match[1]} — {match[2]}',text,count=1)
                text=text.replace('\nScroll\n','\n').replace('\n|\n','\n')
                target.write_text(text)

def tool_cards():
    from kompas_mcp.catalog import definitions
    out=ROOT/'docs/tools';out.mkdir(parents=True,exist_ok=True)
    for tool in definitions():
        text=f'# {tool.name}\n\n{tool.description}\n\n## Аргументы\n\n```json\n{json.dumps(tool.schema(),ensure_ascii=False,indent=2)}\n```\n\n'
        text+='## Использование и проверки\n\nВыбранный документ задаётся select_document; переключение вкладки пользователем не меняет его. Читайте guides/workflow.md и guides/verification.md. Геометрия: guides/modeling.md; камера: guides/images.md; свойства и диагностика: guides/properties.md.\n\n'
        text+='В результатах проверяйте ok и checks. passed — конкретная проверка выполнена, failed — обнаружена ошибка, unavailable — проверка недоступна, observed — только наблюдение. Ошибка не означает отката. Сохранение выполняется отдельно. После существенного изменения запросите render_view.\n'
        (out/(tool.name+'.md')).write_text(text)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--bin',required=True,help='KOMPAS Bin directory containing ksapi.py');ap.add_argument('--official',action='store_true');ap.add_argument('--workers',type=int,default=4)
    a=ap.parse_args()
    local(Path(a.bin).expanduser().resolve());tool_cards()
    if a.official:crawl(a.workers)
    enrich()
