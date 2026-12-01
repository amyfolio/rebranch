"""End-to-end checks for the Rebranch app at 390px phone width.
Run from the BuildHybridAI folder: python -m http.server 8765 --bind 127.0.0.1
then: python tests/ui_checks.py   (Playwright + installed Edge; simulated AI = backend mock)."""
import json, pathlib
from playwright.sync_api import sync_playwright

HERE = pathlib.Path(__file__).parent
SHOTS = HERE / "shots"; SHOTS.mkdir(exist_ok=True)
URL = "http://127.0.0.1:8765/app/index.html?ai=mock&review=1"
results = []
def check(name, ok): results.append({"name": name, "pass": bool(ok)}); print(("PASS " if ok else "FAIL ") + name)

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    pg = b.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
    pg.add_init_script("Object.defineProperty(navigator, 'share', {value: async data => {window.sharedNote=data}})")
    errors = []
    youtube_requests = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: m.type == "error" and errors.append(m.text))
    pg.on("request", lambda r: youtube_requests.append(r.url) if r.url.startswith(("https://i.ytimg.com/", "https://www.youtube-nocookie.com/")) else None)
    pg.route("https://i.ytimg.com/vi/**/mqdefault.jpg", lambda route: route.fulfill(path=HERE.parent / "app/img/body-front.png", content_type="image/png"))
    pg.goto(URL, wait_until="domcontentloaded"); pg.wait_for_function("window.App && App._ready")
    pg.evaluate("async()=>{await App.resetAll(); App.toggleAudio(); App.fast()}")
    st = lambda: pg.evaluate("App._state")
    phone = lambda: pg.inner_text("#phone")
    shot = lambda n: pg.locator("#phone").screenshot(path=str(SHOTS / f"{n}.png"))
    btn = lambda name: pg.locator("#phone").get_by_role("button", name=name, exact=True)
    def small():
        return pg.evaluate("[...document.querySelectorAll('#phone button')].filter(b=>{const r=b.getBoundingClientRect();return r.height>0 && (r.height<48||r.width<48)}).length")
    def overflow():  # .orbgl = decorative voice-orb halo canvas, clipped by #phone (overflow:hidden)
        return pg.evaluate("(()=>{const p=document.querySelector('#phone');return [...p.querySelectorAll('*:not(.orbgl)')].some(e=>e.getBoundingClientRect().right>p.getBoundingClientRect().right+1)})()")

    check("Loads backend mock module", "rebranch-ai.mock.js" in pg.inner_text("#aiSource"))
    pg.evaluate("App.onboard()"); pg.wait_for_function("App._state.screen==='welcome'"); shot("00a-welcome")
    check("0 Onboarding: welcome, one big Next, no tab bar", btn("Next").count() == 1 and pg.locator("#phone .tabs").count() == 0)
    btn("Next").click(); pg.wait_for_function("App._state.screen==='how'"); shot("00b-how")
    check("0 How it works: three steps", pg.locator("#phone .how li").count() == 3)
    pg.evaluate("App.say('next')"); pg.wait_for_function("App._state.screen==='mic'"); shot("00c-mic")
    check("0 Step 3 introduces voice mode: Got it / Try talking now", btn("Got it").count() == 1 and btn("Try talking now").count() == 1)
    btn("Got it").click(); pg.wait_for_function("App._state.screen==='add'")
    check("Normal mode: no 'Say ...' hints anywhere", "Say " not in phone() and "Tap and say" not in phone())
    check("Today without a plan: compact set-up button (56-64 px), no hero button", 56 <= pg.evaluate("document.querySelector('#phone .plan-setup').getBoundingClientRect().height") <= 64 and pg.locator("#phone .cta.huge").count() == 0)
    check("0 Onboarding done -> Today, remembered", pg.evaluate("JSON.parse(localStorage.getItem('pp-app-v1')).onboarded") is True)
    check("1 Today without a plan keeps Today and points to My plan", "Today" in phone() and "No plan yet" in phone() and btn("Set up my plan").count() == 1 and btn("Scan my sheet").count() == 0)
    check("No typing fields anywhere", pg.locator("input:not([type=file]), textarea, select, [contenteditable]").count() == 0)
    shot("01-add")
    btn("Set up my plan").click(); pg.wait_for_function("App._state.screen==='plan'")
    check("1 My plan: one + button in the header", btn("Add to My plan").count() == 1 and btn("Scan my sheet").count() == 0)
    btn("Add to My plan").click()
    check("1 + opens: library or therapist's sheet", btn("Choose from the library").count() == 1 and btn("Scan a therapist's sheet").count() == 1)
    btn("Scan a therapist's sheet").click()
    check("1 Sheet: photo, upload, manual or voice (no auto voice)", btn("Take a photo").count() == 1 and btn("Upload a photo or PDF").count() == 1 and btn("Add manually").count() == 1 and btn("Add by voice").count() == 1 and not st()["listening"] and "application/pdf" in pg.locator("#pick[type=file]").get_attribute("accept"))
    shot("01b-plan-empty")
    btn("Add manually").click()
    pg.get_by_role("textbox", name="Exercise name").fill("Heel slide")
    check("Manual entry accepts a typed name without opening the microphone", btn("Add to my plan").is_enabled() and not st()["listening"] and not st()["vmOpen"])
    btn("Cancel").click()
    btn("Add to My plan").click()
    btn("Scan a therapist's sheet").click()

    # Unreadable path first
    pg.evaluate("App.forceUnreadable()"); btn("Take a photo").click()
    pg.wait_for_function("App._state.screen==='camera'"); shot("02-camera")
    check("2 Camera: one instruction, one shutter, nothing sent until tapped", "Hold your sheet in the frame" in phone() and pg.locator("#phone .shutter").count() == 1)
    pg.wait_for_timeout(1500); check("No auto-capture: still on the camera after waiting", st()["screen"] == "camera")
    pg.locator("#phone .shutter").click(); pg.wait_for_function("App._state.screen==='pages'", timeout=10000)
    pg.wait_for_timeout(2000); check("Normal mode: pages screen waits for a tap (no auto-advance)", st()["screen"] == "pages")
    btn("That's all").click()
    pg.wait_for_function("App._state.screen==='unreadable'", timeout=10000); shot("03-unreadable")
    check("3 Unreadable: two big honest choices", btn("Try again").count() == 1 and btn("Say the exercise name").count() == 1)

    btn("Try again").click(); pg.wait_for_function("App._state.screen==='camera'"); pg.locator("#phone .shutter").click(); pg.wait_for_function("App._state.screen==='pages'", timeout=10000); shot("03b-pages")
    check("2b Got page 1: That's all + Add a page", "Got page 1" in phone() and btn("That's all").count() == 1 and btn("Add a page").count() == 1)
    btn("Add a page").click(); pg.wait_for_function("App._state.screen==='camera'"); pg.locator("#phone .shutter").click(); pg.wait_for_function("App._state.screen==='pages' && App._state.pages.length===2", timeout=10000)
    check("2b Second page counted (2 of 2)", "Got page 2" in phone())
    btn("That's all").click(); pg.wait_for_function("App._state.screen==='readback'", timeout=10000)
    shot("04-readback-1")
    t = phone()
    check("4 Imported plan: all exercises in a review gallery", pg.locator('.review-tile').count() == 2 and "Example heel slide" in t)
    check("Decision B: instructions never copied (notes empty)", all(not (e.get("notes") or "") for e in st()["plan"] or []))
    check("Simulated chip on plan result", pg.locator('#phone .chip.sim[data-route="local-rule"]').count() == 1)
    check("Conflicting doses flagged on the tile, never chosen", "Sheet shows 10 or 15" in t and st()["plan"][1]["reps"] is None)
    check("Imported plan stays a draft until saved", st()["reviewing"] and not pg.evaluate("JSON.parse(localStorage.getItem('pp-app-v1')).plan"))
    pg.get_by_role('button',name='Edit Example seated knee extension',exact=True).click()
    check("Unclear dose is left empty, not guessed", st()["editDraft"]["reps"] is None)
    check("Edit: both sheet numbers offered as big choices, none preselected", btn("10").count() == 1 and btn("15").count() == 1 and pg.locator("#phone .conflict-opts button.on").count() == 0)
    shot("05b-conflict-choice")
    pg.evaluate("App.editSpeak('reps'); App.say('Ten times')")
    pg.wait_for_function("App._state.editDraft.reps===10")
    btn("Done").click()
    check("Spoken dose corrects the selected exercise", st()["plan"][1]["reps"] == 10)
    btn("Save plan").click(); pg.wait_for_function("App._state.screen==='ready'")
    shot("06-ready")
    check("5 Ready: one clear Start", pg.evaluate("document.querySelector('#phone .cta.huge').getBoundingClientRect().height") >= 60)
    check("Plan persisted", pg.evaluate("!!JSON.parse(localStorage.getItem('pp-app-v1')).plan"))

    pg.evaluate("App._command('start')"); pg.wait_for_function("App._state.screen==='getready'"); shot("07-getready")
    check("6 Get ready ring", pg.locator("#phone .ring").count() == 1)
    pg.wait_for_function("App._state.screen==='exercise' && App._state.rep>=1", timeout=15000); shot("08-exercise")
    check("7 One exercise at a time with an 'N of M' progress bar, X opens the pause sheet", "1 of 2" in pg.inner_text("#phone .ptop") and pg.locator("#phone .ptop .bar").count() == 1 and pg.locator("#phone .round.voice").count() == 0)
    check("Count large (>=72px) and fully visible, compact icon controls", pg.evaluate("(()=>{const b=document.querySelector('#phone .pcount b'),body=document.querySelector('#phone .pbody').getBoundingClientRect(),r=b.getBoundingClientRect();return parseFloat(getComputedStyle(b).fontSize)>=72 && r.bottom<=body.bottom+1 && r.top>=body.top-1})()") and pg.locator("#phone .pctl .ibtn").count() >= 2)
    pg.evaluate("App._command('pause')"); r = st()["rep"]; pg.wait_for_timeout(1200)
    check("Voice 'pause' stops the count", st()["paused"] and st()["rep"] == r)
    pg.set_viewport_size({"width": 1230, "height": 634})
    check("Desktop exercise title is centered above the visual and controls", pg.evaluate("""() => {
        const box = s => document.querySelector(s).getBoundingClientRect();
        const top = box('.ptop'), name = box('.pname'), count = box('.pcount'), controls = box('.exercise-stage > .bottom');
        return name.top >= top.bottom + 10 && count.top >= name.bottom + 10
            && Math.abs((name.left + name.right) / 2 - (top.left + top.right) / 2) <= 1
            && controls.top >= count.bottom + 10
            && controls.bottom <= innerHeight + 1;
    }"""))
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.locator("#phone .ptop .round").click(); shot("09-pause-sheet")
    check("Pause sheet: Continue / Skip this one / Finish for today", all(btn(n).count() == 1 for n in ["Continue", "Skip this one", "Finish for today"]))
    btn("Continue").click()
    pg.wait_for_function("App._state.side===2", timeout=20000)
    check("Both sides counted", "Right side" in phone())
    pg.wait_for_function("App._state.screen==='saved'", timeout=20000); shot("10-howfelt")
    pg.evaluate("App.example()"); pg.wait_for_function("App._state.check", timeout=5000); shot("11-saved")
    t = phone()
    check("8 Saved automatically via parseCheckIn, shown as estimate", "Saved" in t and "My estimate" in t and st()["checkRes"]["route"] == "local-rule")
    check("Simulated chip on check-in", pg.locator('#phone .chip.sim').count() >= 1)
    btn("Next exercise").click()
    pg.wait_for_function("App._state.screen==='exercise' && App._state.idx===1", timeout=15000)
    check("Exercise 2 uses the spoken dose (of 10)", "of 10" in phone())
    pg.locator("#phone .ptop .round").click(); btn("Skip this one").click()
    pg.wait_for_function("App._state.screen==='done'"); shot("12-done")
    check("Flow 3: optional note offered at the end", btn("Add a note").count() == 1)
    btn("Add a note").click()
    check("Add note opens a text editor without starting the microphone", pg.get_by_label("Your note").count() == 1 and not st()["listening"] and btn("Save note").is_disabled())
    btn("Dictate").click(); pg.evaluate("App.say('Please check the dose for the knee exercise')")
    pg.wait_for_function("App._state.noteDraft.length>0")
    check("Voice note: transcript lands in the editable field", len(st()["notes"]) == 0 and "Please check the dose" in pg.get_by_label("Your note").input_value())
    pg.get_by_label("Your note").fill("Please check my knee exercise dose")
    btn("Save note").click()
    pg.wait_for_function("App._state.notes.length===1"); shot("12b-note")
    check("Note saved and shown", "Please check my knee exercise dose" in phone())
    btn("Done").click(); pg.wait_for_function("App._state.screen==='log'"); shot("13-log")
    t = phone()
    check("10 Today's log: week strip + logged entry", pg.locator("#phone .week > div").count() == 7 and "Example heel slide" in t)
    check("My log shows my note in its own Notes section", "Notes" in t and pg.locator("#phone .sechead .addpill").count() == 1 and pg.locator("#phone .notetext").count() >= 1)
    check("Saved note contains the corrected transcript", st()["notes"][0]["note"] == "Please check my knee exercise dose")
    btn("Add a note").click()
    pg.get_by_label("Your note").fill("I wrote this myself")
    btn("Save note").click()
    original_at = st()["notes"][1]["at"]
    pg.locator(".note-row", has_text="I wrote this myself").get_by_role("button", name="Edit note").click()
    check("Edit opens the saved note in the same text field", pg.get_by_label("Your note").input_value() == "I wrote this myself")
    pg.get_by_label("Your note").fill("Edited without the microphone")
    btn("Save note").click()
    check("Typing and editing update a single saved note", len(st()["notes"]) == 2 and st()["notes"][1]["at"] == original_at and st()["notes"][1]["source"] == "typed" and st()["notes"][1]["note"] == "Edited without the microphone")
    pg.locator(".note-row", has_text="Edited without the microphone").get_by_role("button", name="Edit note").click()
    pg.get_by_label("Your note").fill("Discard this change")
    btn("Cancel").click()
    check("Cancel leaves the saved note intact", st()["notes"][1]["note"] == "Edited without the microphone")
    btn("Send to my therapist").click(); pg.wait_for_function("App._state.summaryRes", timeout=5000); shot("14-share")
    t = phone()
    check("Flow 4: three share choices, all on", pg.locator("#phone .opt.on").count() == 3)
    check("Note goes into the summary input", any("note" in x for x in pg.evaluate("App._shared()")))
    pg.locator("#phone .opt", has_text="My notes").click(); pg.wait_for_function("App._state.summaryRes")
    check("Switching off My notes removes it from what is sent", not any("note" in x for x in pg.evaluate("App._shared()")) and pg.locator("#phone .opt.on").count() == 2)
    shot("14b-share-choices")
    check("11 Share: edited notes in preview, three control lines, one Send", "To: My therapist" in t and "Please check my knee exercise dose" in t and "Edited without the microphone" in t and pg.locator("#phone .ctrl > div").count() == 3 and btn("Send").count() == 1)
    btn("Send").click(); pg.wait_for_function("App._state.screen==='sent'"); shot("15-sent")
    check("12 Share passes selected note to the device", "Note shared" in phone() and "My exercise log" in pg.evaluate("window.sharedNote.text"))

    check("All buttons at least 48px", small() == 0)
    check("No horizontal overflow at 390px", not overflow())
    alltext = t.lower()
    check("No settings, rewards, favourites", not any(w in alltext for w in ["settings", "reward", "favourite", "streak"]))
    tabbar = lambda: pg.locator("#phone .tabs button:not(.tab-mic)")
    check("No tab bar on the Sent screen", tabbar().count() == 0)
    btn("Done").click(); pg.wait_for_function("App._state.screen==='log'")
    check("Tab bar on My log: Today / My plan / Library / My log", tabbar().count() == 4 and pg.locator("#phone .tabs button.on").inner_text().strip() == "My log")
    pg.locator("#phone .tabs button", has_text="My plan").click(); pg.wait_for_function("App._state.screen==='plan'"); shot("17-tab-plan")
    t = phone()
    check("My plan tab lists plans as cards, no duplicate header buttons", pg.locator("#phone .plan-card").count() == 1 and btn("Edit plan").count() == 0 and btn("Add from the library").count() == 0 and pg.locator("#phone .titlebar .hacts button").count() == 1 and pg.locator("#phone .stage > .bottom").count() == 0)
    pg.locator("#phone .plan-card").first.click(); pg.wait_for_function("App._state.screen==='planview'")
    t = phone()
    check("Sheet plan has its own screen: every exercise, Edit, Scan a new sheet", "Example heel slide" in t and "Example seated knee extension" in t and btn("Edit").count() == 1 and btn("Scan a new sheet").count() == 1)
    check("Plan rows open the library (no separate How to do it links)", pg.locator("#phone .list li.tap").count() >= 2 and pg.locator("#phone button.link", has_text="How to do it").count() == 0)
    pg.locator("#phone .tabs button", has_text="Library").click(); pg.wait_for_function("App._state.screen==='library'"); shot("20-library-gallery")
    check("Library opens on the body map; toggle reads Body | Gallery, words only", pg.locator("#phone .bodymap").count() == 1 and [b.strip() for b in pg.locator("#phone .mode-toggle button").all_inner_texts()] == ["Body", "Gallery"] and pg.locator("#phone .mode-toggle svg").count() == 0 and pg.locator("#phone .mode-toggle button.on").inner_text().strip() == "Body")
    pg.locator("#phone .mode-toggle button", has_text="Gallery").click(); pg.wait_for_function("document.querySelector('#phone .lib.gallery')"); shot("20-library-gallery")
    check("Gallery: every exercise with its illustration", pg.locator("#phone .lib.gallery li").count() == 28 and pg.locator("#phone .lib.gallery .gart img").count() == 28)
    pg.locator("#phone .gal-areas button", has_text="Knee").click()
    check("Gallery area chip filters the cards", 0 < pg.locator("#phone .lib.gallery li").count() < 28)
    pg.locator("#phone .gal-areas button", has_text="All").click()
    pg.fill("#phone .lib-search input", "calf")
    vis_ids = [li.get_attribute("data-id") for li in pg.locator("#phone .lib.gallery li").all() if li.is_visible()]
    check("Library search filters the gallery in place", vis_ids == ["nsa-0xd5KRCQP-s"])
    pg.locator("#phone .mode-toggle button", has_text="Body").click(); pg.wait_for_function("document.querySelector('#phone .bodymap')")
    check("Body tab has no search box", pg.locator("#phone .lib-search").count() == 0); shot("20-library")
    check("Library: one sketch image + 7 focusable SVG hotspots (13 points, bilateral areas)", pg.locator("#phone .bodymap img").count() == 1 and pg.locator("#phone .bodymap .hs[tabindex]").count() == 7 and pg.locator("#phone .bodymap .hs").count() == 13)
    align = pg.evaluate("""(()=>{const m=document.querySelector('#phone .bodymap').getBoundingClientRect();const [W,H]=App._lib.BODY_FRAME,im=document.querySelector('#phone .bodymap img').getBoundingClientRect();return Math.abs(im.width/im.height-W/H)<.01&&App._lib.BODY_AREAS.every(a=>[...document.querySelectorAll(`#phone .hs[data-area=${a.id}] .dot`)].every((d,i)=>{const r=d.getBoundingClientRect();return Math.abs((r.x+r.width/2-m.x)/m.width*W-a.pts[i][0])<2&&Math.abs((r.y+r.height/2-m.y)/m.height*H-a.pts[i][1])<2}))})()""")
    check("Library: hotspots stay aligned with the sketch at 390px", align)
    pg.locator("#phone .hs[data-area=knee][tabindex]").click(); pg.wait_for_timeout(100); shot("20b-library-knee")
    pg.wait_for_function("getComputedStyle(document.querySelector('.hs.on .dot')).fill === 'rgb(212, 80, 94)'")
    hotspot_colors = """() => ['knee','elbow'].map(area => {
        const spot = document.querySelector('.hs[data-area=' + area + ']');
        const halo = getComputedStyle(spot.querySelector('.halo'));
        return [halo.fill, halo.stroke, getComputedStyle(spot.querySelector('.dot')).fill];
    })"""
    mobile_hotspot_colors = pg.evaluate(hotspot_colors)
    knee = pg.evaluate("App._lib.inArea('knee').length")
    sheet = pg.locator("#phone .area-sheet[role=dialog]")
    check("Tap a point: glow on that area and one action to browse that area", st()["libSel"] == "knee" and pg.locator("#phone .hs.on").count() == 2 and pg.locator("#phone .hs.on .glow").count() == 2 and sheet.get_by_role("button", name="View more", exact=True).count() == 1 and sheet.get_by_role("button", name="View full library", exact=True).count() == 0 and pg.locator("#phone .libmap[inert]").count() == 1)
    check("Knee preview uses the same knee icon for Heel slide and Sit to stand", sheet.locator("[data-icon-area=knee] svg").count() == 2 and all(sheet.locator("li", has_text=name).locator("[data-icon-area=knee]").count() == 1 for name in ("Heel slide", "Sit to stand")))
    check("Selected glow stays visible above the sheet", pg.evaluate("document.querySelector('#phone .hs.on .dot').getBoundingClientRect().bottom < document.querySelector('#phone .area-sheet').getBoundingClientRect().top"))
    sheet.locator('li[data-id="heel-slide"] button').click()
    btn("Back to the library").click()
    check("Phone Back restores the body-area preview and the tapped exercise", st()["libSel"] == "knee" and sheet.locator('li[data-id="heel-slide"] button').evaluate("el => document.activeElement === el"))
    pg.keyboard.press("Escape"); check("Escape closes the area sheet", st()["libSel"] is None and pg.locator("#phone .area-sheet").count() == 0)
    pg.evaluate("App.bodyArea('elbow')")
    check("A phone preview showing every exercise omits View more", sheet.locator(".lib li").count() == 2 and btn("View more").count() == 0)
    pg.keyboard.press("Escape")
    rebuilds = pg.evaluate("""async()=>{const ph=document.getElementById('phone');let n=0;const mo=new MutationObserver(m=>{n+=m.filter(x=>x.target===ph).length});mo.observe(ph,{childList:true});
      for (const a of ['knee','hip','shoulder']) { App.bodyArea(a); await new Promise(r=>setTimeout(r,80)); App.closeArea(); await new Promise(r=>setTimeout(r,80)); } mo.disconnect(); return n}""")
    check("Performance: selecting/closing body areas updates in place (0 full-screen rebuilds)", rebuilds == 0)
    pg.evaluate("App.bodyArea('knee')"); btn("View more").click(); pg.wait_for_function("App._state.screen==='liblist'")
    check("Area list shows every matching exercise and icon despite the Gallery search", pg.locator("#phone .lib li:visible").count() == pg.locator("#phone .lib [data-icon-area=knee] svg").count() == knee and knee > 0)
    btn("Back to the library").click()
    check("Phone Back from the full area list restores its preview", st()["libSel"] == "knee" and btn("View more").evaluate("el => document.activeElement === el"))
    pg.evaluate("App.libList('all')"); shot("20c-library-all")
    check("View full library: every source-backed exercise, with a local icon", pg.locator("#phone .lib li").count() == pg.locator("#phone .lib .thumb svg").count() == pg.evaluate("App._lib.NSA_VIDEOS.length") == 28)
    check("Every body area has a different SVG", pg.evaluate("""() => {
        const icons = new Map([...document.querySelectorAll('#phone .lib [data-icon-area]')].map(tile => [tile.dataset.iconArea, tile.querySelector('svg').innerHTML]));
        return App._lib.BODY_AREAS.every(area => icons.has(area.id)) && new Set(icons.values()).size === App._lib.BODY_AREAS.length;
    }"""))
    check("Library marks matching exercises on my plan", pg.locator("#phone .lib li small", has_text="On my plan").count() == pg.evaluate("App._lib.inArea('all').filter(l => !l.nsaOnly && App._state.plan.some(p => l.match.test(p.name))).length") > 0 and pg.locator("#phone .tag").count() == 0)
    check("Every library entry has the same fields: video, illustration and how-to steps", pg.evaluate("App._lib.inArea('all').every(l => l.video && l.steps && l.steps.length >= 3 && l.areas.length)"))
    check("Existing exercise ids preserved", pg.evaluate("['heel-slide','knee-extension','sit-to-stand','quad-set','heel-raise'].every(id=>App._lib.libById(id) && App._lib.LIB.some(l=>l.id===id))"))
    check("Library map, sheet and list make no YouTube requests", not youtube_requests)
    pg.locator("#phone .lib li", has_text="Calf Stretch").click()
    check("Detail makes no YouTube requests before play", not youtube_requests and pg.locator("#phone iframe").count() == 0)
    check("Detail shows a labeled play action and steps without extra video credit text", btn("Watch video").count() == 1 and pg.locator("#phone .steps li").count() >= 3 and "National Stroke Association" not in phone())
    check("Detail puts Add in the title row, then area, safety, illustration, steps and therapist action", pg.locator("#phone .library-detail").evaluate("""el => {
        const y = s => el.querySelector(s).getBoundingClientRect().top;
        return el.querySelector('.library-detail-head .library-add')?.getAttribute('aria-label') === 'Add to my plan'
            && y('.library-detail-area') < y('.safety') && y('.safety') < y('.library-hero-art')
            && y('.library-hero-art') < y('.library-guide') && y('.steps') < y('.library-therapist-action');
    }"""))
    btn("Watch video").click()
    check("Play loads the official YouTube embed for that video", pg.evaluate("[...document.querySelectorAll('#phone iframe')].map(f=>f.src).join()").startswith("https://www.youtube-nocookie.com/embed/0xd5KRCQP-s"))
    check("Playing a video adds no separate credit text to the app", "National Stroke Association" not in phone())
    pg.evaluate("App.libBack()"); check("Back from an item returns to the list it came from; video closed", st()["screen"] == "liblist" and pg.locator("#phone iframe").count() == 0)
    pg.context.set_offline(True); pg.evaluate("App.lib('nsa-0xd5KRCQP-s')")
    check("Offline: video says it needs the internet and the therapist action remains", pg.locator("#phone .video-offline").count() == 1 and btn("Ask my therapist first").count() == 1)
    pg.context.set_offline(False); pg.evaluate("App.tab('library')")
    check("Tabs: no header voice button; glass tab pill plus a separate mic circle", pg.locator("#phone .round.voice").count() == 0 and pg.locator("#phone .tabs .tab-mic").count() == 1 and pg.evaluate("[...document.querySelectorAll('#phone .tabs button')].map(b=>b.className.includes('tab-mic')?'MIC':b.innerText.trim()).join('|')") == "Today|My plan|Library|My log|MIC")
    nb = lambda: pg.locator("#phone .stage:has(> .tabs) > .bottom").count() == 0
    ok_nb = all((pg.evaluate(f"App.tab('{t}')"), nb())[1] for t in ["today","plan","library","log"])
    pg.evaluate("App.libList('all')"); pg.evaluate("document.querySelector('#phone .lib li button').click()"); ok_nb = ok_nb and nb()
    check("No tab screen pins a button panel above the floating nav", ok_nb); pg.evaluate("App.libList('all')")
    pg.locator("#phone .lib li", has_text="Heel slide").click(); pg.wait_for_function("App._state.screen==='libitem'"); shot("21-library-item-on-plan")
    t = phone()
    check("On-plan exercise: steps + dose from MY sheet only, without a duplicate Add button", pg.locator("#phone .steps li").count() == 4 and "From my therapist's sheet" in t and "5 times" in t and btn("Add to my plan").count() == 0)
    pg.evaluate("App.tab('library')"); pg.evaluate("App.area('All')"); pg.locator("#phone .lib li", has_text="Sit to stand").click(); pg.wait_for_function("App._state.screen==='libitem'")
    t = phone()
    check("Not on plan: no dose shown, 'Ask my therapist first'", "Ask my therapist first" in t and not any(w in t for w in ["times", "seconds", "sets"]))
    btn("Ask my therapist first").click(); shot("22-library-item-ask")
    check("'Ask my therapist first' saves a question to My log", any(n["note"] == "Can I do sit to stand?" for n in st()["notes"]) and btn("View my log").count() == 1 and pg.locator(".library-status").count() == 0)
    pg.locator("#phone .tabs button", has_text="Today").click(); pg.wait_for_function("App._state.screen==='ready'"); shot("18-tab-today")
    check("Today tab: done ticks + Keep going", "Done today" in phone() and pg.locator("#phone .cta.huge", has_text="Keep going").count() == 1)
    pg.evaluate("App._command('start')"); pg.wait_for_function("App._state.screen==='getready'")
    check("Tab bar hidden during the exercise", tabbar().count() == 0)
    pg.locator("#phone .ptop .round").click(); btn("Finish for today").click()
    pg.reload(); pg.wait_for_function("window.App && App._ready")
    check("Reopen lands on the Today tab", st()["screen"] == "ready" and tabbar().count() == 4)
    pg.set_viewport_size({"width": 320, "height": 640}); pg.evaluate("App._go('ready')")
    check("No overflow at 320px", not overflow()); shot("16-ready-320")
    pg.set_viewport_size({"width": 390, "height": 844}); pg.evaluate("App.resetAll()")
    pg.set_input_files("#pick", str(HERE / "fixtures" / "fictional-sheet.jpg"))
    pg.wait_for_function("App._state.screen==='readback'", timeout=15000)
    check("Photo from the library is read (no camera)", st()["plan"] is not None and len(st()["photos"]) == 1)
    pg.get_by_role('button',name='Edit Example seated knee extension',exact=True).click()
    pg.wait_for_function("!!document.querySelector('#phone img.src-crop')", timeout=5000); shot("05c-source-crop")
    check("Edit: crop of my own sheet shown above the unclear dose", pg.locator("#phone img.src-crop").count() == 1 and "From my sheet, page 1" in phone())
    btn("15").click()
    check("Choosing a number records me as the one who confirmed it", st()["editDraft"]["reps"] == 15 and st()["editDraft"]["confirmed"]["reps"]["by"] == "me")
    btn("Done").click(); btn("Save plan").click(); pg.wait_for_function("App._state.screen==='current'"); shot("06b-current")
    t = phone()
    check("Imported sheet is never current by itself: one question, two big answers", "Is this still your plan?" in t and btn("Yes, it's my plan now").count() == 1 and btn("Not sure, I'll ask").count() == 1)
    check("Source shown from the sheet: clinic, date, format", "Riverside Physio (fictional)" in t and "12 Nov 2026" in t and "HEP2go printout" in t)
    check("Not saved as confirmed before answering", pg.evaluate("JSON.parse(localStorage.getItem('pp-app-v1')).planCheck") is None)
    btn("Not sure, I'll ask").click(); pg.wait_for_function("App._state.screen==='ready'")
    pg.evaluate("App.openPlan('__sheet')"); pg.wait_for_function("App._state.screen==='planview'"); shot("17b-plan-unconfirmed")
    check("My plan: source line + 'not yet confirmed' chip", "From Riverside Physio (fictional) · 12 Nov 2026" in phone() and pg.locator("#phone .src-chip.warn").count() == 1)
    pg.locator("#phone .src-chip.warn").click(); pg.wait_for_function("App._state.screen==='current'")
    pg.evaluate("App.say('yes')"); pg.wait_for_function("App._state.screen==='planview'")
    check("Voice 'yes' confirms; chip shows I confirmed it", st()["planCheck"]["status"] == "yes" and pg.locator("#phone .src-chip:not(.warn)").count() == 1)
    check("My plan keeps the original sheet", pg.locator("#phone .mysheet img").count() == 1)
    pg.set_viewport_size({"width": 1230, "height": 634})
    check("Desktop source preview sits beside the plan without pushing Start or the first exercise off screen", pg.evaluate("""() => {
        const box = s => document.querySelector(s).getBoundingClientRect();
        const main = box('.plan-detail-main'), preview = box('.plan-sheet-preview'), start = box('.plan-start');
        return preview.left > main.right && Math.abs(preview.top - main.top) < 2
            && start.bottom <= innerHeight - 40 && box('.plan-detail-main .list li').bottom <= innerHeight
            && box('.mysheet img').height < 200;
    }"""))
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.locator("#phone .mysheet button").first.click(); shot("19-my-sheet")
    check("Tap the sheet to see it full size", pg.locator("#phone .viewer img").count() == 1)
    pg.evaluate("App.view(null)")
    pg.evaluate("App.planTab('sheets')")
    pg.wait_for_function("document.querySelectorAll('.scan-tile').length===1")
    check("Saved sheets gallery retains imported batch", len(st()["scans"]) == 1 and st()["scans"][0]["pages"] == 1)
    pg.locator('.scan-tile').click(); pg.wait_for_function("App._state.openedScan")
    check("Saved sheet opens original pages and exercises", len(st()["openedScan"]["photos"]) == 1 and len(st()["openedScan"]["plan"]) == 2)
    pg.evaluate("App.planTab('exercises')")
    # ---------- voice mode (tap to speak; local rules in mock mode) ----------
    pg.set_viewport_size({"width": 390, "height": 844}); pg.evaluate("async()=>{await App.resetAll(); App.toggleAudio && 0}")
    pg.evaluate("App._state.plan=[{name:'Heel slide',sets:1,reps:10,holdSeconds:null,side:'both',notes:'',unclear:[]},{name:'Seated knee extension',sets:1,reps:10,holdSeconds:null,side:null,notes:'',unclear:[]}]; App._go('ready')")
    pg.evaluate("App.openPlan('__sheet')")
    pg.locator("#phone .list li.tap", has_text="Seated knee extension").click()
    check("A plan exercise without source video still opens from My plan", "From my therapist's sheet" in phone() and pg.locator("#phone .steps li").count() == 4 and btn("Watch video").count() == 0)
    pg.evaluate("App._go('ready')")
    pg.locator("#phone .tabs .tab-mic").click(); pg.wait_for_function("App._state.vmOpen")
    shot("23-voice-open")
    check("Voice mode: one tap opens full-screen orb with End", pg.locator("#phone .vm .orb").count() == 1 and pg.locator("#phone .vm .vbtn.end").count() == 1)
    vs = lambda said: (pg.evaluate(f"App.vfeed({said!r})"), pg.wait_for_timeout(700))
    check("Voice opens with examples and waits for a tap before listening", "What can you do?" in phone() and not st()["listening"] and st()["vm"]["phase"] == "tap")
    vs("What can you do?")
    check("Voice answers what it can do on the current screen", "read exercise steps" in st()["vm"]["reply"] and st()["screen"] == "ready" and st()["vmOpen"])
    vs("Show me heel slide")
    check("Voice explains the requested exercise without leaving the current screen", "Heel slide" in st()["vm"]["reply"] and st()["screen"] == "ready" and st()["vmOpen"])
    vs("Start my routine")
    check("Voice asks for confirmation before starting", st()["vm"]["confirm"] is not None and st()["screen"] == "ready")
    vs("no")
    check("Declining voice start leaves the routine idle", st()["vm"]["confirm"] is None and st()["screen"] == "ready" and not st()["listening"])
    n0 = len(st()["entries"]); vs("I did my heel slides 10 times, it felt fine, no pain"); shot("24-voice-logged")
    e = st()["entries"][-1] if st()["entries"] else {}
    check("Voice: 'I did my heel slides 10 times, felt fine' logs it", len(st()["entries"]) == n0 + 1 and e.get("exercise") == "Heel slide" and e.get("done") == 10 and e.get("effort") == "ok" and e.get("pain") == "none")
    check("Voice: action card with Undo", pg.locator("#phone .vcard button", has_text="Undo").count() == 1)
    vs("undo"); check("Voice: 'undo' removes it", len(st()["entries"]) == n0)
    vs("add a note for my therapist my knee clicks on the stairs")
    check("Voice: note saved for the therapist", st()["notes"] and "knee clicks" in st()["notes"][-1]["note"])
    vs("my physio gave me bridges 10 times"); shot("25-voice-add-confirm")
    check("Voice: new exercise asks to confirm first", st()["vm"]["confirm"] is not None and len(st()["plan"]) == 2)
    vs("yes"); check("Voice: 'yes' adds it, told by me, no invented dose", len(st()["plan"]) == 3 and st()["plan"][-1]["name"].lower().startswith("bridges") and st()["plan"][-1]["reps"] == 10 and st()["plan"][-1]["toldBy"] == "voice")
    vs("what do I have today"); check("Voice: 'what do I have today' answers", "Today:" in st()["vm"]["reply"])
    vs("my knee really hurt a lot")
    check("Voice: severe pain -> stop and tell therapist", "stop" in st()["vm"]["reply"].lower() and "therapist" in st()["vm"]["reply"].lower())
    vs("goodbye")
    try: pg.wait_for_function("!App._state.vmOpen", timeout=6000)
    except Exception: print("  debug:", pg.evaluate("JSON.stringify({r:App._state.vm.reply, said:App._state.vm.said, phase:App._state.vm.phase, confirm:!!App._state.vm.confirm, speed:App._state.speed, audio:App._state.audio})"))
    check("Voice: 'goodbye' ends voice mode", not st()["vmOpen"] and not st()["voiceMode"])
    check("Voice overlay: all buttons >= 48px", small() == 0)
    pg.evaluate("async()=>{await App.resetAll(); App._go('add'); App.voice()}"); pg.wait_for_timeout(300)
    check("Voice mode, no plan: 'Scan my sheet' button right there", pg.locator("#phone button[onclick*=\"vsay('scan my sheet')\"]").count() == 1)
    pg.evaluate("App.vfeed('scan my sheet')"); pg.wait_for_function("App._state.screen==='plan' && App._state.planAddChoice==='sheet'", timeout=5000)
    check("Voice: 'scan my sheet' opens the sheet choices (photo, upload, manual, voice)", not st()["vmOpen"] and btn("Take a photo").count() == 1 and btn("Add manually").count() == 1)
    pg.evaluate("App.planAdd(null); App.endVoice(); App._go('add')")
    # ---------- one-tap routine mode ----------
    pg.evaluate("App._state.speed=6; App._state.audio=false")
    pg.evaluate("async()=>{await App.resetAll(); App._state.plan=[{name:'Heel slide',sets:1,reps:3,holdSeconds:null,side:null,notes:'',unclear:[]},{name:'Seated knee extension',sets:1,reps:3,holdSeconds:null,side:null,notes:'',unclear:[]}]; App._go('ready')}")
    shot("26-today-routine")
    check("Today: one 'Start my routine' button, no second start link", pg.locator("#phone .cta.huge", has_text="Start my routine").count() == 1 and btn("Start without voice").count() == 0)
    pg.locator("#phone .cta.huge", has_text="Start my routine").click()
    pg.wait_for_function("App._state.screen==='exercise'", timeout=20000)
    check("Routine: voice guidance on during the session", st()["routine"] and st()["voiceMode"])
    pg.wait_for_function("App._state.screen==='saved'", timeout=30000)
    pg.wait_for_function("App._state.screen==='getready' || App._state.screen==='exercise'", timeout=30000)
    check("Routine: silence saves and moves on to the next exercise by itself", st()["idx"] == 1 and len(st()["entries"]) == 1)
    pg.wait_for_function("App._state.screen==='done'", timeout=60000)
    check("Routine: ends by itself, all saved, voice off again", len(st()["entries"]) == 2 and not st()["routine"])
    pg.evaluate("App._state.screen='saved'; App._state.idx=0")
    pg.evaluate("async()=>{await App.resetAll(); App.libList('all')}"); pg.locator("#phone .lib li", has_text="Sit to stand").click(); pg.wait_for_function("App._state.screen==='libitem'")
    check("Library: one hero illustration, numbered steps and an on-demand video", pg.locator(".library-detail img.library-hero-art").count() == 1 and pg.locator(".video-poster img").count() == 0 and btn("Watch video").count() == 1 and pg.locator(".library-step-number").count() == pg.locator(".library-guide .steps li").count())
    from pose_checks import run_pose_checks
    run_pose_checks(pg, check, shot)
    # ---------- responsive: desktop sidebar (>=761px) vs phone tab pill ----------
    pg.set_viewport_size({"width": 1440, "height": 900}); wide = []; nav_styles = []
    for t in ["today", "plan", "library", "log"]:
        pg.evaluate(f"App.tab('{t}')"); pg.wait_for_timeout(100)
        wide.append(pg.evaluate("""(()=>{const p=document.querySelector('#phone'),pr=p.getBoundingClientRect(),n=document.querySelector('#phone .tabs');if(!n)return {over:true,side:false};const nr=n.getBoundingClientRect();
          return {over:document.documentElement.scrollWidth>innerWidth||[...p.querySelectorAll('*')].some(e=>e.getBoundingClientRect().right>pr.right+1),
                  side:getComputedStyle(n).flexDirection==='column'&&nr.left<40&&nr.height>400&&parseFloat(getComputedStyle(n.querySelector('.tabpill button')).fontSize)>=16}})()"""))
        nav_styles.append(pg.evaluate("""() => {
            const style = el => {const s=getComputedStyle(el);return [s.backgroundImage,s.boxShadow,s.borderRadius,s.color,s.width]};
            const nav = document.querySelector('#phone .tabs');
            return [style(nav.querySelector('.tabpill')), style(nav.querySelector('button.on')),
                    style(nav.querySelector('.tab-mic')), nav.querySelector('.tab-mic').getAttribute('data-orb')];
        }"""))
    shot("40-desktop-log")
    check("Desktop 1440: no tab screen overflows sideways; left sidebar nav with visible labels", all(not w["over"] and w["side"] for w in wide))
    check("Desktop navigation uses the same glass pill, active button and voice orb across all tabs",
          all(style == nav_styles[0] and style[-1] == "mic" for style in nav_styles))
    pg.evaluate("App.libMode('gallery')"); pg.wait_for_timeout(100)
    pg.fill("#librarySearch", "")
    check("Desktop 1440: Library gallery fills the page, no empty side pane", pg.locator("#phone .lib.gallery li").count() == 28 and pg.locator("#phone .lib-empty, #phone .lib-right").count() == 0)
    glass_material = """el => {
        const style = getComputedStyle(el);
        return [style.backgroundImage, style.backdropFilter, style.boxShadow, style.borderTopColor];
    }"""
    gallery_glass = pg.locator("#phone .gcard button").first.evaluate(glass_material)
    pg.evaluate("App.lib('sit-to-stand')"); pg.wait_for_timeout(300)
    check("Desktop 1440: exercise slides in as a panel over the gallery", pg.locator("#phone .lib.gallery li").count() == 28 and pg.locator("#phone .lib-drawer .library-detail").count() == 1 and pg.locator("#phone .lib-drawer").bounding_box()["width"] >= 479)
    pg.locator("#phone .lib-drawer-bg").click(position={"x": 8, "y": 8})
    check("Desktop 1440: clicking outside the drawer returns to the gallery", pg.locator("#phone .lib-drawer").count() == 0 and st()["screen"] == "library")
    pg.evaluate("App.libMode('map')"); pg.wait_for_timeout(200)
    check("Desktop Body opens on Shoulder with the seven area labels beside the map",
          pg.locator("#phone .library-map-board .bodymap").count() == 1
          and pg.locator("#phone .body-area-labels button").all_inner_texts() == ["Shoulder", "Trunk", "Elbow", "Wrist & Hand", "Hip", "Knee", "Ankle & foot"]
          and pg.locator("#phone .body-area-labels button[aria-pressed=true]").inner_text() == "Shoulder"
          and pg.locator("#phone #areaTitle").inner_text() == "Shoulder"
          and pg.locator("#phone .lib-preview .gcard").count() == 6)
    check("Desktop Body has two card columns and no map frame", pg.locator("#phone .lib-preview .gallery").evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length === 2") and pg.locator("#phone .body-dash .bodycard").count() == 0)
    body_tile = pg.locator("#phone .lib-preview .gcard button").first
    body_glass = body_tile.evaluate(glass_material)
    body_tile.hover()
    check("Desktop Body cards keep the glass gradient and blur with zero shadow, including on hover", gallery_glass[0] != "none"
          and gallery_glass[1] != "none" and [body_glass[i] for i in (0, 1, 3)] == [gallery_glass[i] for i in (0, 1, 3)]
          and body_glass[2] == body_tile.evaluate(glass_material)[2] == "none"
          and body_tile.evaluate("el => getComputedStyle(el.closest('li')).boxShadow === 'none'"))
    pg.locator("#librarySearch").press_sequentially("quadruped")
    check("Desktop Body search filters the selected area in place",
          pg.locator("#phone .body-dash").count() == 1 and pg.locator("#librarySearch").input_value() == "quadruped"
          and pg.locator("#phone .lib-preview .gcard:visible button").count() == 1
          and pg.get_by_role("button", name="Quadruped Weight Shifts").count() == 1
          and pg.locator("#phone .area-result-count").inner_text() == "1 match"
          and pg.locator("#librarySearch").evaluate("el => document.activeElement === el"))
    pg.fill("#librarySearch", "no-such-exercise")
    check("Desktop Body search displays a scoped empty state", pg.locator("#phone .lib-preview .lib-empty-search").is_visible()
          and pg.locator("#phone .area-result-count").inner_text() == "0 matches")
    pg.locator("#phone .mode-toggle button", has_text="Gallery").click()
    check("Body search leaves Gallery results unfiltered", pg.locator("#librarySearch").input_value() == ""
          and pg.locator("#phone .library-gallery .gcard:visible").count() == 28)
    pg.fill("#librarySearch", "calf")
    pg.locator("#phone .mode-toggle button", has_text="Body").click()
    check("Returning to Body restores its own search", pg.locator("#librarySearch").input_value() == "no-such-exercise")
    pg.fill("#librarySearch", "")
    pg.locator("#phone .body-area-labels button", has_text="Knee").click(); pg.wait_for_timeout(200)
    pg.wait_for_function("getComputedStyle(document.querySelector('.hs.on .dot')).fill === 'rgb(212, 80, 94)'")
    check("Desktop and phone use the same selected and unselected hotspot colors", pg.evaluate(hotspot_colors) == mobile_hotspot_colors)
    check("Desktop 1440: selected area shows every card despite the Gallery search", pg.locator("#phone .lib-right .lib.gallery li:visible").count() == pg.evaluate("App._lib.inArea('knee').length") and pg.locator("#phone .area-sheet").count() == 0 and pg.locator("#phone .hs.on").count() == 2)
    check("Desktop 1440: the selected area has no outer card", pg.locator("#phone .lib-preview").evaluate("el => getComputedStyle(el).backgroundImage === 'none' && getComputedStyle(el).boxShadow === 'none'"))
    last_tile = pg.locator("#phone .lib-preview li button").last
    last_tile.scroll_into_view_if_needed()
    source_scroll = pg.locator("#phone .lib-preview").evaluate("el => el.scrollTop")
    last_tile.click()
    check("Desktop drawer starts focus on its title and omits the Close button", pg.locator("#libraryExerciseTitle").evaluate("el => document.activeElement === el") and pg.locator("#phone .body-dash[inert]").count() == 1 and pg.locator("#phone .lib-drawer").get_by_role("button", name="Close", exact=True).count() == 0)
    pg.keyboard.press("Shift+Tab")
    check("Desktop drawer wraps keyboard focus", pg.locator("#phone .lib-drawer").evaluate("el => el.contains(document.activeElement)"))
    pg.keyboard.press("Escape")
    check("Desktop Escape restores area, scroll position and tile focus", st()["libSel"] == "knee" and last_tile.evaluate("el => document.activeElement === el") and pg.locator("#phone .lib-preview").evaluate("el => el.scrollTop") == source_scroll)
    pg.locator("#phone .hs[data-area=elbow][tabindex]").press("Enter")
    check("Desktop map and labels stay in sync when a hotspot changes the area", pg.locator("#phone .body-area-labels button[aria-pressed=true]").inner_text() == "Elbow" and pg.locator("#phone .lib-preview .gcard").count() == 2)
    pg.evaluate("App.closeArea(); App.libMode('gallery'); App.libSearch('')")
    pg.set_viewport_size({"width": 390, "height": 844}); pg.evaluate("App.tab('today')"); pg.wait_for_timeout(100)
    check("Phone 390: bottom glass tab pill still used, no desktop split", pg.evaluate("(()=>{const n=document.querySelector('#phone .tabs');const r=n.getBoundingClientRect();return getComputedStyle(n).flexDirection==='row'&&r.bottom>innerHeight-120&&r.width>300})()") and pg.locator("#phone .split-row").count() == 0)
    # ---------- offline reopen (service worker) ----------
    ctx = b.new_context(viewport={"width": 390, "height": 844}); off = ctx.new_page()
    off.goto(URL.replace("&review=1", ""), wait_until="domcontentloaded"); off.wait_for_function("window.App && App._ready")
    off.wait_for_function("navigator.serviceWorker && !!navigator.serviceWorker.controller", timeout=15000)
    off.wait_for_timeout(800); ctx.set_offline(True)
    off.reload(wait_until="domcontentloaded")
    try: off.wait_for_function("window.App && App._ready", timeout=10000); reopened = True
    except Exception: reopened = False
    check("Offline: app reopens with no connection (cached by sw.js)", reopened and off.locator("#phone .stage").count() >= 1)
    if reopened:
        off.evaluate("App.libMode('map')")
        off.wait_for_function("document.querySelector('.bodymap img')?.naturalWidth > 0")
        off.evaluate("App.libList('all')")
        check("Offline reopen: the body image and all Library rows render locally", off.locator("#phone .lib .thumb svg").count() == 28)
        off.evaluate("App.libMode('gallery')")
        ok_art = off.evaluate("""async()=>{const srcs=[...document.querySelectorAll('#phone .gart img')].map(i=>i.src); if(srcs.length!==28) return false;
          const rs=await Promise.all(srcs.map(u=>fetch(u).then(r=>r.ok && r.headers.get('content-type')?.includes('image')).catch(()=>false))); return rs.every(Boolean)}""")
        check("Offline reopen: all 28 illustrations are served from the device", ok_art)
    ctx.close()

    legacy_names = ["Heel slides", "Seated knee extension", "Standing heel raises (hold a chair)", "Sit to stand"]
    legacy_plan = [dict(name=name, sets=sets, reps=reps, holdSeconds=None, side=None, notes="", unclear=[], page=1)
                   for name, sets, reps in zip(legacy_names, (2, 2, 1, 3), (10, 12, 15, 8))]
    for label, stored, expected in (
        ("Fresh install", {"onboarded": True}, []),
        ("Legacy untouched example", dict(onboarded=True, plan=legacy_plan, photos=["test-sheets/1-clinic-printout.jpg"],
         planRes=dict(simulated=True, route="local-rule"),
         entries=[dict(exercise=legacy_names[1], simulated=True, sessionId="fictional-today"),
                  dict(exercise=legacy_names[1], at="2026-11-30T08:00:00.000Z", sessionId="personal-session")]),
         []),
        ("Automatically archived example", dict(onboarded=True, plan=legacy_plan, photos=["test-sheets/1-clinic-printout.jpg"],
         planRes=dict(simulated=True, route="local-rule"), activeScanId="archived-example"), []),
        ("Archived example with open review", dict(onboarded=True, plan=[legacy_plan[0], legacy_plan[3]], photos=["test-sheets/example-plan.svg"],
         planRes=dict(simulated=True, route="local-rule"), activeScanId="archived-example",
         reviewDraft=dict(plan=legacy_plan, photos=["test-sheets/1-clinic-printout.jpg"], planRes=dict(simulated=True, route="local-rule"), reviewIsNew=False)), []),
        ("Existing saved personal plan", dict(onboarded=True, plan=legacy_plan, photos=["test-sheets/1-clinic-printout.jpg"],
         planRes=dict(simulated=True, route="local-rule"), activeScanId="saved-personal-scan"), legacy_names),
    ):
        audit = b.new_page()
        audit.add_init_script(f"if (!localStorage.getItem('pp-app-v1')) localStorage.setItem('pp-app-v1', {json.dumps(json.dumps(stored))})")
        if stored.get("activeScanId"):
            audit.goto(URL.split("index.html")[0] + "test-sheets/index.html")
            audit.evaluate("""data => new Promise((resolve, reject) => {
                const open = indexedDB.open('planpocket-sheet-history', 1);
                open.onupgradeneeded = () => {
                    open.result.createObjectStore('headers', {keyPath:'id'});
                    open.result.createObjectStore('contents', {keyPath:'id'});
                };
                open.onerror = () => reject(open.error);
                open.onsuccess = () => {
                    const db = open.result, tx = db.transaction(['headers', 'contents'], 'readwrite');
                    const id = data.activeScanId, now = new Date().toISOString();
                    tx.objectStore('headers').put({id, scannedAt:id === 'archived-example' ? null : now, savedAt:now, exercises:4, pages:1});
                    tx.objectStore('contents').put({id, plan:data.plan, photos:data.photos, planRes:data.planRes});
                    tx.oncomplete = () => { db.close(); resolve(); };
                    tx.onerror = () => { db.close(); reject(tx.error); };
                };
            })""", stored)
        audit.goto(URL.replace("&review=1", "&nosw=1")); audit.wait_for_function("window.App&&App._ready")
        actual = audit.locator(".home-list b").all_text_contents()
        check(f"{label}: Today matches the expected plan", set(actual) == set(expected) and len(actual) == len(expected))
        if not expected:
            check(f"{label}: no bundled plan or sheet link without a personal plan",
                  audit.locator("#phone a[href$='.pdf'], #phone a[href*='.pdf#']").count() == 0 and
                  audit.evaluate("App._state.plan === null && !App._state.reviewing"))
        if label == "Legacy untouched example":
            check("Old fictional log rows are removed while personal history is kept", audit.evaluate("App._state.entries.map(x=>x.sessionId)") == ["personal-session"])
        if label.startswith(("Automatically archived", "Archived example")):
            audit.reload(); audit.wait_for_function("window.App&&App._ready")
            check("Archived example stays out of saved sheets across reloads",
                  audit.evaluate("App._state.scans.length === 0 && App._state.activeScanId === null"))
        audit.close()
    # ---------- plan without a sheet: build from the library, add from detail, import a PDF ----------
    bp = b.new_page(viewport={"width": 390, "height": 844}); bp.on("pageerror", lambda e: errors.append(str(e)))
    bp.goto(URL); bp.wait_for_function("window.App&&App._ready")
    bp.evaluate("async()=>{await App.resetAll(); App._state.onboarded=true; App._state.cloudOK=true; App.tab('today')}")
    bb = lambda n: bp.get_by_role("button", name=n, exact=n in ("Morning", "Evening", "Save", "Change", "After my walk", "Walk days", "Edit", "Done"))
    bp.evaluate("App.tab('plan')"); bp.evaluate("App.planAdd('plan')"); bb("Choose from the library").click(); bp.wait_for_function("App._state.screen==='addexercise'")
    vis = lambda: [li.get_attribute("data-id") for li in bp.locator("#phone .pick-list li").all() if li.is_visible()]
    check("Picker: search box, body-area chips, all 28 exercises visible", bp.locator("#phone .pick-search input").count() == 1 and bp.locator("#phone .pick-areas button").count() == 8 and len(vis()) == 28)
    bp.fill("#phone .pick-search input", "sit")
    shown = vis()
    check("Typing 'sit' really hides non-matching rows", 0 < len(shown) < 28 and "sit-to-stand" in shown and "heel-slide" not in shown)
    bp.fill("#phone .pick-search input", "zzzz"); check("Search with no match says so", bp.locator("#phone .pick-empty").is_visible() and not vis())
    bp.fill("#phone .pick-search input", ""); bp.locator("#phone .pick-areas button", has_text="Knee").click()
    knee = vis()
    check("Knee chip shows only knee exercises", 0 < len(knee) < 28 and "heel-slide" in knee and all("knee" in bp.evaluate(f"App._lib.libById('{i}').areas") for i in knee))
    on = bp.locator("#phone .pick-areas button.on")
    check("Selected chip has readable contrast (dark fill, light text)", on.evaluate("b => getComputedStyle(b).backgroundColor") != on.evaluate("b => getComputedStyle(b).color") and on.evaluate("b => { const c = getComputedStyle(b).backgroundColor.match(/\\d+/g).map(Number); return (c[0] + c[1] + c[2]) / 3 < 120 }"))
    check("Nothing selected: Add is disabled, no plan choice in the bottom bar", bp.locator("#phone .pick-add").is_disabled() and bp.locator("#phone .pick-tray button").count() == 1)
    bp.locator("#phone .pick-list li[data-id='heel-slide'] button").click(); bp.locator("#phone .pick-list li[data-id='sit-to-stand'] button").click()
    check("Selected rows are marked; filter kept; tray counts them", bp.locator("#phone .pick-list li.sel").count() == 2 and bp.locator("#phone .pick-add").inner_text() == "Add 2 exercises" and len(vis()) == len(knee))
    bp.locator("#phone .pick-add").click()
    sheet = bp.locator("#phone .pick-sheet")
    check("Add opens a destination sheet: New plan first, then Morning and Evening", sheet.is_visible() and "Add 2 exercises to" in sheet.inner_text() and sheet.locator(".plan-dest").nth(0).inner_text().startswith("New plan") and sheet.locator(".plan-dest").count() == 3)
    sheet.locator(".plan-dest", has_text="Evening").click(); bp.wait_for_function("App._state.screen==='planview'")
    t = bp.locator("#phone").inner_text()
    check("Picked Evening: both rows go there and the Evening plan opens", bp.evaluate("App._state.plan.map(e=>e.slot).join()") == "evening,evening" and "Evening" in bp.locator("#phone .plan-title").inner_text() and "2 exercises" in t)
    check("Confirmation is a toast, not a label in the page", "Added 2 exercises to Evening" in bp.locator("#toast").inner_text() and bp.locator("#toast.show").count() == 1 and "Added 2" not in t)
    check("Library picks start from the video's stated dose; no 'Made by me' or therapist label", "Made by me" not in t and "20 times" in t and "15 times" in t and "Ask my therapist first" not in t)
    bp.evaluate("App.lib('heel-slide')")
    check("Exercise page quotes the video for the starting dose", "From the video:" in bp.locator("#phone").inner_text() and bb("Change").count() == 1)
    bp.evaluate("App.openPlan('evening')")
    bp.wait_for_function("!document.querySelector('#toast.show')", timeout=9000)
    check("Toast disappears by itself", bp.locator("#toast.show").count() == 0)
    bp.evaluate("App.tab('plan')"); bp.wait_for_function("App._state.screen==='plan'")
    check("My plan: one card per plan with counts", bp.locator("#phone .plan-card").count() == 1 and "2 exercises" in bp.locator("#phone .plan-card").inner_text())
    bp.evaluate("App.planAdd('plan')"); bb("Choose from the library").click(); bp.wait_for_function("App._state.screen==='addexercise'")
    check("Exercises already in a plan cannot be added twice", bp.locator("#phone .pick-list li.inplan").count() == 2)
    sh = bp.locator("#phone .pick-list li", has_text="Shoulder").first; lib_id = sh.get_attribute("data-id")
    sh.locator("button").click(); bp.locator("#phone .pick-add").click()
    bp.locator("#phone .pick-sheet .plan-dest", has_text="New plan").click()
    check("New plan: name field with suggestions", bp.locator("#phone .plan-name").is_visible() and bp.locator("#phone .name-ideas button").count() >= 1)
    bp.locator("#phone .plan-name").fill("After my walk"); bb("Create plan").click(); bp.wait_for_function("App._state.screen==='planview'")
    t = bp.locator("#phone").inner_text()
    check("New plan created and opened, exercise added, plan saved", "After my walk" in bp.locator("#phone .plan-title").inner_text() and "1 exercise" in t and bp.evaluate("JSON.parse(localStorage.getItem('pp-app-v1')).routines.some(r => r[1] === 'After my walk')"))
    bb("Edit").click()
    check("Edit mode: rename field, Remove per row, Delete this plan, Done", bp.locator("#phone .plan-rename").count() == 1 and bb("Remove").count() == 1 and bb("Delete this plan").count() == 1 and bb("Done").count() == 1)
    bp.locator("#phone .plan-rename").fill("Walk days"); bb("Done").click()
    check("Rename saves", "Walk days" in bp.locator("#phone .plan-title").inner_text() and bp.evaluate("JSON.parse(localStorage.getItem('pp-app-v1')).routines.some(r => r[1] === 'Walk days')"))
    bp.evaluate(f"App.lib('{lib_id}')"); t = bp.locator("#phone").inner_text()
    check("Exercise page opened from a plan goes back to that plan", bp.evaluate("App._state.libFrom") == "plan")
    check("Exercise page shows its plan and a dose action", "In my plan · Walk days" in t and bb("Set reps").count() + bb("Change").count() == 1)
    (bb("Set reps") if bb("Set reps").count() else bb("Change")).click(); bp.wait_for_function("App._state.screen==='editexercise'")
    check("Editor for my own row: fixed name, plan chips incl. my new plan, no 'Ask my therapist first'", bp.locator("#phone h1.edit-name").count() == 1 and bb("Walk days").count() == 1 and "Ask my therapist first" not in bp.locator("#phone").inner_text())
    reps0 = bp.evaluate("App._state.editDraft.reps") or 0
    bp.evaluate("App.stepDose('reps', 1)"); bb("Morning").click(); bb("Save").click(); bp.wait_for_function("App._state.screen==='libitem'")
    t = bp.locator("#phone").inner_text()
    check("Saved my reps, moved to Morning, video quote dropped once changed", f"{reps0 + 1} times" in t and "In my plan · Morning" in t and "From the video:" not in t)
    bp.evaluate("App.libList('all')"); bp.locator("#phone .lib li", has_text="Calf Stretch").click(); bp.wait_for_function("App._state.screen==='libitem'")
    check("Library detail: header Add, therapist action below the steps, and the video's safety note", bb("Add to my plan").count() == 1 and bb("Ask my therapist first").count() == 1 and "push through pain" in bp.locator("#phone .safety").inner_text())
    bb("Add to my plan").click(); bp.wait_for_function("App._state.screen==='editexercise'")
    bp.evaluate("App.stepDose('reps', 6)"); bb("Evening").click(); bb("Add to my plan").click(); bp.wait_for_function("App._state.screen==='libitem'")
    check("Added from the detail page: toast with View plan", "Added to Evening" in bp.locator("#toast").inner_text() and bp.locator("#toast button", has_text="View plan").count() == 1)
    bp.evaluate("App.tab('today')"); t = bp.locator("#phone").inner_text()
    check("Today: one card per plan with exercises, Morning first", bp.locator("#phone .slot-card").count() == 2 and t.index("Morning") < t.index("Evening"))
    check("Each card lists only its own exercises", bp.locator("#phone .slot-card").nth(0).locator(".home-list li").count() == 1 and bp.locator("#phone .slot-card").nth(1).locator(".home-list li").count() == 3)
    bp.locator("#phone .slot-card").nth(1).locator(".home-list li").first.click(); bp.wait_for_function("App._state.screen!=='ready'")
    bp.evaluate("App._state.idx=0; App._go('exercise')"); bp.wait_for_function("App._state.screen==='exercise'")
    bb("How to").click()
    check("How to: paused exercise sheet keeps the video without separate credit text", bp.locator("#phone .howto-sheet").is_visible() and bp.locator("#phone .howto-sheet .vframe").count() == 1 and bp.evaluate("App._state.paused") and "National Stroke Association" not in bp.locator("#phone .howto-sheet").inner_text())
    bb("Back to exercise").click()
    check("How to closes back to the paused exercise", bp.locator("#phone .howto-sheet").count() == 0 and bp.evaluate("App._state.screen") == "exercise")
    check("Starting the evening card runs the evening exercise", bp.evaluate("App._state.slotView") == "evening")
    bp.evaluate("App.endVoice && App.endVoice(); App.openPlan('evening')"); bp.wait_for_function("App._state.screen==='planview'")
    bb("Edit").click(); n0 = bp.evaluate("App._state.plan.length")
    bb("Remove").first.click()
    check("Remove takes the row out and offers Undo", bp.evaluate("App._state.plan.length") == n0 - 1 and bp.locator("#toast button", has_text="Undo").count() == 1)
    bp.locator("#toast button", has_text="Undo").click()
    check("Undo puts it back", bp.evaluate("App._state.plan.length") == n0)
    bb("Delete this plan").click()
    check("Delete asks first", bp.locator("#phone .confirm-row").is_visible())
    bp.locator("#phone .confirm-row button", has_text="Delete").click(); bp.wait_for_function("App._state.screen==='plan'")
    check("Deleting a plan removes it and its exercises", not bp.evaluate("(App._state.plan||[]).some(e => e.slot === 'evening')") and "Deleted Evening" in bp.locator("#toast").inner_text())
    bp.evaluate("App.tab('today')")
    bp.reload(); bp.wait_for_function("window.App&&App._ready")
    check("Library-built plan survives reload", bp.evaluate("App._state.plan.every(e => e.libId)"))
    bp.evaluate("async()=>{await App.resetAll(); App._state.onboarded=true; App._state.cloudOK=true; App.tab('today')}")
    bp.set_input_files("#pick", str(HERE / "fixtures" / "fictional-sheet.pdf"))
    bp.wait_for_function("App._state.screen==='readback' || App._state.screen==='unreadable'", timeout=60000)
    check("PDF import: reads only the exercise page, then reviews the plan", bp.evaluate("App._state.screen") == "readback" and bp.evaluate("App._state.photos.length") == 1)
    bp.close()
    check("No page errors", not errors)
    if errors: print(errors)
    b.close()

(HERE / "checks-result.json").write_text(json.dumps(results, indent=1))
print(f"{sum(r['pass'] for r in results)}/{len(results)} passed")

if any(not row["pass"] for row in results): raise SystemExit(1)
