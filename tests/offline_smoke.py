"""Live browser check: service worker install, cached app reload, IndexedDB offline."""
import functools, http.server, threading
from playwright.sync_api import sync_playwright
from renderer_smoke import ROOT,reference_site

def run():
    with reference_site() as docs: return run_site(docs)

def run_site(docs):
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=docs));threading.Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(args=['--no-sandbox']);context=browser.new_context(viewport={'width':390,'height':844});page=context.new_page();page.set_default_timeout(15000);url=f'http://127.0.0.1:{server.server_port}/'
            page.goto(url);page.wait_for_function("document.querySelector('#status').textContent.includes('6 workout templates')");page.wait_for_function('!!navigator.serviceWorker.controller');page.wait_for_function("document.querySelector('#offline-status').textContent.includes('Offline cache ready')");print('PASS service worker installed and controls the page')
            page.locator('[data-workout="day_c"]').click();page.locator('[data-entry="romanian_deadlift"] .set-button').first.click();page.wait_for_function("document.querySelector('#storage-status').textContent==='Saved on this device'")
            context.set_offline(True);page.reload();page.wait_for_function("document.querySelector('#status').textContent.includes('6 workout templates')");page.locator('[data-workout="day_c"]').click();assert page.locator('[data-entry="romanian_deadlift"] .set-button.done').count()==1;print('PASS offline reload restores cached program and saved draft');browser.close()
    finally:server.shutdown()
if __name__=='__main__':run()
