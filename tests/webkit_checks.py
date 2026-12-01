"""Safari-engine (WebKit, iPhone 13 profile) checks for the voice membrane placement.
Run from the repo root with the server up: python -m http.server 8765 --bind 127.0.0.1
then: python tests/webkit_checks.py   (needs: python -m playwright install webkit)"""
import time
from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8765/app/index.html?ai=mock"
CENTRED = """(sel)=>{const c=document.querySelector(sel+' .orbgl'),h=document.querySelector(sel);if(!c||!h)return null;
 const r=c.getBoundingClientRect(),q=h.getBoundingClientRect();
 return Math.abs((r.x+r.width/2)-(q.x+q.width/2))<2 && Math.abs((r.y+r.height/2)-(q.y+q.height/2))<2 && Math.abs(r.width-r.height)<2}"""
TEXT_GAP = """([orb, text]) => {
 const halo = document.querySelector(orb + ' .orbgl').getBoundingClientRect();
 const label = document.querySelector(text).getBoundingClientRect();
 return label.top - halo.bottom;
}"""
results = []
def check(name, ok): results.append(ok); print(("PASS " if ok else "FAIL ") + name)

with sync_playwright() as p:
    b = p.webkit.launch(); ctx = b.new_context(**p.devices['iPhone 13']); pg = ctx.new_page()
    pg.goto(URL, wait_until="domcontentloaded", timeout=20000)
    pg.wait_for_function("window.App && App._ready", timeout=30000)
    pg.evaluate("App._state.plan=[{name:'Heel slide',sets:1,reps:3}]; App._go('ready')"); time.sleep(1)
    check("Tab bar: orb canvas is square and centred on the mic button", pg.evaluate(CENTRED, ".tab-mic"))
    check("Tab bar: all four tab buttons visible", pg.evaluate("[...document.querySelectorAll('.tabs .tabpill button')].length") == 4)
    pg.evaluate("App.voice()"); time.sleep(.6)
    if pg.evaluate("App._state.vm.consent"): pg.evaluate("App.voiceConsent(true)")
    time.sleep(1)
    check("Voice mode: orb canvas centred on the orb button", pg.evaluate(CENTRED, ".vm .orb"))
    check("Voice mode: reply clears the orb halo", pg.evaluate(TEXT_GAP, [".vm .orb", ".vm .reply"]) >= 15)
    pg.evaluate("App.endVoice(); App._go('getready')")
    check("Get into position: heading clears the orb halo", pg.evaluate(TEXT_GAP, [".pready", ".ready-position h2"]) >= 15)
    pg.evaluate("App.start()")
    pg.wait_for_function("App._state.screen==='exercise'", timeout=60000); time.sleep(.5)
    check("Session count: orb canvas centred on the count", pg.evaluate(CENTRED, ".pcount"))
    b.close()
print(f"{sum(results)}/{len(results)} passed")
if not all(results):
    raise SystemExit(1)
