"""Regression and rejection cases for the FWS 1.0 compiler."""
import copy
import json
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
import yaml
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import form

ROOT=form.ROOT
FIX=ROOT/'tests'/'fixtures'
LIBS=sorted((FIX/'reference').glob('exercises-*.json'))
PROGRAM=FIX/'reference'/'program.yaml'

def clone(x): return copy.deepcopy(x)

def first(p): return next(form.entries(p['workouts'][0]))[2]

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c=form.Compiler(); cls.ex,cls.assets=cls.c.load_libraries(LIBS)
        cls.p=form.read_document(PROGRAM); cls.b=cls.c.compile(cls.p,cls.ex,cls.assets)
        cls.s=form.read_document(FIX/'example-session.json')
    def reject_program(self,p,match):
        with self.assertRaisesRegex(form.Invalid,match): self.c.compile(p,self.ex,self.assets)
    def reject_bundle(self,b,match):
        with self.assertRaisesRegex(form.Invalid,match): self.c.validate_bundle(b)
    def reject_session(self,s,match):
        with self.assertRaisesRegex(form.Invalid,match): self.c.validate(s)
    def test_reference_regression(self):
        old=form.read_document(FIX/'reference'/'bundle.json')
        self.assertEqual(form.canonical_bundle(old),self.b)
        self.assertEqual(hashlib.sha256(form.encode(self.b)).hexdigest(),(FIX/'reference.sha256').read_text().strip())
        self.assertEqual((len(self.ex),len(self.assets)),(52,52))
        self.assertEqual((len(self.b['exercises']),len(self.b['assets'])),(45,45))
        self.assertEqual(len(self.p['workouts']),6)
        self.assertEqual(sum(1 for w in self.p['workouts'] for _ in form.entries(w)),50)
    def test_all_six_example_kinds(self):
        for p in FIX.glob('example-*'):
            with self.subTest(p=p.name): self.c.validate(form.read_document(p),root=p.parent if p.suffix=='.yaml' and 'exercises' in p.name else None)
    def test_determinism(self):
        ex,a=self.c.load_libraries(list(reversed(LIBS)))
        self.assertEqual(form.encode(self.b),form.encode(self.c.compile(self.p,ex,a)))
    def test_dependency_cycle(self):
        ex=clone(self.ex); a=first(self.p)['exercise_ref']; k=form.key(a)
        other=next(k2 for k2 in ex if k2!=k)
        ex[k]['alternatives']=[{'id':other[0],'revision':other[1]}]
        ex[other]['alternatives']=[a]
        self.assertIn(other,form.closure(self.p,ex))
    def test_missing_reference(self):
        p=clone(self.p); first(p)['exercise_ref']['revision']=99; self.reject_program(p,'missing exercise')
    def test_missing_transitive_reference(self):
        b=clone(self.b); b['exercises'][0]['alternatives']=[{'id':'missing','revision':1}]; self.reject_bundle(b,'missing exercise reference')
    def test_duplicate_entry(self):
        p=clone(self.p); block=p['workouts'][0]['phases'][0]['blocks'][0]; block['entries'].append(clone(block['entries'][0])); self.reject_program(p,'duplicate')
    def test_duplicate_slot(self):
        p=clone(self.p); p['schedule'].append(clone(p['schedule'][0])); self.reject_program(p,'duplicate')
    def test_overlap(self):
        p=clone(self.p); s=clone(p['schedule'][0]); s['id']='other'; s['weeks']=[2]; p['schedule'].append(s); self.reject_program(p,'overlapping')
    def test_disjoint_weeks(self):
        p=clone(self.p); p['schedule'][0]['weeks']=[1]; s=clone(p['schedule'][0]); s['id']='other'; s['weeks']=[2]; p['schedule'].append(s); self.c.compile(p,self.ex,self.assets)
    def test_week_out_of_range(self):
        p=clone(self.p); p['schedule'][0]['weeks']=[9]; self.reject_program(p,'exceeds program duration')
    def test_bad_workout_reference(self):
        p=clone(self.p); p['schedule'][0]['workout_id']='nope'; self.reject_program(p,'unknown workout')
    def test_bad_range(self):
        p=clone(self.p); first(p)['prescription']['rest_seconds']={'min':100,'max':1}; self.reject_program(p,'min must not exceed max')
    def test_invalid_sets(self):
        p=clone(self.p); first(p)['prescription']['sets']=-1; self.reject_program(p,'minimum|less than')
    def test_unknown_field(self):
        p=clone(self.p); p['unknown']=True; self.reject_program(p,'Additional properties')
    def test_bad_circuit(self):
        p=clone(self.p); block=p['workouts'][0]['phases'][0]['blocks'][0]; block.update(mode='circuit',rounds=3,between_entries_seconds=0,between_rounds_seconds=60); self.reject_program(p,'circuit entries')
    def test_valid_circuit(self):
        p=clone(self.p); block=p['workouts'][0]['phases'][0]['blocks'][0]; block.update(mode='circuit',rounds=3,between_entries_seconds=0,between_rounds_seconds=60)
        for e in block['entries']: e['prescription'].update(sets=1,rest_seconds={'min':0,'max':0})
        self.c.compile(p,self.ex,self.assets)
    def test_band_kg(self):
        p=clone(self.p); first(p)['prescription']['loading']={'type':'assisted','method':'band','target_kg':{'min':2,'max':4}}; self.reject_program(p,'kg assistance only')
    def test_unsafe_video(self):
        b=clone(self.b); b['exercises'][0]['media']['videos']=[{'title':'fake','url':'https://youtube.com.evil.example/watch?v=a','link_type':'tutorial'}]; self.reject_bundle(b,'video host')
    def test_missing_asset(self):
        b=clone(self.b); b['assets'].pop(); self.reject_bundle(b,'missing asset')
    def test_mime_mismatch(self):
        b=clone(self.b); b['assets'][0]['mime_type']='image/jpeg'; self.reject_bundle(b,'MIME')
    def test_bad_base64(self):
        b=clone(self.b); b['assets'][0]['base64']='!!!!'; self.reject_bundle(b,'invalid base64')
    def test_extra_dependency(self):
        b=clone(self.b); used={form.key(e) for e in b['exercises']}; e=clone(next(e for k,e in self.ex.items() if k not in used)); e.pop('media',None); e.pop('alternatives',None); e.pop('progressions',None); b['exercises'].append(e); self.reject_bundle(b,'dependency closure')
    def test_unsafe_path(self):
        for path in ('../secret','a/../../b','/etc/passwd','a\\b','a/%2e%2e/b','https://foo'):
            with self.subTest(path=path),self.assertRaises(form.Invalid): form.relative_path(path,'test')
    def test_symlink(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); (root/'link').symlink_to(ROOT/'assets',target_is_directory=True)
            with self.assertRaisesRegex(form.Invalid,'symlink'): form.safe_path(root,'link/x.png','test')
    def test_strict_input(self):
        with tempfile.TemporaryDirectory() as t:
            for i,(suffix,text) in enumerate([('yaml','x: 1\nx: 2'),('yaml','x: &a 1\ny: *a'),('yaml','x: !!str 1'),('yaml','x: 2026-01-01'),('json','{"x":1,"x":2}'),('json','{"x":NaN}')]):
                p=Path(t)/f'{i}.{suffix}'; p.write_text(text)
                with self.subTest(text=text),self.assertRaises(form.Invalid): form.read_document(p)
    def test_session_bad_date(self):
        s=clone(self.s); s['local_date']='2026-12-17'; self.reject_session(s,'local_date differs')
    def test_session_bad_timezone(self):
        s=clone(self.s); s['time_zone']='Mars/Olympus'; self.reject_session(s,'unknown IANA')
    def test_session_bad_end(self):
        s=clone(self.s); s['ended_at']='2026-12-16T16:00:00+01:00'; self.reject_session(s,'end before start')
    def test_session_duplicate_set(self):
        s=clone(self.s); s['entries'][0]['sets'].append(clone(s['entries'][0]['sets'][0])); self.reject_session(s,'duplicate set')
    def test_session_bad_round(self):
        s=clone(self.s); s['entries'][0]['sets'][0]['round_index']=2; self.reject_session(s,'exceeds prescription')
    def test_session_bad_side(self):
        s=clone(self.s); s['entries'][0]['sets'][0]['side']='left'; self.reject_session(s,'invalid set side')
    def test_session_exceeds_target_allowed(self):
        s=clone(self.s); s['entries'][0]['sets'][0]['metrics']['reps']=12; self.c.validate(s)
    def test_session_missing_metrics_allowed(self):
        s=clone(self.s); s['entries'][0]['sets'][0]['metrics']={}; self.c.validate(s)
    def test_build_versioning(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); out=root/'data'; form.build(self.c,[PROGRAM],LIBS,out)
            files={p.relative_to(out):p.read_bytes() for p in out.rglob('*.json')}
            form.build(self.c,[PROGRAM],list(reversed(LIBS)),out)
            self.assertEqual(files,{p.relative_to(out):p.read_bytes() for p in out.rglob('*.json')})
            p=clone(self.p); p['name']='Changed'; new=root/'new.yaml'; new.write_text(yaml.safe_dump(p))
            with self.assertRaisesRegex(form.Invalid,'immutable published program conflict'): form.build(self.c,[new],LIBS,out)
            self.assertEqual(files,{p.relative_to(out):p.read_bytes() for p in out.rglob('*.json')})
            p['version']='2.1.0'; new.write_text(yaml.safe_dump(p)); reg=form.build(self.c,[new],LIBS,out)
            self.assertEqual(len(reg['programs']),2); self.c.validate(reg,root=out)
            for k,v in files.items():
                if k.name!='registry.json': self.assertEqual((out/k).read_bytes(),v)

if __name__=='__main__': unittest.main()
