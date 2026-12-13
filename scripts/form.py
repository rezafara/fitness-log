#!/usr/bin/env python3
"""FWS 1.0 compiler and semantic validator. Python 3.10+."""
from __future__ import annotations
import argparse
import base64
import binascii
from collections import defaultdict, deque
from datetime import datetime
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import sys
import tempfile
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import yaml
from jsonschema import Draft202012Validator, FormatChecker
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
MAX_DOCUMENT = 20 * 1024**2
MAX_IMAGE = 2 * 1024**2
MAX_DIMENSION = 4096
MIMES = {'PNG':'image/png', 'JPEG':'image/jpeg', 'WEBP':'image/webp'}
KINDS = {'exercise_library':'library','training_program':'program','portable_program':'bundle',
         'training_session':'session','program_activation':'activation','program_registry':'registry'}

class Invalid(ValueError):
    """Invalid FWS input."""

def require(condition, where, message):
    if not condition:
        raise Invalid(f'{where}: {message}')

class StrictLoader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        event = self.peek_event()
        require(not isinstance(event, yaml.AliasEvent) and getattr(event,'anchor',None) is None,
                str(event.start_mark), 'YAML anchors/aliases are forbidden')
        require(getattr(event,'tag',None) is None, str(event.start_mark), 'explicit YAML tags are forbidden')
        return super().compose_node(parent,index)
    def construct_mapping(self,node,deep=False):
        result = {}
        for k,v in node.value:
            key = self.construct_object(k,deep=deep)
            require(isinstance(key,str) and key != '<<', str(k.start_mark), 'mapping keys must be strings; merge keys forbidden')
            require(key not in result,str(k.start_mark),f'duplicate key {key!r}')
            result[key] = self.construct_object(v,deep=deep)
        return result

def json_pairs(pairs):
    out = {}
    for key,value in pairs:
        require(key not in out,'JSON',f'duplicate key {key!r}')
        out[key] = value
    return out

def json_compatible(value, where='$', depth=0):
    require(depth <= 80,where,'excessive nesting')
    if isinstance(value,dict):
        for k,v in value.items():
            require(isinstance(k,str),where,'non-string key')
            json_compatible(v,f'{where}.{k}',depth+1)
    elif isinstance(value,list):
        for i,v in enumerate(value): json_compatible(v,f'{where}[{i}]',depth+1)
    else:
        require(type(value) in (str,int,float,bool,type(None)),where,'not a JSON-compatible scalar (quote dates)')
        require(not isinstance(value,float) or math.isfinite(value),where,'non-finite number')

def read_document(path):
    path = Path(path)
    require(path.stat().st_size <= MAX_DOCUMENT,str(path),'document exceeds 20 MiB')
    raw = path.read_text(encoding='utf-8')
    try:
        d = json.loads(raw,object_pairs_hook=json_pairs) if path.suffix.lower()=='.json' else yaml.load(raw,Loader=StrictLoader)
        json_compatible(d)
        return d
    except (ValueError,yaml.YAMLError,RecursionError) as e:
        raise Invalid(f'{path}: {e}') from e

def encode(d):
    return (json.dumps(d,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode('utf-8')

def key(d): return d['id'],d['revision']
def pkey(d): return d['id'],d['version']

def index(items, getkey, where, allow_identical=False):
    result = {}
    for item in items:
        k = getkey(item)
        require(k not in result or (allow_identical and result[k]==item),where,f'duplicate/conflicting identity {k}')
        result[k]=item
    return result

def ranges(obj, where='$'):
    if isinstance(obj,dict):
        if 'min' in obj and 'max' in obj:
            require(obj['min']<=obj['max'],where,'min must not exceed max')
        for k,v in obj.items(): ranges(v,f'{where}.{k}')
    elif isinstance(obj,list):
        for i,v in enumerate(obj): ranges(v,f'{where}[{i}]')

def relative_path(value, where):
    # Use portable URL/path segments, with no traversal, drive letters or encoded escapes.
    require(bool(value) and all(re.fullmatch(r'[A-Za-z0-9._-]+',s) and s not in ('.','..') for s in value.split('/')),
            where,f'unsafe relative path {value!r}')
    return PurePosixPath(value)

def safe_path(root, value, where):
    rel = relative_path(value,where)
    root = Path(root).resolve()
    p = root
    for part in rel.parts:
        p = p / part
        require(not p.is_symlink(),where,f'symlink forbidden: {p}')
    require(p.resolve().is_relative_to(root),where,'path escapes root')
    return p

def https(url, where, youtube=False):
    try:
        u=urlsplit(url)
        ok=(u.scheme=='https' and bool(u.hostname) and not u.username and not u.password and u.port in (None,443)
            and not any(ord(c)<33 or ord(c)==127 or c=='\\' for c in url))
    except ValueError: ok=False
    require(ok,where,f'unsafe HTTPS URL {url!r}')
    if youtube:
        require(u.hostname in {'youtube.com','www.youtube.com','m.youtube.com','youtu.be','www.youtube-nocookie.com'},where,'video host must be YouTube')

def image_data(raw, where, mime=None):
    require(0<len(raw)<=MAX_IMAGE,where,'image exceeds 2 MiB or is empty')
    try:
        with Image.open(io.BytesIO(raw)) as im:
            found=MIMES.get(im.format)
            require(found is not None,where,'only PNG/JPEG/WebP supported')
            require(mime is None or mime==found,where,'image MIME does not match contents')
            require(0<im.width<=MAX_DIMENSION and 0<im.height<=MAX_DIMENSION,where,'image dimensions exceed 4096 px')
            require(getattr(im,'n_frames',1)==1,where,'animated images not supported by this compiler')
            im.verify()
        with Image.open(io.BytesIO(raw)) as im: im.load()
        return found
    except Invalid: raise
    except Exception as e: raise Invalid(f'{where}: invalid raster image: {e}') from e

def embed(asset, root=None):
    where=f"asset {asset['id']}"
    if asset['storage']=='file':
        require(root is not None,where,'file asset requires source root')
        p=safe_path(root,asset['path'],where)
        require(p.is_file(),where,f'missing file {p}')
        require(p.stat().st_size<=MAX_IMAGE,where,'image exceeds 2 MiB')
        raw=p.read_bytes()
        mime=image_data(raw,where)
    else:
        b=asset['base64']
        require(len(b)<=4*((MAX_IMAGE+2)//3),where,'base64 image too large')
        try: raw=base64.b64decode(b,validate=True)
        except (ValueError,binascii.Error) as e: raise Invalid(f'{where}: invalid base64') from e
        require(base64.b64encode(raw).decode('ascii')==b,where,'noncanonical base64')
        mime=image_data(raw,where,asset['mime_type'])
    return {**{k:asset[k] for k in ('id','credit','license') if k in asset},'storage':'embedded','mime_type':mime,'base64':base64.b64encode(raw).decode('ascii')}

def exercise_refs(ex):
    yield from ex.get('alternatives',[])
    for refs in ex.get('progressions',{}).values(): yield from refs

def asset_refs(ex):
    return {i['asset_id'] for i in ex.get('media',{}).get('images',[]) if 'asset_id' in i}

def entries(workout):
    for phase in workout['phases']:
        for block in phase['blocks']:
            for entry in block['entries']: yield phase,block,entry

def validate_workout(w):
    where=f"workout {w['id']}"
    index(w['phases'],lambda x:x['id'],where+' phases')
    for ph in w['phases']: index(ph['blocks'],lambda x:x['id'],where+' blocks '+ph['id'])
    index([e for _,_,e in entries(w)],lambda e:e['id'],where+' entries')
    for _,block,e in entries(w):
        p=e['prescription']; loc=where+'/'+e['id']; load=p['loading']
        if block['mode']=='circuit':
            require(p['sets']==1 and p['rest_seconds']=={'min':0,'max':0},loc,'circuit entries must have one set and zero entry rest')
        if 'target_kg' in load:
            require(load['target_kg']['min']>0,loc,'target load must be positive')
            require(load['type']!='assisted' or load['method']=='machine',loc,'kg assistance only for machines')
        if 'band_label' in load: require(load['method']=='band',loc,'band label requires band assistance')
        if p['laterality']=='alternating': require(p['target']['type']=='repetitions',loc,'alternating targets count total repetitions')
        index(e.get('substitutions',[]),key,loc+' substitutions')
        track=set(p.get('tracking',[]))
        require('weight_kg' not in track or load['type']=='external',loc,'weight tracking requires external loading')
        require('assistance_kg' not in track or load.get('method')=='machine',loc,'assistance kg tracking requires machine assistance')
        require('band_label' not in track or load.get('method')=='band',loc,'band tracking requires band assistance')
        require('assistance_method' not in track or load['type']=='assisted',loc,'assistance tracking requires assisted loading')

def validate_program(p):
    ws=index(p['workouts'],lambda x:x['id'],'workouts')
    for w in ws.values(): validate_workout(w)
    index(p['schedule'],lambda x:x['id'],'schedule slots')
    groups=defaultdict(list)
    for s in p['schedule']:
        where='schedule '+s['id']; weeks=s.get('weeks'); duration=p['duration_weeks']
        if s['type']=='workout': require(s['workout_id'] in ws,where,'unknown workout '+s['workout_id'])
        if weeks is not None:
            require(len(weeks)==len(set(weeks)),where,'duplicate week')
            require(duration is None or max(weeks)<=duration,where,'week exceeds program duration')
        g=(s['weekday'],s['order'])
        for old in groups[g]:
            other=old.get('weeks')
            require(weeks is not None and other is not None and not set(weeks).intersection(other),where,'overlapping weekday/order with '+old['id'])
        groups[g].append(s)
    for r in p.get('references',[]): https(r['url'],'program reference')

def program_refs(p):
    for w in p['workouts']:
        for _,_,e in entries(w):
            yield e['exercise_ref']
            yield from e.get('substitutions',[])

def closure(p, exercises):
    todo=deque(key(r) for r in program_refs(p)); seen=set()
    while todo:
        k=todo.popleft()
        if k in seen: continue
        require(k in exercises,'dependency',f'missing exercise {k}')
        seen.add(k)
        todo.extend(key(r) for r in exercise_refs(exercises[k]))
    return seen

def validate_library(exercises, assets, complete=True):
    for k,e in exercises.items():
        where=f'exercise {k}'
        for r in exercise_refs(e):
            if complete: require(key(r) in exercises,where,f'missing exercise reference {key(r)}')
        for a in asset_refs(e): require(a in assets,where,f'missing asset {a}')
        for v in e.get('media',{}).get('videos',[]): https(v['url'],where,True)
        for i in e.get('media',{}).get('images',[]):
            if 'url' in i: https(i['url'],where)

def timezone(name):
    try: return ZoneInfo(name)
    except (ZoneInfoNotFoundError,ValueError) as e: raise Invalid(f'time_zone: unknown IANA timezone {name}') from e

def validate_session(s, program=None, activation=None, exercises=None):
    zone=timezone(s['time_zone']); start=datetime.fromisoformat(s['started_at'].replace('Z','+00:00'))
    require(start.tzinfo is not None,'session','start must include offset')
    require(start.astimezone(zone).date().isoformat()==s['local_date'],'session','local_date differs from start in timezone')
    ended=s.get('ended_at')
    require(bool(ended)==(s['status']!='in_progress'),'session','end timestamp inconsistent with status')
    if ended:
        end=datetime.fromisoformat(ended.replace('Z','+00:00'))
        require(end.tzinfo is not None and end>=start,'session','end before start or missing offset')
    w=s['snapshot']['workout']; validate_workout(w)
    require(w['id']==s['workout_id'],'session','snapshot workout ID mismatch')
    snaps=index(s['snapshot']['exercises'],key,'session exercise snapshots')
    planned={e['id']:(b,e) for _,b,e in entries(w)}
    for _,e in planned.values(): require(key(e['exercise_ref']) in snaps,'session','missing planned exercise snapshot')
    if program:
        require(pkey(s['program_ref'])==pkey(program),'session','program identity mismatch')
        expected=next((x for x in program['workouts'] if x['id']==w['id']),None)
        require(expected==w,'session','snapshot differs from supplied immutable program')
        if 'schedule_slot_id' in s:
            require(any(x['id']==s['schedule_slot_id'] and x.get('workout_id')==w['id'] for x in program['schedule']),'session','invalid schedule slot')
    if activation:
        require(s.get('activation_id')==activation['id'] and pkey(s['program_ref'])==pkey(activation['program_ref']),'session','activation mismatch')
    for item in index(s['entries'],lambda e:e['entry_id'],'session entries').values():
        loc='session entry '+item['entry_id']; require(item['entry_id'] in planned,loc,'unknown planned entry')
        block,e=planned[item['entry_id']]; p=e['prescription']; actual=key(item['performed_exercise_ref']); original=key(e['exercise_ref'])
        allowed={original,*[key(r) for r in e.get('substitutions',[])]}
        # Library alternatives are suggestions, not implicit authorization.
        # Explicit entry substitutions remain verifiable from a historical snapshot.
        require(actual in allowed,loc,'performed exercise not a permitted substitute')
        require(actual in snaps,loc,'missing performed exercise snapshot')
        basis=item.get('loading_basis'); load=p['loading']
        if actual==original:
            require(basis is None or (load['type']=='external' and basis==load['basis']),loc,'loading basis mismatch')
        seen=set()
        for r in item['sets']:
            i,j,side=r['round_index'],r['set_index'],r.get('side'); k=(i,j,side)
            require(k not in seen,loc,f'duplicate set {k}'); seen.add(k)
            require(i<=(block.get('rounds',1)) and j<=p['sets'],loc,'set/round exceeds prescription')
            require((side in ('left','right')) if p['laterality']=='per_side' else side is None,loc,'invalid set side')
            m=r['metrics']
            if 'weight_kg' in m: require(basis is not None,loc,'actual weight requires loading basis')
            if actual==original:
                require('weight_kg' not in m or load['type']=='external',loc,'weight on nonexternal exercise')
                require('assistance_kg' not in m or load.get('method')=='machine',loc,'kg assistance on non-machine exercise')
                require('band_label' not in m or load.get('method')=='band',loc,'band label on non-band exercise')
                require('assistance_method' not in m or (load['type']=='assisted' and m['assistance_method'] in (load['method'],'none')),loc,'assistance method mismatch')

class Compiler:
    def __init__(self,schema=ROOT/'fitness.schema.json'):
        self.schema=read_document(schema)
        Draft202012Validator.check_schema(self.schema)
    def structural(self,d,expected=None):
        json_compatible(d)
        require(isinstance(d,dict),'document','expected object')
        require(d.get('schema_version')=='1.0','document','unsupported schema version')
        kind=d.get('kind'); require(isinstance(kind,str) and kind in KINDS,'document','unknown kind')
        require(expected is None or kind==expected,'document',f'expected {expected}, got {kind}')
        validator=Draft202012Validator({'$schema':self.schema['$schema'],'$defs':self.schema['$defs'],'$ref':'#/$defs/'+KINDS[kind]},format_checker=FormatChecker())
        errors=list(validator.iter_errors(d))
        if errors:
            e=errors[0]; details='; '.join(f'{x.json_path}: {x.message[:300]}' for x in e.context[:5])
            raise Invalid(f'{e.json_path}: {e.message[:500]}'+(f' ({details})' if details else ''))
        ranges(d)
    def load_libraries(self,paths):
        ex={}; assets={}
        for path in paths:
            d=read_document(path); self.structural(d,'exercise_library')
            local_ex=index(d['exercises'],key,str(path)); local_assets=index(d['assets'],lambda a:a['id'],str(path))
            for k,e in local_ex.items():
                require(k not in ex or ex[k]==e,str(path),f'conflicting exercise {k}'); ex[k]=e
            for a in local_assets.values():
                normalized=embed(a,Path(path).parent); k=a['id']
                require(k not in assets or assets[k]==normalized,str(path),f'conflicting asset {k}'); assets[k]=normalized
        validate_library(ex,assets)
        return ex,assets
    def compile(self,program,ex,assets):
        self.structural(program,'training_program'); validate_program(program)
        selected=closure(program,ex)
        chosen=[ex[k] for k in sorted(selected)]
        media=set().union(*(asset_refs(e) for e in chosen))
        for a in media: require(a in assets,'bundle',f'missing asset {a}')
        b={'schema_version':'1.0','kind':'portable_program','program':program,'exercises':chosen,'assets':[assets[a] for a in sorted(media)]}
        self.validate_bundle(b)
        return b
    def validate_bundle(self,b):
        self.structural(b,'portable_program'); validate_program(b['program'])
        require(len(encode(b))<=MAX_DOCUMENT,'bundle','serialized JSON exceeds 20 MiB')
        ex=index(b['exercises'],key,'bundle exercises'); assets=index(b['assets'],lambda a:a['id'],'bundle assets')
        validate_library(ex,assets)
        required=closure(b['program'],ex)
        require(required==set(ex),'bundle','exercise list must equal dependency closure')
        media=set().union(*(asset_refs(e) for e in ex.values()))
        require(media==set(assets),'bundle','asset list must equal referenced assets')
        for a in assets.values(): embed(a)
    def validate(self,d,root=None,program=None,activation=None,exercises=None):
        self.structural(d); kind=d['kind']
        if kind=='training_program':
            validate_program(d)
            if exercises is not None: closure(d,exercises)
        elif kind=='portable_program': self.validate_bundle(d)
        elif kind=='exercise_library':
            ex=index(d['exercises'],key,'library exercises'); a=index(d['assets'],lambda x:x['id'],'library assets')
            validate_library(ex,a,complete=exercises is None)
            if exercises is not None:
                for e in ex.values():
                    for r in exercise_refs(e): require(key(r) in ex or key(r) in exercises,'library',f'missing exercise reference {key(r)}')
            for asset in a.values(): embed(asset,root)
        elif kind=='training_session': validate_session(d,program,activation,exercises)
        elif kind=='program_activation':
            timezone(d['time_zone'])
            if program: require(pkey(d['program_ref'])==pkey(program),'activation','program mismatch')
        elif kind=='program_registry':
            index(d['programs'],lambda x:pkey(x['program_ref']),'registry identities')
            index(d['programs'],lambda x:x['bundle_path'],'registry paths')
            for item in d['programs']:
                relative_path(item['bundle_path'],'registry')
                if root is not None:
                    b=read_document(safe_path(root,item['bundle_path'],'registry')); self.validate_bundle(b)
                    require(pkey(b['program'])==pkey(item['program_ref']) and b['program']['name']==item['name'],'registry','bundle metadata mismatch')
        return d

def canonical_bundle(b):
    return {**b,'exercises':sorted(b['exercises'],key=key),'assets':sorted(b['assets'],key=lambda x:x['id'])}

def atomic_write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name); f.write(data)
    try: tmp.replace(path)
    finally: tmp.unlink(missing_ok=True)

def build(compiler,programs,libraries,out):
    ex,assets=compiler.load_libraries(libraries)
    out=Path(out); existing={}; paths={}; global_ex={}; global_assets={}
    regpath=safe_path(out,'registry.json','output')
    def record_dependencies(b):
        for e in b['exercises']:
            k=key(e); require(k not in global_ex or global_ex[k]==e,'build',f'published exercise revision conflict {k}'); global_ex[k]=e
        # Asset IDs are scoped to a bundle; exercise revision immutability also protects its image bytes.
        amap={a['id']:a for a in b['assets']}
        for e in b['exercises']:
            for a in asset_refs(e):
                k=(key(e),a); require(k not in global_assets or global_assets[k]==amap[a],'build',f'published asset conflict {k}'); global_assets[k]=amap[a]
    if regpath.exists():
        registry=read_document(regpath); compiler.validate(registry,root=out)
        for item in registry['programs']:
            k=pkey(item['program_ref']); b=read_document(safe_path(out,item['bundle_path'],'output'))
            existing[k]=canonical_bundle(b); paths[k]=item['bundle_path']; record_dependencies(b)
    staged={}; seen=set()
    for path in programs:
        p=read_document(path); b=compiler.compile(p,ex,assets); k=pkey(p)
        require(k not in seen,'build',f'duplicate source program {k}'); seen.add(k)
        require(k not in existing or canonical_bundle(b)==existing[k],'build',f'immutable published program conflict {k}; increment version')
        record_dependencies(b)
        rel=paths.get(k,f'programs/{k[0]}--{k[1]}.json')
        dest=safe_path(out,rel,'output')
        require(rel not in [v for i,v in paths.items() if i!=k],'build','bundle path collision')
        if dest.exists():
            old=read_document(dest); compiler.validate_bundle(old)
            require(canonical_bundle(old)==canonical_bundle(b),'build',f'output file conflict: {dest}')
        existing[k]=canonical_bundle(b); paths[k]=rel; staged[dest]=encode(b)
    registry={'schema_version':'1.0','kind':'program_registry','programs':[{'program_ref':{'id':k[0],'version':k[1]},'name':existing[k]['program']['name'],'bundle_path':paths[k]} for k in sorted(existing)]}
    compiler.validate(registry)
    # All validation precedes publishing; registry last. Per-file atomic replace, not a multi-file transaction.
    for dest,data in staged.items(): atomic_write(dest,data)
    atomic_write(regpath,encode(registry))
    return registry

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--schema',type=Path,default=ROOT/'fitness.schema.json')
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('build',help='compile programs and update registry')
    p.add_argument('--program',type=Path,nargs='+',default=None)
    p.add_argument('--library',type=Path,nargs='+',default=None)
    p.add_argument('--out',type=Path,default=ROOT/'data')
    p=sub.add_parser('validate',help='validate a document or a group of libraries')
    p.add_argument('files',type=Path,nargs='+'); p.add_argument('--library',type=Path,nargs='+'); p.add_argument('--program',type=Path); p.add_argument('--activation',type=Path)
    p.add_argument('--data-root',type=Path,help='resolve registry files against this directory')
    args=parser.parse_args(argv)
    try:
        c=Compiler(args.schema)
        if args.command=='build':
            ps=args.program or sorted((ROOT/'programs').glob('*.yaml')); ls=args.library or sorted(ROOT.glob('exercises-*.yaml'))
            require(ps and ls,'build','no source programs or libraries found')
            reg=build(c,ps,ls,args.out); print(f'OK: {len(reg["programs"])} published program version(s) in {args.out}')
        else:
            ds=[read_document(p) for p in args.files]
            if all(isinstance(d,dict) and d.get('kind')=='exercise_library' for d in ds):
                ex,a=c.load_libraries([*args.files,*(args.library or [])]); print(f'OK: {len(ex)} exercise revisions, {len(a)} assets'); return 0
            ex=c.load_libraries(args.library)[0] if args.library else None
            prog=read_document(args.program) if args.program else None
            if prog: c.structural(prog,'training_program'); c.validate(prog,exercises=ex)
            act=read_document(args.activation) if args.activation else None
            if act: c.structural(act,'program_activation'); c.validate(act,program=prog)
            for path,d in zip(args.files,ds):
                c.validate(d,root=args.data_root if isinstance(d,dict) and d.get('kind')=='program_registry' else path.parent,program=prog,activation=act,exercises=ex); print(f'OK: {path}')
                if d.get('kind')=='training_program' and ex is None: print('  Note: exercise references not checked; supply --library.')
                if d.get('kind')=='program_registry' and args.data_root is None: print('  Note: bundle files not checked; supply --data-root.')
        return 0
    except (Invalid,OSError,yaml.YAMLError,ValueError,RecursionError) as e:
        print(f'ERROR: {e}',file=sys.stderr); return 1

if __name__=='__main__': sys.exit(main())
