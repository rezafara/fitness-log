"""Import/export integration, valid and malformed bundles. --simulated uses the prior harness."""
import argparse, copy, functools, http.server, json, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from renderer_smoke import ROOT, simulate, fixture, reference_site
from scripts.form import Compiler, read_document

def run(simulated, chromium):
    with reference_site() as docs: return run_site(docs,simulated,chromium)

def run_site(docs,simulated,chromium):
    compiler=Compiler(ROOT/'fitness.schema.json'); original=read_document(docs/'data/programs/hybrid_calisthenics_v2.json'); bundle=fixture(compiler); checks=[]; server=None
    def check(name, value=True):
        assert value, name
        checks.append(name); print('PASS', name, flush=True)
    if not simulated:
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=docs));threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox']);page=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,accept_downloads=True);page.set_default_timeout(10000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
            if simulated:simulate(page,docs)
            else:page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.wait_for_function("document.querySelector('#status').textContent.includes('6 workout templates')")
            def upload(data,reject=False, raw=False):
                page.evaluate("document.querySelector('#toast').textContent=''")
                content=data if raw else json.dumps(data)
                page.locator('#program-input').set_input_files({'name':'test.json','mimeType':'application/json','buffer':content.encode()})
                page.wait_for_function("document.querySelector('#toast').textContent.includes("+json.dumps('Import rejected' if reject else 'Program imported')+") && !document.querySelector('#import-program').disabled")
            # A separately compiled, unfamiliar program with actual assets.
            upload(bundle);check('Portable program imported',page.locator('#program option').count()==2 and 'local' in page.locator('#program option:checked').inner_text());check('Imported workout rendered',page.locator('[data-workout="mixed_test"]').count()==1)
            with page.expect_download() as dl:page.locator('#export-program').click()
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'export.json';dl.value.save_as(path);out=read_document(path);compiler.validate_bundle(out);check('Export matches portable input',out==bundle)
            # Save a draft on the imported plan, then check recovery.
            page.locator('[data-workout="mixed_test"]').click();page.locator('.set-button').first.click();page.wait_for_function("document.querySelector('#storage-status').textContent==='Saved on this device'")
            if simulated:
                check('Imported program survives storage reopen',page.evaluate('async()=>{const s=new PersistentSessions();await s.init();return s.programs.has("renderer_fixture@1.0.0")&&s.drafts.size===1}'))
            else:
                page.reload();page.wait_for_function("document.querySelectorAll('#program option').length===2");page.locator('#program').select_option(label='Renderer test — not a training recommendation · v1.0.0 · local');page.locator('[data-workout="mixed_test"]').click();check('Native reload restores imported program and draft',page.locator('.set-button.done').count()==1)
            upload(bundle);check('Same import is idempotent',page.locator('#program option').count()==2)
            conflict=copy.deepcopy(bundle);conflict['program']['name']='Different name';upload(conflict,True);check('Conflicting local program version rejected')
            conflict=copy.deepcopy(original);conflict['program']['name']='Conflicting published';upload(conflict,True);check('Conflicting published version rejected')
            conflict=copy.deepcopy(bundle);conflict['program']['version']='1.1.0';conflict['exercises'][0]['name']='Changed same revision';upload(conflict,True);check('Exercise revision conflict across programs rejected')
            bad=copy.deepcopy(bundle);bad['program']['version']='1.1.0';bad['program']['workouts'][0]['phases'][0]['blocks'][0]['entries'][0]['exercise_ref']['id']='not_found';upload(bad,True);check('Missing exercise rejected')
            bad=copy.deepcopy(bundle);bad['program']['version']='1.1.0';bad['assets'][0]['base64']=bad['assets'][0]['base64'][:40];upload(bad,True);check('Corrupted image rejected')
            bad=copy.deepcopy(bundle);bad['assets'].append({**bad['assets'][0],'id':'unused_asset'});upload(bad,True);check('Unreferenced asset rejected')
            upload('{"kind":"portable_program","kind":"portable_program"}',True,True);check('Duplicate JSON keys rejected')
            check('Rejected imports leave library unchanged',page.locator('#program option').count()==2)
            with page.expect_download() as dl:page.get_by_role('button',name='Backup JSON').click()
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'backup.json';dl.value.save_as(path);backup=json.loads(path.read_text());check('Version 2 backup includes locally imported program and draft',backup['backup_version']==2 and backup['programs']==[bundle] and len(backup['drafts'])==1)
                if simulated:
                    other=browser.new_page(accept_downloads=True);other.on('dialog',lambda d:d.accept());simulate(other,docs);other.wait_for_function("document.querySelector('#status').textContent.includes('6 workout templates')");other.locator('#backup-input').set_input_files(str(path));other.wait_for_function("document.querySelector('#toast').textContent.includes('Backup restored')");check('Backup restores local program and draft into independent database',other.locator('#program option').count()==2 and other.locator('#history').get_by_role('button',name='Resume',exact=True).count()==1);other.close()
                else:
                    other=browser.new_page();other.on('dialog',lambda d:d.accept());other.goto(f'http://127.0.0.1:{server.server_port}/');other.wait_for_function("document.querySelector('#status').textContent.includes('6 workout templates')");other.locator('#backup-input').set_input_files(str(path));other.wait_for_function("document.querySelector('#toast').textContent.includes('Backup restored')");check('Native backup restores imported library',other.locator('#program option').count()==2);other.close()
            check('No uncaught JavaScript errors',not errors);browser.close()
    finally:
        if server:server.shutdown()
    print(f'{len(checks)} import checks passed ({"simulated fetch and IndexedDB double" if simulated else "live HTTP and native IndexedDB"}).')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--simulated',action='store_true');p.add_argument('--chromium');a=p.parse_args();run(a.simulated,a.chromium)
