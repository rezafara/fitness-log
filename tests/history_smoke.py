"""History UI + storage integration. Use --simulated for blocked browser origins.
Simulated mode uses a test-only transactional IndexedDB double, not disk storage.
Normal mode serves the actual app and tests real IndexedDB + reload.
"""
import argparse, functools, http.server, threading, tempfile, json
from pathlib import Path
from playwright.sync_api import sync_playwright
from renderer_smoke import ROOT,simulate,reference_site
from scripts.form import Compiler,read_document

def run(simulated,chromium,preview=None):
    with reference_site() as docs: return run_site(docs,simulated,chromium,preview)

def run_site(docs,simulated,chromium,preview=None):
    compiler=Compiler(ROOT/'fitness.schema.json');passed=[]
    def check(name,value=True):
        assert value,name
        passed.append(name);print('PASS',name,flush=True)
    server=None
    if not simulated:
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=docs));threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox']);page=browser.new_page(viewport={'width':390,'height':844},device_scale_factor=1,is_mobile=True,has_touch=True,accept_downloads=True);page.set_default_timeout(5000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept('2026-12-13') if d.type=='prompt' else d.accept())
            if simulated:simulate(page,docs)
            else:page.goto(f'http://127.0.0.1:{server.server_port}/',timeout=5000)
            page.wait_for_function("document.querySelector('#status').textContent.includes('6 workout templates')")
            def saved():page.wait_for_function("document.querySelector('#storage-status').textContent==='Saved on this device'")
            def open_c():page.locator('[data-workout="day_c"]').click()
            def c():return page.locator('[data-entry="romanian_deadlift"]').first
            def expand():c().locator('.set-detail[data-set="1"] summary').click();return c().locator('.set-detail[data-set="1"]')
            open_c();s=expand();s.get_by_label('Weight (kg)').fill('100');s.get_by_label('Reps',exact=True).fill('8');s.get_by_label('RIR',exact=True).fill('2');s.get_by_label('Set 1 status').select_option('completed');saved();check('Autosave acknowledges transaction completion')
            if simulated:
                reopened=page.evaluate('async()=>{const db=new PersistentSessions();await db.init();return [...db.drafts.values()]}');check('Independent database instance rehydrates draft',len(reopened)==1 and next(e for e in reopened[0]['entries'] if e['entry_id']=='romanian_deadlift')['sets'][0]['metrics']['weight_kg']==100)
            else:
                page.reload();page.wait_for_function("document.querySelector('#status').textContent.includes('6 workout templates')");open_c();check('Native IndexedDB survives reload',c().locator('.set-button.done').count()==1)
            page.get_by_role('button',name='History & backups').click();check('Unfinished workout appears in history',page.locator('#history').get_by_role('button',name='Resume',exact=True).count()==1)
            page.locator('#history').get_by_role('button',name='Resume',exact=True).click();page.wait_for_function("document.querySelector('.workout-head h2').textContent.includes('Lower')");check('Resume restores recorded completion',c().locator('.set-button.done').count()==1)
            with page.expect_download() as dl:page.get_by_role('button',name='Finish & export JSON').click()
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'session.json';dl.value.save_as(path);s=read_document(path);compiler.validate(s,program=read_document(ROOT/'tests/fixtures/reference/program.yaml'));check('Saved session exports valid FWS data',s['status']=='completed')
            saved();check('Finished draft is replaced with fresh workout',c().locator('.set-button.done').count()==0);check('Saved history lists completed workout',page.locator('#history details summary').filter(has_text='completed').count()==1);check('Previous performance appears on matching exercise',c().locator('.previous').count()==1);c().locator('.previous summary').click();check('Previous actual weight and reps shown','100' in c().locator('.previous').inner_text() and 'Reps: 8' in c().locator('.previous').inner_text());check('Working sets not shown for warm-up',page.locator('[data-entry="rdl_ramp"] .previous').count()==0)
            if preview:page.locator('#history').scroll_into_view_if_needed();page.locator('#history details summary').filter(has_text='completed').click();page.screenshot(path=str(preview))
            with page.expect_download() as dl:page.get_by_role('button',name='Backup JSON').click()
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'backup.json';dl.value.save_as(path);backup=json.loads(path.read_text());check('Backup includes history and no empty draft',len(backup['sessions'])==1 and not backup['drafts']);page.locator('#backup-input').set_input_files(str(path));saved();page.wait_for_function("document.querySelector('#toast').textContent.includes('Backup restored')");check('Identical backup restore is idempotent',page.locator('#history details summary').filter(has_text='completed').count()==1)
                conflict=json.loads(json.dumps(backup));conflict['sessions'][0]['notes']='different';path.write_text(json.dumps(conflict));page.locator('#backup-input').set_input_files(str(path));page.wait_for_function("document.querySelector('#toast').textContent.includes('Restore rejected')");saved();check('Conflicting backup rejected without disabling database',page.locator('#history details summary').filter(has_text='completed').count()==1)
            with page.expect_download() as dl:page.get_by_role('button',name='Export CSV').click()
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'history.csv';dl.value.save_as(path);text=path.read_text();check('CSV contains individual metrics', '"weight_kg"' in text and '"100"' in text)
            page.get_by_role('button',name='Start training cycle',exact=True).click();page.wait_for_function("document.querySelector('#dashboard').textContent.includes('Cycle started 2026-12-13')");check('Activation saved and visible');page.get_by_label('Program week').fill('1');page.get_by_label('Program week').press('Tab');check('Partial first week omits slots before start',page.locator('[data-slot="monday_main"]').count()==0)
            if simulated:
                result=page.evaluate('async()=>{const db=new PersistentSessions();await db.init();const a=[...db.activations.values()][0];return {sessions:db.history().length,drafts:db.drafts.size,active:a.status,week:cycleWeek(a,new Date("2026-12-14T12:00:00Z")),next:slotDate(a,2,"monday")}}');check('Reopened database retains session and activation',result['sessions']==1 and result['drafts']==0 and result['active']=='active');check('Monday anchor increments partial week correctly',result['week']==2 and result['next']=='2026-12-14')
            else:
                page.reload();page.wait_for_function("document.querySelector('#status').textContent.includes('6 workout templates')");check('Native reload retains history and activation',page.locator('#history details summary').filter(has_text='completed').count()==1 and 'Cycle started 2026-12-13' in page.locator('#dashboard').inner_text())
            # An old, individually exported FWS session can be added without its program being published.
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/'old-session.json';old=json.loads(json.dumps(s));old['id']='old-session-import-test';old['program_ref']['version']='1.0.0';path.write_text(json.dumps(old));page.locator('#backup-input').set_input_files(str(path));page.wait_for_function("document.querySelector('#toast').textContent.includes('Backup restored')");check('Prior-version individual FWS session imported',page.locator('#history details summary').filter(has_text='completed').count()==2)
            if simulated:
                check('Stale concurrent draft writer cannot overwrite persisted data',page.evaluate('''async()=>{const a=new PersistentSessions(),b=new PersistentSessions();await a.init();await b.init();const value={id:'test-concurrency',notes:'first'};await a.put('concurrency-test',value);let rejected=false;try{await b.put('concurrency-test',{...value,notes:'second'})}catch(e){rejected=true}const c=new PersistentSessions();await c.init();return rejected&&c.get('concurrency-test').notes==='first'}''') )
            check('No uncaught JavaScript errors',not errors);browser.close()
    finally:
        if server:server.shutdown()
    print(f'{len(passed)} history checks passed ({"simulated fetch and test-only IndexedDB double" if simulated else "live HTTP and native IndexedDB"}).')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--simulated',action='store_true');p.add_argument('--chromium',default=None);p.add_argument('--preview',type=Path);args=p.parse_args();run(args.simulated,args.chromium,args.preview)
