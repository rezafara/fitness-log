"""Clean build and release invariants; no live GitHub access required."""
import json, tempfile, unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from build_site import ROOT, build_site, compare_releases, make_worker, SHELL
from form import Compiler, read_document, Invalid

class ReleaseTests(unittest.TestCase):
    def test_worker_determinism_and_version_changes(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'index.html').write_text('one');n,h=make_worker(p);first=(p/'sw.js').read_bytes();self.assertEqual(n,1);self.assertEqual(make_worker(p),(n,h));self.assertEqual(first,(p/'sw.js').read_bytes());(p/'index.html').write_text('two');self.assertNotEqual(make_worker(p)[1],h)
    def test_clean_build(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'site';build_site(out);c=Compiler();r=read_document(out/'data/registry.json');c.validate(r,root=out/'data');self.assertTrue(all((out/p).is_file() for p in SHELL));self.assertEqual((out/'data/fitness.schema.json').read_bytes(),(ROOT/'fitness.schema.json').read_bytes());self.assertFalse((out/'scripts').exists());self.assertFalse((out/'tests').exists());self.assertIn('data/registry.json',(out/'sw.js').read_text());compare_releases(ROOT/'docs/data',out/'data')
    def test_missing_old_release_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);(p/'registry.json').write_text(json.dumps({'programs':[]}));with_old=ROOT/'docs/data';
            if read_document(with_old/'registry.json')['programs']:
                with self.assertRaises(Invalid):compare_releases(with_old,p)
if __name__=='__main__':unittest.main()
