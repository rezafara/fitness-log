"""Chromium UI integration test. Serve live HTTP on normal systems; --simulated uses
an inline harness with the shipped HTML/CSS and JS plus intercepted fetch responses.
The latter is suitable for restricted test environments, not a module-loading test.
"""
import argparse, copy, functools, json, re, threading, http.server, tempfile, shutil
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.form import Compiler,read_document
from contextlib import contextmanager


def fixture(compiler):
    ex,assets=compiler.load_libraries(sorted((ROOT/'tests/fixtures/reference').glob('exercises-*.json')))
    def entry(id,exercise,target,laterality='bilateral'):
        return {'id':id,'exercise_ref':{'id':exercise,'revision':1},'prescription':{'sets':1,'target':target,'rest_seconds':{'min':0,'max':0},'laterality':laterality,'loading':{'type':'none'}}}
    circuit={'id':'rounds','name':'Test intervals','mode':'circuit','rounds':2,'between_entries_seconds':15,'between_rounds_seconds':30,'entries':[entry('effort','easy_run',{'type':'distance_m','range':{'min':100,'max':200}}),entry('recovery','stationary_cycling',{'type':'duration_seconds','range':{'min':30,'max':30}})]}
    sequence={'id':'extras','mode':'sequence','entries':[entry('practice','wall_handstand',{'type':'attempts','range':{'min':3,'max':5}}),entry('flex','easy_yoga',{'type':'open'}),entry('rotation','thoracic_rotation',{'type':'repetitions','range':{'min':8,'max':8}},'per_side')]}
    program={'schema_version':'1.0','kind':'training_program','id':'renderer_fixture','version':'1.0.0','name':'Renderer test — not a training recommendation','duration_weeks':2,'schedule':[{'id':'week_one','weekday':'monday','order':1,'type':'workout','workout_id':'mixed_test','weeks':[1]},{'id':'week_two','weekday':'monday','order':1,'type':'rest','label':'Test recovery','weeks':[2]}],'workouts':[{'id':'mixed_test','name':'Unfamiliar mixed workout','category':'mixed','phases':[{'id':'test_phase','name':'Test phase','blocks':[circuit,sequence]}]}]}
    return compiler.compile(program,ex,assets)


@contextmanager
def reference_site():
    """Use a frozen golden program; future user programs do not change test expectations."""
    with tempfile.TemporaryDirectory() as tmp:
        docs=Path(tmp)/'docs';shutil.copytree(ROOT/'docs',docs)
        shutil.rmtree(docs/'data/programs');(docs/'data/programs').mkdir()
        original=ROOT/'tests/fixtures/reference/bundle.json';shutil.copyfile(original,docs/'data/programs/hybrid_calisthenics_v2.json')
        bundle=read_document(original);p=bundle['program'];registry={'schema_version':'1.0','kind':'program_registry','programs':[{'program_ref':{'id':p['id'],'version':p['version']},'name':p['name'],'bundle_path':'programs/hybrid_calisthenics_v2.json'}]}
        (docs/'data/registry.json').write_text(json.dumps(registry))
        # Rebuild the test service worker so only the frozen fixture files are precached.
        sys.path.insert(0,str(ROOT/'scripts'))
        from build_site import make_worker
        make_worker(docs)
        yield docs

def simulate(page,docs):
    html=(docs/'index.html').read_text();html=re.sub(r'<link[^>]+>','',html);html=html.replace('</head>','<style>'+ (docs/'css/style.css').read_text()+'</style></head>');html=re.sub(r'<script type="module"[^>]+></script>','',html)
    model=(docs/'js/model.js').read_text().replace('export ','').replace('import.meta.url','"https://form-test.example/js/model.js"')
    app=re.sub(r'^import .*?;\n','',(docs/'js/app.js').read_text(),flags=re.M).replace('import.meta.url','"https://form-test.example/js/app.js"')
    data={str(x.relative_to(docs)):x.read_text() for x in (docs/'data').rglob('*.json')}
    stub='const __data='+json.dumps(data)+'; window.fetch=async u=>{let k=new URL(u).pathname.slice(1);return new Response(__data[k]??"missing",{status:__data[k]?200:404})};'
    storage=(docs/'js/storage.js').read_text().replace('export ',''); module='const {PersistentSessions,dateInZone,cycleWeek,slotDate,csvSessions,bundleKey,checkProgramConflicts}=(()=>{'+storage+';return {PersistentSessions,dateInZone,cycleWeek,slotDate,csvSessions,bundleKey,checkProgramConflicts}})();'; imports=re.sub(r'^import .*?;\n','',(docs/'js/imports.js').read_text(),flags=re.M).replace('export ','');page.set_content(html);page.add_script_tag(content=(ROOT/'tests/idb_shim.js').read_text()+'\n'+stub+model+'\n'+module+'\n'+imports+'\n'+app)


def run(simulated,chromium,preview=None):
    compiler=Compiler(ROOT/'fitness.schema.json');passed=[]
    def check(name,value=True):
        assert value,name
        passed.append(name);print('PASS',name,flush=True)
    with reference_site() as docs:
        tmp=docs.parent
        bundle=fixture(compiler);(docs/'data/programs/renderer_fixture.json').write_text(json.dumps(bundle));reg=read_document(docs/'data/registry.json');reg['programs'].append({'program_ref':{'id':'renderer_fixture','version':'1.0.0'},'name':bundle['program']['name'],'bundle_path':'programs/renderer_fixture.json'});(docs/'data/registry.json').write_text(json.dumps(reg))
        from build_site import make_worker
        make_worker(docs)
        server=None
        if not simulated:
            server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=docs));threading.Thread(target=server.serve_forever,daemon=True).start()
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox']);page=browser.new_page(viewport={'width':390,'height':844},device_scale_factor=1,is_mobile=True,has_touch=True,accept_downloads=True);page.set_default_timeout(5000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('dialog',lambda d:d.accept())
            if simulated:simulate(page,docs)
            else:page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.wait_for_function("document.querySelector('#status').textContent.includes('6 workout templates')")
            check('Registry and real six-template program loaded',page.locator('.workout-tab').count()==6)
            check('Mobile viewport has no horizontal overflow',page.evaluate('document.documentElement.scrollWidth')==390)
            if preview:page.screenshot(path=str(preview/'form-renderer-dashboard.png'))
            def open_w(id):page.locator(f'[data-workout="{id}"]').click();page.wait_for_timeout(200)
            def card(id):return page.locator(f'[data-entry="{id}"]').first
            def expand(c,n=1):c.locator(f'.set-detail[data-set="{n}"] summary').click();return c.locator(f'.set-detail[data-set="{n}"]')
            open_w('day_a');check('Day A generated all 14 exercises',page.locator('.exercise').count()==14)
            c=card('scapular_pull_up');c.locator('.set-button').first.click();check('Quick completion toggles',c.locator('.set-button.done').count()==1)
            s=expand(c);s.get_by_label('Reps',exact=True).fill('8');check('Set form records reps without resetting completion',s.get_by_label('Set 1 status').input_value()=='completed')
            if preview:page.locator('.workout-head').evaluate('(x)=>x.scrollIntoView({block:"start",behavior:"instant"})');page.screenshot(path=str(preview/'form-renderer-workout.png'))
            c.locator('.guide summary').filter(has_text='Technique').click();img=c.locator('img').first;img.scroll_into_view_if_needed();page.wait_for_function('(img)=>img.complete && img.naturalWidth>0',arg=img.element_handle());check('Embedded illustration loads and tutorial links rendered',c.locator('a[href*="youtube"]').count()>0)
            if preview:c.locator('.guide').last.evaluate('(x)=>x.scrollIntoView({block:"start",behavior:"instant"})');page.screenshot(path=str(preview/'form-renderer-technique.png'))
            c.get_by_role('button',name='Rest 30s',exact=True).click();page.wait_for_timeout(250);check('Rest timer starts',page.locator('#timer').is_visible());page.locator('#pause').click();check('Pause and resume',page.locator('#pause').inner_text()=='Resume');page.locator('#pause').click();page.locator('#stop').click();check('Timer dismissed',not page.locator('#timer').is_visible())
            open_w('day_b');check('Day B all exercises',page.locator('.exercise').count()==14)
            s=expand(card('cable_woodchopper'));s.get_by_label('Set 1 left status').select_option('completed');check('One side does not complete a pair',card('cable_woodchopper').locator('.set-button.partial').count()==1);s.get_by_label('Set 1 right status').select_option('completed');check('Both sides complete pair',card('cable_woodchopper').locator('.set-button.done').count()==1)
            s=expand(card('tuck_front_lever'));check('Isometric form',s.get_by_label('Duration (s)').count()==1 and s.get_by_label('Progression level').count()==1)
            open_w('day_c');c=card('romanian_deadlift');s=expand(c);s.get_by_label('Weight (kg)').fill('100');s.get_by_label('Reps',exact=True).fill('8');s.get_by_label('RIR',exact=True).fill('2');s.get_by_label('Set 1 status').select_option('completed');check('Strength metrics',c.locator('.set-button.done').count()==1)
            c=card('hack_squat');c.get_by_label('Exercise substitution').select_option('leg_press@1');check('Explicit replacement and actual weight basis',card('hack_squat').get_by_label('Actual loading basis').count()==1);check('Substitute name rendered', 'Leg press' in card('hack_squat').locator('h4').first.inner_text())
            with page.expect_download() as dl:page.get_by_role('button',name='Finish & export JSON').click()
            out=Path(tmp)/'session.json';dl.value.save_as(out);session=read_document(out);compiler.validate(session,program=read_document(ROOT/'tests/fixtures/reference/program.yaml'));check('Export passes Python structural and semantic session validation',session['status']=='completed');rdl=next(x for x in session['entries'] if x['entry_id']=='romanian_deadlift');check('Actual RDL measurements preserved',rdl['sets'][0]['metrics']=={'weight_kg':100,'reps':8,'rir':2});check('Unattempted sets not fabricated',len(rdl['sets'])==1)
            open_w('cardio_zone_2');s=expand(card('aerobic_main'));check('Cardio fields from schema',s.get_by_label('Duration (s)').count()==1 and s.get_by_label('Distance (m)').count()==1 and s.get_by_label('Heart rate (bpm)').count()==1);card('aerobic_main').get_by_label('Exercise substitution').select_option('outdoor_cycling@1');check('Cardio replacement', 'cycling' in card('aerobic_main').locator('h4').first.inner_text().lower())
            open_w('cardio_endurance');check('Endurance template',page.locator('.exercise').count()==1);open_w('daily_handstand_mobility');check('Mobility template',page.locator('.exercise').count()==6)
            open_w('day_a');check('In-memory draft survives workout changes',card('scapular_pull_up').locator('.set-button.done').count()==1)
            page.locator('#program').select_option('1');page.wait_for_function("document.querySelector('#status').textContent.includes('1 workout templates')");check('Unfamiliar second program loaded',page.locator('.workout-head h2').inner_text()=='Unfamiliar mixed workout');check('Circuit rounds render in order',page.locator('.round').count()==2 and page.locator('.round .exercise').count()==4);check('No rest after last circuit entry',page.locator('.round').last.locator('button').filter(has_text=re.compile(r'^Rest ')).count()==1)
            s=expand(card('effort'));check('Distance target form',s.get_by_label('Distance (m)').count()==1);s=expand(card('practice'));check('Attempt target form',s.get_by_label('Attempts').count()==1);check('Open activity does not invent metrics',card('flex').locator('.metrics input').count()==0);page.get_by_label('Program week').fill('2');page.get_by_label('Program week').press('Tab');check('Week-specific schedule switches to rest',page.locator('.schedule').get_by_text('Test recovery').count()==1 and page.locator('[data-slot="week_one"]').count()==0)
            page.locator('#program').select_option('0');page.wait_for_function("document.querySelector('#status').textContent.includes('6 workout templates')");open_w('day_a');check('In-memory draft survives switching plans',card('scapular_pull_up').locator('.set-button.done').count()==1);check('No uncaught JavaScript errors',not errors);browser.close()
        if server:server.shutdown()
    print(f'{len(passed)} UI checks passed ({"simulated fetch" if simulated else "live HTTP"}).')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--simulated',action='store_true');p.add_argument('--chromium',default=None);p.add_argument('--preview-dir',type=Path);args=p.parse_args();run(args.simulated,args.chromium,args.preview_dir)
