"""Check every plan in the actual build, without assuming any particular plan IDs."""
import argparse, functools, http.server, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
from renderer_smoke import ROOT,simulate
from scripts.form import read_document

def run(site,simulated,chromium):
    server=None
    registry=read_document(site/'data/registry.json');programs=registry['programs']
    if not simulated:
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=site));threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=chromium,args=['--no-sandbox']);page=browser.new_page(viewport={'width':390,'height':844});page.set_default_timeout(12000);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            if simulated:simulate(page,site)
            else:page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.wait_for_function("!document.querySelector('#program').disabled && document.querySelector('#program').options.length>0")
            assert page.locator('#program option').count()==len(programs)
            for i,r in enumerate(programs):
                b=read_document(site/'data'/r['bundle_path']);p=b['program'];page.locator('#program').select_option(str(i));page.wait_for_function("s=>document.querySelector('#status').textContent.includes(s)",arg=f"{len(p['workouts'])} workout templates");page.wait_for_function("ids=>JSON.stringify([...document.querySelectorAll('[data-workout]')].map(e=>e.dataset.workout))===JSON.stringify(ids)",arg=[w['id'] for w in p['workouts']]);assert page.evaluate('document.documentElement.scrollWidth')==390
                for w in p['workouts']:
                    page.locator(f'[data-workout="{w["id"]}"]').click();page.wait_for_function('name=>document.querySelector(".workout-head h2")?.textContent===name',arg=w['name']);assert page.locator('.exercise').count()>0
                print(f'PASS {p["id"]} {p["version"]}: {len(p["workouts"])} workout templates',flush=True)
            assert not errors,errors;browser.close()
    finally:
        if server:server.shutdown()
    print(f'{len(programs)} published program version(s) checked ({"simulated fetch" if simulated else "live HTTP"}).')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--site',type=Path,default=ROOT/'docs');p.add_argument('--simulated',action='store_true');p.add_argument('--chromium');a=p.parse_args();run(a.site,a.simulated,a.chromium)
