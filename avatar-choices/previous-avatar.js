// Original MaintiDoc character: a 2D rig drawn in SVG and animated like a VTuber model.
// Everything visible is defined here, so another character can replace it behind the same API.
const NS = 'http://www.w3.org/2000/svg';
const lerp = (a, b, k) => a + (b - a) * k;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

const ART = `
<defs>
  <linearGradient id="hairG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4b3a3a"/><stop offset="1" stop-color="#2a2027"/></linearGradient>
  <linearGradient id="skinG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fbdcc8"/><stop offset="1" stop-color="#f3c6ae"/></linearGradient>
  <linearGradient id="suitG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#2b4a6b"/><stop offset="1" stop-color="#1b3049"/></linearGradient>
  <linearGradient id="irisG" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#173f4d"/><stop offset=".55" stop-color="#2f7f8c"/><stop offset="1" stop-color="#8fd3d0"/></linearGradient>
  <clipPath id="eyeL"><path data-p="clipL"/></clipPath>
  <clipPath id="eyeR"><path data-p="clipR"/></clipPath>
  <clipPath id="mouthC"><path data-p="mouthClip"/></clipPath>
  <clipPath id="faceC"><path d="M132 176 C130 236 150 280 200 306 C250 280 270 236 268 176 C266 118 236 96 200 96 C164 96 134 118 132 176Z"/></clipPath>
</defs>
<g data-p="backHair">
  <path fill="url(#hairG)" d="M200 66 C126 64 104 122 106 186 C107 240 104 280 120 318 C140 334 168 326 176 312 L224 312 C232 326 260 334 280 318 C296 280 293 240 294 186 C296 122 274 64 200 66Z"/>
</g>
<g data-p="body">
  <path fill="#e9b79f" d="M176 280 L176 334 L170 346 L200 396 L230 346 L224 334 L224 280Z"/>
  <path fill="#d99f88" opacity=".7" d="M176 296 C186 316 214 316 224 296 L224 312 C212 328 188 328 176 312Z"/>
  <path fill="url(#suitG)" d="M44 520 C44 420 62 384 112 366 L170 344 L200 400 L230 344 L288 366 C338 384 356 420 356 520Z"/>
  <path fill="#f7f9fc" d="M170 340 L200 420 L230 340 L238 356 L212 440 L188 440 L162 356Z"/>
  <path fill="#ffffff" stroke="#d5dde8" stroke-width="1.5" d="M173 332 L200 372 L180 392 L158 350Z M227 332 L200 372 L220 392 L242 350Z"/>
  <path fill="#c8553d" d="M193 374 L207 374 L211 388 L205 396 L212 450 L200 466 L188 450 L195 396 L189 388Z"/>
  <path fill="#223c58" stroke="#16283b" stroke-width="1.5" d="M158 348 L128 366 L140 398 L128 408 L190 520 L200 520 L200 470Z M242 348 L272 366 L260 398 L272 408 L210 520 L200 520 L200 470Z"/>
  <path stroke="#16283b" stroke-width="2" fill="none" opacity=".5" d="M88 430 C92 460 94 490 94 520 M312 430 C308 460 306 490 306 520"/>
  <g transform="translate(262 440)"><rect width="44" height="26" rx="4" fill="#f7f9fc"/><rect width="44" height="8" rx="3" fill="#2f7f8c"/><rect x="6" y="13" width="24" height="3" rx="1.5" fill="#6b7c8f"/><rect x="6" y="19" width="16" height="3" rx="1.5" fill="#a9b6c4"/></g>
</g>
<g data-p="head">
  <g data-p="ears"><ellipse cx="131" cy="206" rx="11" ry="18" fill="#f0c0a8"/><ellipse cx="269" cy="206" rx="11" ry="18" fill="#f0c0a8"/></g>
  <path fill="url(#skinG)" d="M132 176 C130 236 150 280 200 306 C250 280 270 236 268 176 C266 118 236 96 200 96 C164 96 134 118 132 176Z"/>
  <g clip-path="url(#faceC)"><path data-p="hairShadow" fill="#d99f88" opacity=".45" d="M120 90 H280 V176 C262 158 250 146 240 134 C220 160 170 170 146 166 L132 200 L120 200Z"/></g>
  <g data-p="face">
    <ellipse data-p="blushL" cx="156" cy="238" rx="15" ry="7" fill="#ef8f7c" opacity=".22"/><ellipse data-p="blushR" cx="244" cy="238" rx="15" ry="7" fill="#ef8f7c" opacity=".22"/>
    <g clip-path="url(#eyeL)"><rect x="138" y="180" width="48" height="52" fill="#fff"/><g data-p="irisL"><ellipse cx="163" cy="208" rx="11.5" ry="14.5" fill="url(#irisG)"/><ellipse cx="163" cy="208" rx="5" ry="7" fill="#0c2028"/><circle cx="167.5" cy="201" r="3.8" fill="#fff"/><circle cx="159" cy="215" r="1.9" fill="#fff" opacity=".8"/></g><rect x="138" y="180" width="48" height="17" fill="#7d93a8" opacity=".28"/></g>
    <g clip-path="url(#eyeR)"><rect x="214" y="180" width="48" height="52" fill="#fff"/><g data-p="irisR"><ellipse cx="237" cy="208" rx="11.5" ry="14.5" fill="url(#irisG)"/><ellipse cx="237" cy="208" rx="5" ry="7" fill="#0c2028"/><circle cx="241.500" cy="201" r="3.8" fill="#fff"/><circle cx="233" cy="215" r="1.9" fill="#fff" opacity=".8"/></g><rect x="214" y="180" width="48" height="17" fill="#7d93a8" opacity=".28"/></g>
    <path data-p="lashL" fill="none" stroke="#2a2027" stroke-width="4.200" stroke-linecap="round"/><path data-p="lashR" fill="none" stroke="#2a2027" stroke-width="4.200" stroke-linecap="round"/>
    <path data-p="lowL" fill="none" stroke="#8a5a50" stroke-width="1.400" stroke-linecap="round" opacity=".7"/><path data-p="lowR" fill="none" stroke="#8a5a50" stroke-width="1.400" stroke-linecap="round" opacity=".7"/>
    <path data-p="browL" fill="none" stroke="#3b2d30" stroke-width="4" stroke-linecap="round" d="M144 178 Q160 168 179 174"/><path data-p="browR" fill="none" stroke="#3b2d30" stroke-width="4" stroke-linecap="round" d="M221 174 Q240 168 256 178"/>
    <path data-p="nose" fill="none" stroke="#cf8f78" stroke-width="2.200" stroke-linecap="round" d="M201 228 Q205 238 198 240"/>
    <path data-p="mouth" fill="#8a2f38" stroke="#a0474a" stroke-width="1.800" stroke-linejoin="round"/>
    <g clip-path="url(#mouthC)"><rect data-p="teeth" x="176" width="48" height="6" fill="#fff"/><ellipse data-p="tongue" cx="200" rx="13" ry="7" fill="#e07a7a"/></g>
    <path data-p="smile" fill="none" stroke="#a0474a" stroke-width="2.600" stroke-linecap="round"/>
  </g>
  <g data-p="frontHair">
    <path fill="url(#hairG)" d="M122 206 C108 120 146 74 204 74 C264 74 292 122 278 206 C272 180 262 162 246 146 C243 138 240 132 238 126 C222 152 180 166 150 162 C136 174 128 188 122 206Z"/>
    <path fill="none" stroke="#7a6261" stroke-width="5" stroke-linecap="round" opacity=".5" d="M150 112 C168 96 194 92 214 96"/>
  </g>
  <g data-p="lockL"><path fill="url(#hairG)" d="M126 170 C114 204 116 246 128 278 C134 252 134 222 141 184Z"/></g>
  <g data-p="lockR"><path fill="url(#hairG)" d="M274 170 C286 204 284 246 272 278 C266 252 266 222 259 184Z"/></g>
  <g data-p="headset">
    <path fill="none" stroke="#dfe6ee" stroke-width="7" stroke-linecap="round" d="M118 200 C108 40 292 40 282 200"/>
    <rect x="106" y="186" width="22" height="42" rx="10" fill="#33485d"/><rect x="272" y="186" width="22" height="42" rx="10" fill="#33485d"/>
    <rect x="110" y="196" width="6" height="22" rx="3" fill="#55c2bd"/><rect x="284" y="196" width="6" height="22" rx="3" fill="#55c2bd"/>
    <path fill="none" stroke="#33485d" stroke-width="4" stroke-linecap="round" d="M117 226 C120 262 140 276 160 276"/><rect x="156" y="270" width="18" height="11" rx="5.500" fill="#33485d"/>
  </g>
</g>`;

export class Avatar {
  constructor(svg) {
    svg.setAttribute('viewBox', '30 36 340 440');
    svg.innerHTML = ART;
    this.p = {};
    svg.querySelectorAll('[data-p]').forEach(el => { this.p[el.dataset.p] = el; });
    this.mode = 'idle';
    this.mouth = [0, 0];                // target: opening, roundness (0-1)
    this.now = { ax: 0, ay: 0, az: 0, gx: 0, gy: 0, open: 0, round: 0, brow: 0, lid: 1, sway: 0 };
    this.swayV = 0;
    this.nextBlink = 1500;
    this.blinkAt = -1000;
    this.look = { x: 0, y: 0, until: 0 };
    this.calm = matchMedia('(prefers-reduced-motion: reduce)').matches ? 0.15 : 1;
    this.last = performance.now();
    const tick = t => { this.update(t, Math.min(50, t - this.last) / 1000); this.last = t; requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }

  setMode(mode) { this.mode = mode; this.look.until = 0; }
  setMouth(open, round) { this.mouth = [open, round]; }

  update(t, dt) {
    const s = t / 1000, n = this.now, m = this.calm, talking = this.mode === 'speaking', thinking = this.mode === 'thinking';
    const k = rate => 1 - Math.exp(-rate * dt);
    if (t > this.look.until) {
      this.look = thinking ? { x: 0.55 + Math.random() * 0.3, y: -0.6, until: t + 1400 + Math.random() * 1200 }
        : { x: (Math.random() - 0.5) * (Math.random() < 0.3 ? 0.9 : 0.2), y: (Math.random() - 0.5) * 0.25, until: t + 900 + Math.random() * 2200 };
    }
    const energy = talking ? this.mouth[0] : 0;
    const targetX = (Math.sin(s * 0.55) * 0.28 + this.look.x * 0.45) * m;
    const targetY = (Math.sin(s * 0.8 + 1) * 0.16 + this.look.y * 0.4 + (talking ? Math.sin(s * 3.1) * 0.16 + energy * 0.2 : 0)) * m;
    const targetZ = (Math.sin(s * 0.42) * 1.3 + (this.mode === 'listening' ? 2.6 : 0) + (thinking ? -3 : 0)) * m;
    const before = n.ax;
    n.ax = lerp(n.ax, targetX, k(4)); n.ay = lerp(n.ay, targetY, k(5)); n.az = lerp(n.az, targetZ, k(3));
    n.gx = lerp(n.gx, this.look.x, k(16)); n.gy = lerp(n.gy, this.look.y, k(16));
    n.open = lerp(n.open, this.mouth[0], k(28)); n.round = lerp(n.round, this.mouth[1], k(18));
    n.brow = lerp(n.brow, thinking ? 1 : this.mode === 'listening' ? 0.45 : energy * 0.5, k(6));
    // Hair follows the head on a damped spring.
    this.swayV += ((n.ax - before) * -160 - n.sway * 60 - this.swayV * 7) * dt;
    n.sway = clamp(n.sway + this.swayV * dt, -4, 4);
    if (t > this.nextBlink) { this.blinkAt = t; this.nextBlink = t + (Math.random() < 0.15 ? 260 : 2200 + Math.random() * 3200); }
    const b = (t - this.blinkAt) / 170;
    n.lid = b < 1 ? Math.abs(b * 2 - 1) : 1;
    this.draw(s);
  }

  draw(s) {
    const p = this.p, n = this.now, move = (el, x, y, extra = '') => el.setAttribute('transform', `translate(${x.toFixed(2)} ${y.toFixed(2)}) ${extra}`);
    const breath = Math.sin(s * 1.5) * 1.6 * this.calm;
    move(p.body, n.ax * 2, breath * 0.6);
    move(p.head, n.ax * 5, breath + n.ay * 3, `rotate(${n.az.toFixed(2)} 200 310)`);
    move(p.backHair, n.ax * 1 + n.sway * 0.4, breath + n.ay * 1.5, `rotate(${(n.az * 0.9).toFixed(2)} 200 310)`);
    move(p.face, n.ax * 11, n.ay * 8);
    move(p.nose, n.ax * 5, n.ay * 2);
    move(p.ears, -n.ax * 5, -n.ay * 3);
    move(p.frontHair, n.ax * 5, n.ay * 4);
    move(p.hairShadow, n.ax * 7, n.ay * 6 + 6);
    move(p.lockL, n.ax * 4, n.ay * 3, `rotate(${n.sway.toFixed(2)} 128 176)`);
    move(p.lockR, n.ax * 4, n.ay * 3, `rotate(${n.sway.toFixed(2)} 272 176)`);
    move(p.headset, n.ax * -1, n.ay * 1);
    move(p.browL, 0, -n.brow * 5); move(p.browR, 0, -n.brow * 3.5);
    for (const [side, cx, dir] of [['L', 162, -1], ['R', 238, 1]]) {
      const inner = cx - dir * 20, outer = cx + dir * 21, top = 209 - 25 * n.lid + 6 * (1 - n.lid), low = 209 + 17 * n.lid + 7 * (1 - n.lid);
      const upper = `M${inner} 210 C${cx - dir * 13} ${top} ${cx + dir * 12} ${top - 1} ${outer} 206`;
      const lower = `M${inner} 210 C${cx - dir * 11} ${low} ${cx + dir * 13} ${low} ${outer} 206`;
      p['clip' + side].setAttribute('d', `${upper} C${cx + dir * 13} ${low} ${cx - dir * 11} ${low} ${inner} 210Z`);
      p['lash' + side].setAttribute('d', `${upper} l${dir * 4} -3`);
      p['low' + side].setAttribute('d', lower);
      move(p['iris' + side], n.gx * 5, n.gy * 4);
    }
    const open = n.open, w = lerp(17, 9, n.round * Math.min(1, open * 2)) + open * 2, y = 264, h = open * 21;
    const d = `M${200 - w} ${y} Q200 ${y - 3 - open * 4} ${200 + w} ${y} Q${200 + w * 0.8} ${y + h} 200 ${y + h} Q${200 - w * 0.8} ${y + h} ${200 - w} ${y}Z`;
    const visible = open > 0.06;
    p.mouth.setAttribute('d', d); p.mouthClip.setAttribute('d', d);
    p.mouth.style.opacity = visible ? 1 : 0;
    p.teeth.setAttribute('y', y - 5); p.teeth.style.opacity = open > 0.25 ? 0.95 : 0;
    p.tongue.setAttribute('cy', y + h); p.tongue.style.opacity = open > 0.3 ? 1 : 0;
    p.smile.setAttribute('d', `M184 ${y - 1} Q200 ${y + 8} 216 ${y - 1}`);
    p.smile.style.opacity = visible ? 0 : 1;
  }
}
