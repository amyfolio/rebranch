"""Movement fixtures test detector logic, not clinical accuracy or live-camera quality."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright


def run_pose_checks(pg, check, shot=None):
    pg.evaluate("""() => {
      window.poseOriginalMedia = navigator.mediaDevices.getUserMedia;
      navigator.mediaDevices.getUserMedia = async () => { throw new Error('camera unavailable in automated checks'); };
      window.poseTestTime=0;
      window.poseNames={ 'heel-slide':'Heel slide','seated-knee-extension':'Seated knee extension','sit-to-stand':'Sit to stand','quad-set':'Thigh tighten (quad set)','heel-raise':'Heel raise, holding on' };
      window.poseIds=Object.fromEntries(Object.keys(poseNames).map(k=>[k,k==='seated-knee-extension'?'knee-extension':k]));
      window.poseFixture=(mode,away=false,aspect=1) => {
        const lm=Array.from({length:33},()=>({x:.5,y:.5,visibility:0}));
        const set=(i,x,y)=>lm[i]={x:x/aspect,y,visibility:.9,presence:.95};
        if(mode==='seated-knee-extension') {set(11,.35,.20);set(23,.35,.45);set(25,.55,.45);set(27,away?.75:.55,away?.45:.65);}
        if(mode==='heel-slide'||mode==='quad-set') {set(23,.25,.6);set(25,.45,.6);set(27,away?.5:.65,away?.793649:.6);}
        if(mode==='sit-to-stand') {set(11,away?.55:.4,away?.06:.25);set(23,away?.55:.4,away?.31:.5);set(25,.6,.5);set(27,.6,.7);}
        if(mode==='heel-raise') {set(11,.5,away?.07:.1);set(23,.5,away?.27:.3);set(25,.5,away?.47:.5);set(27,.5,away?.67:.7);set(29,.48,away?.69:.73);set(31,.60,.73);}
        return lm;
      };
      window.poseFrames=(mode,away,n=5,aspect=1,edit=null)=>{
        for(let i=0;i<n;i++) {poseTestTime+=250;const lm=poseFixture(mode,away,aspect);if(edit)edit(lm);App._poseFeed(lm,poseTestTime,aspect);}
      };
      window.poseBegin=async mode=>{
        if(App._state.screen==='posture')App.endPose();
        App.lib(poseIds[mode]);await App.pose(poseNames[mode]);poseTestTime=0;
      };
    }""")
    modes = ['heel-slide', 'seated-knee-extension', 'sit-to-stand', 'quad-set', 'heel-raise']
    for mode in modes:
        pg.evaluate("async mode=>await poseBegin(mode)", mode)
        check(f"{mode}: shared camera opens with correct mode and no score", pg.evaluate("mode=>App._state.pose.mode===mode && !document.querySelector('.pose-hud').textContent.includes('Score')", mode))
        pg.evaluate("mode=>{poseFrames(mode,false,6);poseFrames(mode,false,20)}", mode)
        check(f"{mode}: stable start calibrates without counting", pg.evaluate("!!App._state.pose.base && App._state.pose.reps===0"))
        if mode == 'quad-set':
            pg.evaluate("mode=>{poseFrames(mode,true,5);poseFrames(mode,false,5)}", mode)
            check("Quad set: visible movement never pretends to detect muscle contractions", pg.evaluate("App._state.pose.reps===0"))
            pg.get_by_role('button', name='Confirm a rep', exact=True).click()
            pg.evaluate("App.endPose();App.endPose()")
            check("Quad set: explicit confirmation saves once with user provenance and no score", pg.evaluate("App._state.entries.at(-1).done===1 && App._state.entries.at(-1).source==='user-confirmed' && App._state.entries.at(-1).formScore==null"))
            continue
        pg.evaluate("mode=>{poseFrames(mode,true,5);poseFrames(mode,false,5)}", mode)
        check(f"{mode}: visible movement and return count one cycle", pg.evaluate("App._state.pose.reps===1"))
        check(f"{mode}: a steady rep gets positive feedback", pg.evaluate("App._state.pose.form?.ok===true && !!document.querySelector('.pose-msg.ok')"))
        # Loss of visibility must invalidate an unfinished cycle, not finish it on reacquisition.
        pg.evaluate("mode=>{poseFrames(mode,true,5);App._poseFeed(null,poseTestTime+=250);poseFrames(mode,false,6)}", mode)
        check(f"{mode}: tracking loss cannot complete a rep", pg.evaluate("App._state.pose.reps===1"))
        pg.evaluate("mode=>poseFrames(mode,false,5,1,lm=>lm.forEach(p=>p.visibility=.2))", mode)
        check(f"{mode}: low confidence pauses tracking", pg.evaluate("!App._state.pose.tracking && App._state.pose.reps===1 && !App._state.pose.base"))
        pg.evaluate("mode=>{poseFrames(mode,false,6);poseFrames(mode,true,5);poseFrames(mode,false,5)}", mode)
        check(f"{mode}: reacquisition requires a fresh complete cycle", pg.evaluate("App._state.pose.reps===2"))
        if shot and mode == 'heel-slide':
            shot('28-form-check')
        pg.evaluate("App.endPose();App.endPose()")
        check(f"{mode}: save preserves estimated camera provenance without invented score/pain", pg.evaluate("mode=>{const e=App._state.entries.at(-1);return e.done===2 && e.source==='camera' && e.countEstimated && e.trackingMode===mode && e.formScore==null && e.pain===null}", mode))
    # Form feedback: faults are named and the rep is not counted; partial and rushed reps get a cue.
    pg.evaluate("""async()=>{await poseBegin('heel-slide');poseFrames('heel-slide',false,6);poseFrames('heel-slide',false,20);
      poseFrames('heel-slide',true,3,1,lm=>{[23,25,27].forEach(i=>lm[i].x+=.1)});poseFrames('heel-slide',true,2);poseFrames('heel-slide',false,5)}""")
    check("Form: shifting hips is named and that rep does not count", pg.evaluate("App._state.pose.reps===0 && App._state.pose.form?.ok===false && App._state.pose.form.cue.includes('hips')"))
    pg.evaluate("""async()=>{await poseBegin('seated-knee-extension');poseFrames('seated-knee-extension',false,6);poseFrames('seated-knee-extension',false,20);
      poseFrames('seated-knee-extension',true,3,1,lm=>{lm[27]={x:.6,y:.64,visibility:.9,presence:.95}});poseFrames('seated-knee-extension',false,5)}""")
    check("Form: a partial movement asks to move further and does not count", pg.evaluate("App._state.pose.reps===0 && App._state.pose.form?.cue==='Try to move a little further.'"))
    pg.evaluate("()=>{poseFrames('seated-knee-extension',true,4);poseFrames('seated-knee-extension',false,5)}")
    check("Form: a rushed rep counts but asks to slow down", pg.evaluate("App._state.pose.reps===1 && App._state.pose.form?.cue==='Slow it down a little.' && !!document.querySelector('.pose-msg.fix')"))
    pg.evaluate("App.endPose();App.endPose()")
    # Sit to stand works from a waist-up view: knees and feet out of frame.
    pg.evaluate("""async()=>{await poseBegin('sit-to-stand');const half=lm=>{[25,27].forEach(i=>lm[i].visibility=0)};
      poseFrames('sit-to-stand',false,26,1,half);poseFrames('sit-to-stand',true,5,1,half);poseFrames('sit-to-stand',false,5,1,half)}""")
    check("Sit to stand counts from a waist-up view (no knees or feet)", pg.evaluate("App._state.pose.reps===1 && App._state.pose.form?.ok===true"))
    check("Library Sit to stand shows the source's 15-rep target", pg.evaluate("App._state.pose.target===15 && document.querySelector('.pcnt span').textContent==='of 15 reps' && !App._state.pose.complete"))
    pg.evaluate("App.endPose()")
    result = pg.evaluate("""async()=>{
      const mode='sit-to-stand';
      App._state.plan=[{name:'Sit to stand',sets:3,reps:2,holdSeconds:null,side:null,unclear:[]}];
      App._state.idx=0;App._go('exercise');await App.pose('Sit to stand');poseTestTime=0;
      const P=App._state.pose, before=App._state.entries.length;
      poseFrames(mode,false,6);
      poseFrames(mode,false,3,1,lm=>{lm[11].y-=.08;lm[23].y-=.08;});
      poseFrames(mode,false,5);
      const short=P.reps===0 && document.querySelector('.pose-msg.fix')?.textContent.includes('rise looked short');
      const expected='2 reps. Set complete.';
      const spoken=[], originalSpeak=speechSynthesis.speak, originalAudio=App._state.audio;
      App._state.audio=true;
      speechSynthesis.speak=utterance=>spoken.push(utterance.text);
      for(let i=0;i<3;i++) {poseFrames(mode,true,5);poseFrames(mode,false,5);}
      speechSynthesis.speak=originalSpeak;
      App._state.audio=originalAudio;
      const completed=P.target===2 && P.complete && P.reps===2 && spoken.at(-1)===expected &&
        spoken.filter(text=>text===expected).length===1 &&
        document.querySelector('.pose-msg').textContent==='Set complete' &&
        document.querySelector('.pose-spoken').textContent===expected &&
        App._state.entries.length===before;
      App.endPose();App.endPose();
      return [short, completed, App._state.entries.length===before+1 && App._state.entries.at(-1).done===2];
    }""")
    check("Sit to stand gives a short-rise cue without counting it", result[0])
    check("Plan reps supply a per-set target, spoken once, that caps the count", result[1])
    check("Completed camera set saves once when Done is tapped", result[2])
    # Same physical geometry at a different image aspect ratio must produce the same count.
    pg.evaluate("async()=>{await poseBegin('seated-knee-extension');poseFrames('seated-knee-extension',false,6,1.8);poseFrames('seated-knee-extension',true,5,1.8);poseFrames('seated-knee-extension',false,5,1.8)}")
    check('Camera aspect ratio does not distort movement detection', pg.evaluate("App._state.pose.reps===1"))
    pg.evaluate("App.endPose()")
    # Every exercise must expose one common camera action in both detail and player.
    for mode in modes:
        result=pg.evaluate("""mode=>{
          App.lib(poseIds[mode]);const detail=document.querySelectorAll('[data-form-check]');
          const ok=detail.length===1&&detail[0].dataset.formCheck===mode;
          App._state.plan=[{name:poseNames[mode],sets:1,reps:3,holdSeconds:null,side:null,notes:'',unclear:[]}];App._state.idx=0;App._go('exercise');
          const player=document.querySelectorAll('[data-form-check]');return ok&&player.length===1&&player[0].dataset.formCheck===mode;
        }""",mode)
        check(f'{mode}: Library and player share exactly one camera control',result)
    pg.evaluate("App.tab('log')")
    check('My log distinguishes camera estimates and user confirmations',pg.evaluate("document.querySelector('#phone').textContent.includes('estimated by camera') && document.querySelector('#phone').textContent.includes('confirmed by me')"))
    pg.evaluate('App.share()')
    check('Shared therapist note retains count provenance',pg.evaluate("App._state.summaryRes.summary.includes('estimated by camera') && App._state.summaryRes.summary.includes('confirmed by me')"))
    result=pg.evaluate("""async()=>{
      if(App._state.screen==='posture')App.endPose();App.lib('heel-slide');
      let resolve;window.stoppedPoseTracks=0;
      navigator.mediaDevices.getUserMedia=()=>new Promise(r=>resolve=r);
      const pending=App.pose('Heel slide');App.endPose();
      resolve({getTracks:()=>[{stop:()=>window.stoppedPoseTracks++}]});await pending;
      return stoppedPoseTracks===1 && App._state.screen==='libitem' && App._state.pose===null;
    }""")
    check('Exiting while camera permission is pending stops the late stream',result)
    result=pg.evaluate("""async()=>{
      let calls=0;navigator.mediaDevices.getUserMedia=async()=>{calls++;throw new Error('denied')};
      const n=App._state.entries.length;await App.pose('Unknown exercise');
      return calls===0 && App._state.entries.length===n;
    }""")
    check('Unknown exercises cannot open a mismatched tracking mode',result)
    for width,height in [(320,640),(390,844)]:
        pg.set_viewport_size({'width':width,'height':height})
        for mode in modes:
            pg.evaluate('async mode=>await poseBegin(mode)',mode)
            pg.evaluate('App._poseFeed(null,0)')
            check(f'{mode}: camera controls fit at {width}px',pg.evaluate("""()=>{
              const p=document.querySelector('#phone').getBoundingClientRect(),wrap=document.querySelector('.pose-wrap').getBoundingClientRect();
              const hud=document.querySelector('.pose-hud').getBoundingClientRect(),msg=document.querySelector('.pose-msg').getBoundingClientRect();
              const apart=msg.bottom<=hud.top||msg.top>=hud.bottom||msg.right<=hud.left||msg.left>=hud.right; return wrap.height>=120 && apart && [...document.querySelectorAll('#phone button')].every(b=>{const r=b.getBoundingClientRect();return r.width>=48 && r.height>=48 && r.right<=p.right+1});
            }"""))
            if shot and width==320 and mode=='quad-set':shot('29-quad-camera-320')
            pg.evaluate('App.endPose()')
    pg.set_viewport_size({'width':390,'height':844})
    pg.evaluate("navigator.mediaDevices.getUserMedia=poseOriginalMedia;App._go('ready')")


if __name__ == '__main__':
    results=[]
    def check(name,ok):
        results.append({'name':name,'pass':bool(ok)})
        print(('PASS ' if ok else 'FAIL ')+name)
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='msedge',headless=True)
        page=browser.new_page(viewport={'width':390,'height':844})
        page.goto('http://127.0.0.1:8765/app/index.html?ai=mock&review=1',wait_until='domcontentloaded')
        page.wait_for_function('window.App && App._ready')
        page.evaluate('async()=>{await App.resetAll();App._state.audio=false}')
        run_pose_checks(page,check)
        browser.close()
    Path(__file__).with_name('pose-checks-result.json').write_text(json.dumps(results,indent=2))
    print(f'{sum(r["pass"] for r in results)}/{len(results)} passed')
    if not all(r['pass'] for r in results):raise SystemExit(1)
