/* Rebranch voice membrane — procedural WebGL orb (no video, no AI calls).
   Usage:
     const orb = new VoiceOrb(canvas, { dark: false });
     orb.setState('idle' | 'listening' | 'processing' | 'speaking' | 'paused');
     orb.setLevel(0..1)      // live amplitude (mic or playback)
     orb.pulse(0..1)         // impulse, e.g. a speechSynthesis word boundary
     const stop = await orb.attachMic(stream)  // real mic amplitude via AnalyserNode
   The canvas is decorative (aria-hidden); the owning button carries the label. */
(function () {
  'use strict';

  const VERT = `attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}`;

  const FRAG = `precision highp float;
uniform vec2 uRes;
uniform float uFlow;   // internal gradient phase (accumulated, never jumps)
uniform float uWob;    // membrane wobble phase (accumulated)
uniform float uBreath; // -1..1 * amplitude, already scaled
uniform float uScale;  // overall size
uniform float uMorph;  // membrane deformation amount
uniform float uHalo;   // halo spread
uniform float uSat;    // 1 = full colour, lower = resting
uniform float uGlow;   // inner brightness (level in reduced motion)
uniform float uDark;   // 0 light ground, 1 dark ground
uniform float uSpin;   // colour-lobe rotation phase (accumulated, speed set per state)
uniform float uEnergy; // smoothed live voice level 0..1

const vec3 PETROL = vec3(.027,.341,.416);
const vec3 MINT   = vec3(.502,.851,.804);
const vec3 ICE    = vec3(.835,.961,.980);
const vec3 LAV    = vec3(.847,.855,1.000);

float hash(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float noise(vec2 p){vec2 i=floor(p),f=fract(p);vec2 u=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+vec2(1,0)),u.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),u.x),u.y);}
float fbm(vec2 p){float a=.5,s=0.;for(int i=0;i<4;i++){s+=a*noise(p);p=p*2.03+vec2(1.7,9.2);a*=.5;}return s;}

// Radial offset of the membrane at angle a. Noise is sampled on a circle, so there is no seam.
float shape(float a,float ph,float amt,float detail){
  vec2 c=vec2(cos(a),sin(a));
  float n1=noise(c*1.05+vec2(ph*.55,-ph*.40))-.5;
  float n2=noise(c*2.10+vec2(-ph*.85,ph*.70)+7.3)-.5;
  float tri=cos(3.*a+ph*.33);              // soft rounded-triangle tendency (reference 2)
  return amt*(.62*n1+detail*n2+.07*tri);
}

void main(){
  vec2 uv=(gl_FragCoord.xy-.5*uRes)/min(uRes.x,uRes.y);
  float r=length(uv), a=atan(uv.y,uv.x);
  float R=.26*uScale*(1.+uBreath);                    // radius of the aqua ring peak

  // amorphous membrane: the whole radial profile follows the deforming boundary
  float Rm=R*(1.+shape(a+.7,uWob*1.17+3.1,uMorph*.85,.13)+uEnergy*.035*sin(3.*a-uSpin*2.2+uWob));
  float s=r/Rm;                                       // 0 centre, 1 ring peak
  float so=r/(R*(1.+shape(a,uWob*.8,uMorph*.9,.0)));  // smoother coordinate for the outer fade

  // slow internal movement
  vec2 p=uv*2.4;
  vec2 q=vec2(fbm(p+vec2(0.,uFlow*.5)),fbm(p+vec2(5.2,1.3)-uFlow*.4));
  float f=fbm(p+2.2*q+uFlow*.2);

  // radial profile sampled from Eliv's reference (centre -> ring -> fade)
  vec3 c0=vec3(.922,.992,.996);   // #EBFDFE centre
  vec3 c1=vec3(.886,.984,.992);   // #E2FBFD
  vec3 c2=vec3(.835,.976,.984);   // #D5F9FB
  vec3 c3=vec3(.725,.961,.961);   // #B9F5F5 ring (average)
  vec3 cS=vec3(.557,.933,.933);   // #8EEEEE ring (strong spots)
  vec3 c4=vec3(.788,.957,.961);   // #C9F4F5
  vec3 c5=vec3(.871,.965,.969);   // #DEF6F7
  vec3 c6=vec3(.957,.980,.984);   // #F4FAFB edge of fade
  vec3 cB=vec3(.835,.945,.980);   // #D5F1FA bluish (lower left)
  vec3 cG=vec3(.749,.965,.922);   // #BFF6EB mint-green (right)

  // ring strength varies around the circle: strongest upper-left and lower-right
  float k=.5-.5*sin(2.*(a-uSpin))+.35*(f-.5);
  k=clamp(k,0.,1.);
  vec3 ring=mix(c3,cS,k*k);
  ring=mix(ring,cG,.25*smoothstep(.6,1.,cos(a+.2)));  // hint of mint on the right
  ring=mix(ring,cB,.45*smoothstep(.55,1.,-sin(a+.8))*(1.-k)); // bluish lower left
  // brand lavender #D8DAFF: two lobes drifting the opposite way to the aqua
  vec3 LAV2=mix(LAV,vec3(.70,.62,.96),.34);             // lavender deepened just enough to read on white
  float lv=smoothstep(.35,1.,.5+.5*cos(a+uSpin*1.35+2.1+f*1.6));
  ring=mix(ring,LAV2,.48*lv*lv);
  ring=mix(ring,cS,uEnergy*.45*(1.-lv));                  // voice makes the aqua brighter

  vec3 col=c0;
  col=mix(col,c1,smoothstep(.30,.55,s));
  col=mix(col,c2,smoothstep(.55,.75,s));
  col=mix(col,LAV,.22*smoothstep(.45,.9,q.y+.25*sin(uSpin+a)));   // faint lavender wash inside
  col=mix(col,ring,smoothstep(.80-.14*uEnergy,1.0,s));
  float out1=smoothstep(1.0,1.22,so), out2=smoothstep(1.22,1.45,so), out3=smoothstep(1.45,1.72,so);
  col=mix(col,mix(mix(c4,cB,.25*(1.-k)),LAV,.45*lv),out1);
  col=mix(col,c5,out2);
  col=mix(col,c6,out3);

  // faint concentric ripples inside, as in the reference
  col+=.0035*sin(s*30.+f*5.+uFlow)*(1.-smoothstep(.5,.9,s));

  // halo grows with voice level / set progress via uHalo
  float ext=1.72+(uHalo-1.42)*1.4;
  float al=1.-smoothstep(mix(ext-.45,1.0,uDark),mix(ext,ext-.12,uDark),so); // dark ground: fade right after the ring
  al*=mix(1.,.9,uDark);
  col+=uGlow*.05;

  float g=dot(col,vec3(.299,.587,.114));
  col=mix(vec3(g),col,uSat);
  col+=(hash(gl_FragCoord.xy)-.5)/255.;               // anti-banding only, invisible
  gl_FragColor=vec4(clamp(col,0.,1.)*al,al);           // premultiplied
}`;

  // Per-state targets. Transitions ease toward these, so any state can follow any other.
  const STATES = {
    idle:       { scale: 1.00, morph: .14, halo: 1.42, sat: 1.00, breath: .030, flow: .10, wob: .22, spin: 0.22 },
    listening:  { scale: 1.02, morph: .20, halo: 1.46, sat: 1.00, breath: .012, flow: .22, wob: .40, spin: 0.55 },
    processing: { scale: .97,  morph: .12, halo: 1.40, sat: 1.00, breath: .010, flow: .75, wob: .18, spin: 1.5 },
    speaking:   { scale: 1.00, morph: .17, halo: 1.44, sat: 1.00, breath: .010, flow: .28, wob: .30, spin: 0.7 },
    paused:     { scale: .93,  morph: .03, halo: 1.28, sat: .55,  breath: .006, flow: .025, wob: .04, spin: 0.03 },
    // session counting: each rep is an elastic beat; a hold slowly stretches the membrane
    counting:   { scale: 1.00, morph: .10, halo: 1.40, sat: 1.00, breath: .012, flow: .12, wob: .18, spin: 0.25 },
    holding:    { scale: 1.00, morph: .05, halo: 1.38, sat: 1.00, breath: .000, flow: .06, wob: .06, spin: 0.12 }
  };
  const KEYS = ['scale', 'morph', 'halo', 'sat', 'breath', 'flow', 'wob', 'spin'];
  const TAU_STATE = .55, TAU_ATTACK = .045, TAU_RELEASE = .22;
  const SPRING = new Set(['scale', 'morph', 'halo']), OMEGA = 6.5, ZETA = .55;  // ~10% overshoot

  class VoiceOrb {
    constructor(canvas, opts = {}) {
      this.canvas = canvas;
      this.dark = opts.dark ? 1 : 0;
      this.state = 'idle';
      this.cur = { ...STATES.idle }; this.vel = {}; this.progress = 0; this.hold = 0;
      this.rawLevel = 0; this.level = 0; this.impulse = 0;
      this.spin = Math.random() * 6; this.flow = Math.random() * 50; this.wob = Math.random() * 50; this.breathPh = 0;
      this.readMic = null;
      this.running = false; this.visible = true; this.last = 0;
      const mq = matchMedia('(prefers-reduced-motion: reduce)');
      this.reduced = opts.reducedMotion ?? mq.matches;
      this._mq = mq; this._onMq = e => { if (opts.reducedMotion == null) this.setReducedMotion(e.matches); };
      mq.addEventListener?.('change', this._onMq);
      this._frame = this._frame.bind(this);
      this.gl = this._initGL();
      if (!this.gl) { canvas.classList.add('orb-fallback'); return; }
      canvas.addEventListener('webglcontextlost', e => { e.preventDefault(); this.gl = null; canvas.classList.add('orb-fallback'); });
      canvas.addEventListener('webglcontextrestored', () => { this.gl = this._initGL(); if (this.gl) { canvas.classList.remove('orb-fallback'); this._kick(); } });
      this._ro = new ResizeObserver(() => { this._resize(); this._kick(); });
      this._ro.observe(canvas);
      this._io = new IntersectionObserver(es => { this.visible = es[0].isIntersecting; this._kick(); });
      this._io.observe(canvas);
      this._onVis = () => this._kick();
      document.addEventListener('visibilitychange', this._onVis);
      this._resize(); this._kick();
    }

    setState(name) { if (!STATES[name] || name === this.state) return; this.state = name; if (name !== 'listening' && name !== 'speaking') this.rawLevel = 0; this._kick(); }
    setLevel(v) { this.rawLevel = Math.max(0, Math.min(1, v || 0)); this._kick(); }
    pulse(v = 1) { this.impulse = Math.min(1, this.impulse + v); this._kick(); }
    // One rep: kick the spring so the membrane stretches and rebounds to rest.
    beat(strength = 1) {
      if (this.reduced) { this.impulse = Math.min(1, this.impulse + .8 * strength); this._kick(); return; }
      this.vel.scale = (this.vel.scale || 0) + .85 * strength;
      this.vel.morph = (this.vel.morph || 0) + .9 * strength;
      this.vel.halo = (this.vel.halo || 0) + .9 * strength;
      this._kick();
    }
    setProgress(p) { this.progress = Math.max(0, Math.min(1, p || 0)); this._kick(); }   // 0..1 of the set
    setHold(p) { this.hold = Math.max(0, Math.min(1, p || 0)); this._kick(); }           // 0..1 of a hold
    setDark(on) { this.dark = on ? 1 : 0; this._kick(); }
    setReducedMotion(on) { this.reduced = !!on; this._kick(); }

    async attachMic(stream) {
      const AC = window.AudioContext || window.webkitAudioContext;
      const ac = new AC(); await ac.resume?.();
      const src = ac.createMediaStreamSource(stream), an = ac.createAnalyser();
      an.fftSize = 1024; an.smoothingTimeConstant = 0; src.connect(an);
      const buf = new Float32Array(an.fftSize);
      this.readMic = () => {
        an.getFloatTimeDomainData(buf);
        let sum = 0; for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
        const db = 20 * Math.log10(Math.sqrt(sum / buf.length) + 1e-7);
        return Math.max(0, Math.min(1, (db + 54) / 36));   // ~-54 dB floor, ~-18 dB full
      };
      this._kick();
      return () => { this.readMic = null; this.rawLevel = 0; try { src.disconnect(); ac.close(); } catch {} };
    }

    destroy() {
      this.running = false; this._ro?.disconnect(); this._io?.disconnect();
      document.removeEventListener('visibilitychange', this._onVis);
      this._mq.removeEventListener?.('change', this._onMq);
    }

    _initGL() {
      const gl = this.canvas.getContext('webgl', { premultipliedAlpha: true, alpha: true, antialias: false });
      if (!gl) return null;
      const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { console.warn(gl.getShaderInfoLog(s)); return null; } return s; };
      const vs = sh(gl.VERTEX_SHADER, VERT), fs = sh(gl.FRAGMENT_SHADER, FRAG);
      if (!vs || !fs) return null;
      const pr = gl.createProgram(); gl.attachShader(pr, vs); gl.attachShader(pr, fs); gl.linkProgram(pr);
      if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) return null;
      gl.useProgram(pr);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const loc = gl.getAttribLocation(pr, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
      this.u = {}; ['uRes', 'uFlow', 'uWob', 'uBreath', 'uScale', 'uMorph', 'uHalo', 'uSat', 'uGlow', 'uDark', 'uSpin', 'uEnergy'].forEach(n => this.u[n] = gl.getUniformLocation(pr, n));
      gl.clearColor(0, 0, 0, 0);
      return gl;
    }

    _resize() {
      const dpr = Math.min(window.devicePixelRatio || 1, 2), b = this.canvas.getBoundingClientRect();
      const w = Math.max(1, Math.round(b.width * dpr)), h = Math.max(1, Math.round(b.height * dpr));
      if (this.canvas.width !== w || this.canvas.height !== h) { this.canvas.width = w; this.canvas.height = h; }
    }

    _kick() {
      if (this.running || !this.gl || !this.visible || document.hidden) return;
      this.running = true; this.last = performance.now(); requestAnimationFrame(this._frame);
    }

    _frame(now) {
      if (!this.running) return;
      if (!this.gl || !this.visible || document.hidden) { this.running = false; return; }
      const dt = Math.min(.05, (now - this.last) / 1000); this.last = now;
      const ease = tau => 1 - Math.exp(-dt / tau);

      // amplitude envelope: fast attack, slower release
      if (this.readMic && this.state === 'listening') this.rawLevel = this.readMic();
      const live = (this.state === 'listening' || this.state === 'speaking') ? Math.max(this.rawLevel, this.impulse) : 0;
      this.level += (live - this.level) * ease(live > this.level ? TAU_ATTACK : TAU_RELEASE);
      this.impulse *= Math.exp(-dt / .16);
      const L = this.level, rm = this.reduced;

      // state targets, then amplitude shaping per state
      const t = { ...STATES[this.state] };
      if (this.state === 'listening') { t.morph += L * .38; t.scale += L * .05; t.halo += L * .10; t.wob += L * 1.1; }
      if (this.state === 'speaking')  { t.scale += L * .12; t.halo += L * .16; t.morph += L * .12; t.wob += L * .5; }
      if (this.state === 'counting')  { t.halo += this.progress * .12; }
      if (this.state === 'holding')   { t.scale += this.hold * .10; t.halo += this.hold * .14 + this.progress * .12; }
      if (rm) { t.morph = .05; t.breath = 0; t.wob = 0; t.flow = 0; t.spin = 0; t.scale = this.state === 'paused' ? .95 : 1; t.halo = 1.40; }
      // Shape keys move on an under-damped spring: the membrane stretches, then settles back to
      // equilibrium with a slight rebound (elasticity / restored movement). Colour keys just ease.
      let moving = false;
      for (const k of KEYS) {
        const d = t[k] - this.cur[k];
        if (SPRING.has(k) && !rm) {
          const v = (this.vel[k] || 0) + (OMEGA * OMEGA * d - 2 * ZETA * OMEGA * (this.vel[k] || 0)) * dt;
          this.vel[k] = v; this.cur[k] += v * dt;
          if (Math.abs(v) > 1e-3) moving = true;
        } else { this.vel[k] = 0; this.cur[k] += d * ease(TAU_STATE); }
        if (Math.abs(d) > 1e-3) moving = true;
      }
      const c = this.cur;
      this.flow += dt * c.flow; this.wob += dt * c.wob; this.spin += dt * (c.spin + L * 1.2);
      this.breathPh += dt * (Math.PI * 2 / 5.2);           // ~11.5 breaths per minute
      const breath = Math.sin(this.breathPh) * c.breath;

      const gl = this.gl, u = this.u;
      gl.viewport(0, 0, this.canvas.width, this.canvas.height);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniform2f(u.uRes, this.canvas.width, this.canvas.height);
      gl.uniform1f(u.uFlow, this.flow); gl.uniform1f(u.uWob, this.wob); gl.uniform1f(u.uBreath, breath);
      gl.uniform1f(u.uScale, c.scale); gl.uniform1f(u.uMorph, c.morph); gl.uniform1f(u.uHalo, c.halo);
      gl.uniform1f(u.uSat, c.sat); gl.uniform1f(u.uGlow, rm ? Math.max(L, this.impulse) : 0); gl.uniform1f(u.uDark, this.dark); gl.uniform1f(u.uSpin, this.spin); gl.uniform1f(u.uEnergy, rm ? 0 : L);
      gl.drawArrays(gl.TRIANGLES, 0, 3);

      // Reduced motion: stop drawing once settled; redraw only on state/level change.
      const idle = rm && !moving && L < .002 && this.impulse < .002 && !this.readMic;
      if (idle) { this.running = false; return; }
      requestAnimationFrame(this._frame);
    }
  }

  VoiceOrb.STATES = Object.keys(STATES);
  window.VoiceOrb = VoiceOrb;
})();
