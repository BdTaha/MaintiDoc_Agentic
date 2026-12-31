// MaintiDoc's 2D character. Artwork: "ToonHead" by Johan Melin (CC BY 4.0,
// https://www.figma.com/community/file/1589627891082866389), via DiceBear. Changes: split into
// moving layers, redrawn talking mouth, animation. The credit on the call page must stay.
// Another character can replace it behind the same API: setMode, setMouth, setMood.
const lerp = (a, b, k) => a + (b - a) * k;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const wave = (s, period, phase = 0) => Math.sin((s / period) * Math.PI * 2 + phase);

const ART = `
<defs>
<clipPath id="eyeL"><path d="M318.5 380.68c29 10 25.5 40 25.5 40s-8 21-52.5 11c-27.15-6.1-26.5-41-26.5-41s24.5-20 53.5-10" fill="#F6F1E4"/></clipPath><clipPath id="eyeR"><path d="M448.65 380.68c-29 10-25.5 40-25.5 40s8 21 52.5 11c27.16-6.1 26.5-41 26.5-41s-24.5-20-53.5-10" fill="#F6F1E4"/></clipPath><clipPath id="mouthC"><path data-p="mouthClip"/></clipPath>
</defs>
<g data-p="rear"><g transform="translate(0 10)"><path d="M384.5 330c69.54 0 138.96 29.46 167.55 88.22 6.94 14.26 7.73 25.3 5.89 34.87-1.85 9.6-6.34 17.72-10.05 26.3-3.7 8.52-6.59 17.41-5.05 28.37 1.53 10.94 7.47 23.88 21.25 40.54 17.88 21.61 23.35 40.5 19.69 56.66-3.67 16.18-16.5 29.8-35.6 40.77-38.2 21.97-101.14 33.23-164.1 33.5-62.97.29-125.82-10.4-163.89-32.24-19.03-10.9-31.8-24.55-35.36-40.92-3.57-16.36 2.02-35.6 20.03-57.77 13.52-16.67 19.33-29.6 20.82-40.55s-1.35-19.84-4.99-28.37c-3.63-8.56-8.02-16.7-9.79-26.3-1.77-9.58-.92-20.62 6.02-34.88 28.62-58.75 98.03-88.2 167.57-88.2Z" fill="#2c1b18" stroke="black"/><path d="M261.1 418.6c41.82-117.47 202.94-117.47 244.76 0 5.08 14.26 5.66 25.32 4.31 34.91-1.35 9.63-4.64 17.77-7.35 26.31s-4.8 17.39-3.67 28.3 5.45 23.82 15.53 40.47c13.07 21.6 17.1 40.5 14.4 56.71-2.68 16.21-12.08 29.8-26.02 40.75-27.9 21.92-73.86 33.16-119.87 33.44s-91.92-10.4-119.72-32.17c-13.9-10.88-23.23-24.5-25.85-40.91-2.61-16.4 1.5-35.66 14.66-57.82 9.9-16.66 14.14-29.57 15.22-40.47 1.1-10.9-.98-19.77-3.64-28.3s-5.88-16.68-7.18-26.3c-1.3-9.6-.67-20.65 4.42-34.92Z" fill="black" fill-opacity="0.2" stroke="black"/></g></g>
<g data-p="body"><path d="M432.5 556.5v69.45l.4.07c120.31 22.8 211.36 128.92 211.6 256.48h-520c.24-127.56 91.29-233.7 211.6-256.48l.4-.07V556.5z" fill="#f1c3a5" stroke="black"/><g data-p="neck"><path d="M336 556h97v37s-30.58 9.4-49 9.5c-19.59.1-48-9.5-48-9.5z" fill="black" fill-opacity="0.2"/></g><path d="M645 883H124c0-114.39 72.89-211.66 174.5-247.39 12.12-4.26 24.64-39.68 37.5-42.11 15.71 46.5 31.43 56.5 48 67 16.57-10.5 33.29-20.5 49-67 12.86 2.43 25.38 37.85 37.5 42.11C572.11 671.34 645 768.61 645 883Z" fill="#CBECF7" stroke="black"/><path d="M336.5 715 302 652l34.5 52.5L379 670zm94 0 34.5-63-34.5 52.5L389 670z" fill="black" fill-opacity="0.2"/><path d="M645 883H124a262.1 262.1 0 0 1 163-243.03C308 670 350.03 779 384.5 779S468 670 482 639.97c95.57 38.82 163 133 163 243.03Z" fill="#25557c" stroke="black"/></g>
<g data-p="head">
<g data-p="skull"><path d="M191.5 452.5c-20-77.5 33.5-50 33.5-50C189.18 286.68 217 140 384 140s194.82 146.68 159 262.5c0 0 53.5-27.5 33.5 50-11.1 43-51 43-51 43C519.57 545.9 434 591 384 591s-135.57-45.1-141.5-95.5c0 0-39.9 0-51-43Z" fill="#f1c3a5" stroke="black"/><path d="M202.22 410c19.81-10.14 38.7 54.5 30 69-16.5 8.5-55-56.21-30-69m363.96 0c-19.82-10.14-38.7 54.5-30 69 16.5 8.5 55-56.21 30-69" fill="black" fill-opacity="0.2"/></g>
<g data-p="nose"><path d="M384 469.5c-7.81 0-18-7.5-16-9.5 2-3 8.19 3 16 3s14-6 16-3c1.81 2.17-8.19 9.5-16 9.5" fill="black" fill-opacity="0.2"/></g>
<g data-p="face">
<g data-p="chin"><path d="M363 533c6.08 6.96 16.76 6.57 25 4.36 3.88-1.04 7.8-1.87 10-5.36l-18 1.99z" fill="black" fill-opacity="0.2"/></g><g data-p="smile"><path d="M326 504c5.6 6.77 14.7 8.63 23 10.2 6.89 1.3 14.02.8 21 .8 16.38 0 33.36-1.3 49-6.7 8.06-2.78 19.39-6.74 24-14.3-4.88 1.4-9.12 4.31-14 5.7-14.38 4.1-29.32 4.07-44 5.47-12.54 1.2-25.36 4.61-38 3.74-7.36-.5-13.98-3-21-4.91" fill="#3F2626" fill-opacity="0.5"/></g>
<g data-p="mouthG"><path data-p="mouth" fill="#611519" stroke="#611519" stroke-width="3" stroke-linejoin="round"/><g clip-path="url(#mouthC)"><ellipse data-p="tongue" cx="384" fill="#E0564B"/><path data-p="teeth" fill="none" stroke="#F6F1E4"/></g></g>
<g data-p="eyes"><path d="M318.5 380.68c29 10 25.5 40 25.5 40s-8 21-52.5 11c-27.15-6.1-26.5-41-26.5-41s24.5-20 53.5-10" fill="#F6F1E4"/><g clip-path="url(#eyeL)"><g data-p="irisL"><circle cx="314" cy="407.677" r="27" fill="#4B2422"/></g></g><path d="m266.5 375.18 13.5 3s20.5-16 50 3.5c16.64 11 14 32.5 14 32.5s-5.25-29-43.5-29-30.5 28-30.5 28-3.18-5.55-4.25-9.75L263 392.68l-10-7.5h18.5z" fill="#4B2422"/><path d="M448.65 380.68c-29 10-25.5 40-25.5 40s8 21 52.5 11c27.16-6.1 26.5-41 26.5-41s-24.5-20-53.5-10" fill="#F6F1E4"/><g clip-path="url(#eyeR)"><g data-p="irisR"><circle cx="27" cy="27" r="27" transform="matrix(-1 0 0 1 480.15 380.68)" fill="#4B2422"/></g></g><path d="m500.65 375.18-13.5 3s-20.5-16-50 3.5c-16.64 11-14 32.5-14 32.5s5.25-29 43.5-29 30.5 28 30.5 28 3.18-5.55 4.25-9.75l2.75-10.75 10-7.5h-18.5z" fill="#4B2422"/></g>
<g data-p="shut"><path d="m274.5 400.75-4.25 11c27.75 0 40.74 15.54 64.25 0C351.14 400.75 349 390 349 390s-2.75 16.93-41 16.93c-22.71 0-28-19-47-10zm218.59 0 4.23 11c-27.75 0-40.74 15.54-64.25 0-16.64-11-14.5-21.75-14.5-21.75s2.75 16.93 41 16.93c22.71 0 28-19 47-10z" fill="#4B2422"/></g><g data-p="bow"><path d="m274.5 407.9-4.25-11c27.75 0 40.74-15.53 64.25 0 16.64 11 14.5 21.76 14.5 21.76s-2.75-16.93-41-16.93c-22.71 0-28 19-47 10zm218.59 0 4.23-11c-27.75 0-40.74-15.53-64.25 0-16.64 11-14.5 21.76-14.5 21.76s2.75-16.93 41-16.93c22.71 0 28 19 47 10z" fill="#4B2422"/></g>
<g data-p="brows"><g data-p="b_happy"><g fill="#2c1b18"><path d="M306.31 309.47c13.66-6.82 33.57 3.22 37.71-10.7 4.15-13.94-33.5-13.42-48.54-4.65-12.92 7.53-27.43 28.7-24.22 29.66 3.22.95 21.82-7.7 35.05-14.3m156.46 0c-13.66-6.83-33.56 3.21-37.7-10.7-4.15-13.95 33.49-13.43 48.53-4.66 12.92 7.53 27.44 28.7 24.22 29.66-3.2.95-21.82-7.7-35.05-14.3"/><path d="M306.31 309.47c13.66-6.82 33.57 3.22 37.71-10.7 4.15-13.94-33.5-13.42-48.54-4.65-12.92 7.53-27.43 28.7-24.22 29.66 3.22.95 21.82-7.7 35.05-14.3Zm156.46 0c-13.66-6.82-33.56 3.22-37.7-10.7-4.15-13.94 33.49-13.42 48.53-4.65 12.92 7.53 27.44 28.7 24.22 29.66-3.2.95-21.82-7.7-35.05-14.3Z" stroke="black"/></g></g><g data-p="b_neutral"><g fill="#2c1b18"><path d="M305.33 338.35c14.64-4.35 32.5 9 39-4s-30.66-19.03-47-13c-14.03 5.17-32 23.5-29 25s22.83-3.8 37-8m158.43 0c-14.64-4.35-32.5 9-39-4s30.65-19.03 47-13c14.02 5.17 32 23.5 29 25s-22.83-3.8-37-8"/><path d="M305.33 338.35c14.64-4.35 32.5 9 39-4s-30.66-19.03-47-13c-14.03 5.17-32 23.5-29 25s22.83-3.8 37-8Zm158.43 0c-14.64-4.35-32.5 9-39-4s30.65-19.03 47-13c14.02 5.17 32 23.5 29 25s-22.83-3.8-37-8Z" stroke="black"/></g></g><g data-p="b_raised"><g fill="#2c1b18"><path d="M304.39 358.06c15.17-1.74 30.44 14.5 39.1 2.83s-26.89-24.06-44.03-20.97c-14.7 2.66-35.6 17.59-32.9 19.59s23.14.22 37.83-1.45m160.76-20.2c-15.26-.4-29.06 17.1-38.7 6.22s24.68-26.32 42.03-24.72c14.89 1.36 36.99 14.41 34.48 16.64-2.5 2.22-23.03 2.24-37.8 1.85"/><path d="M304.39 358.06c15.17-1.74 30.44 14.5 39.1 2.83s-26.89-24.06-44.03-20.97c-14.7 2.66-35.6 17.59-32.9 19.59s23.14.22 37.83-1.45Zm160.76-20.2c-15.26-.4-29.06 17.1-38.7 6.22s24.68-26.32 42.03-24.72c14.89 1.36 36.99 14.41 34.48 16.64-2.5 2.22-23.03 2.24-37.8 1.85Z" stroke="black"/></g></g><g data-p="b_sad"><g fill="#2c1b18"><path d="M302.87 328.48c14.96-3.04 24.47-23.2 36.31-14.78s-18.13 31.2-35.4 33.54c-14.8 2.02-39.28-5.72-37.33-8.45 1.94-2.74 21.93-7.37 36.42-10.3m163.35 0c-14.97-3.05-24.48-23.2-36.32-14.79s18.14 31.2 35.4 33.54c14.81 2.02 39.28-5.72 37.34-8.45-1.94-2.74-21.94-7.37-36.43-10.3"/><path d="M302.87 328.48c14.96-3.04 24.47-23.2 36.31-14.78s-18.13 31.2-35.4 33.54c-14.8 2.02-39.28-5.72-37.33-8.45 1.94-2.74 21.93-7.37 36.42-10.3Zm163.35 0c-14.97-3.04-24.48-23.2-36.32-14.78s18.14 31.2 35.4 33.54c14.81 2.02 39.28-5.72 37.34-8.45-1.94-2.74-21.94-7.37-36.43-10.3Z" stroke="black"/></g></g></g>
</g>
<g data-p="hair"><path d="m543.5 402.5 13-5.5s28.48-120.79 13-178c-8.35-30.85-74-47.5-74-47.5s0-81.41-152-47c-105.94 23.98-164.98 107.13-146.5 205 5.57 29.49 13.47 40.2 19 69.5l8.5 3L249 297s70.6-1.43 112-15 100-54.5 100-54.5 39.82 28.78 56.5 54.5c26.2 40.39 26 120.5 26 120.5Z" fill="#2c1b18" stroke="black"/></g>
</g>`;

// Small gestures played now and then so that waiting never looks frozen. p goes from 0 to 1.
const GESTURES = {
  glance: [1500, (p, d) => ({ gx: 7 * d, x: 9 * d })],
  tilt: [2200, (p, d) => ({ z: 4 * d })],
  smile: [1500, () => ({ bow: 1, y: -2 })],
  brows: [900, () => ({ brow: 9, y: -3 })],
  settle: [1900, p => ({ lift: 9 * Math.sin(p * Math.PI), y: -4 })],
  nod: [1100, p => ({ y: 11 * Math.sin(p * Math.PI * 2) ** 2 })],
};
const CHOICES = {
  idle: ['glance', 'glance', 'tilt', 'smile', 'brows', 'settle'],
  listening: ['nod', 'nod', 'tilt', 'brows'],
  thinking: ['glance', 'tilt'],
  speaking: ['brows', 'nod', 'tilt'],
};

export class Avatar {
  constructor(svg) {
    svg.setAttribute('viewBox', '30 95 708 672');
    svg.setAttribute('preserveAspectRatio', 'xMidYMax meet');  // shoulders always touch the bottom edge
    svg.innerHTML = ART;
    this.p = {};
    svg.querySelectorAll('[data-p]').forEach(el => { this.p[el.dataset.p] = el; });
    this.mode = 'idle';
    this.mood = 'friendly';
    this.mouth = [0, 0];                // target: opening, roundness (0-1)
    this.now = { x: 0, y: 0, z: 0, gx: 0, gy: 0, open: 0, round: 0, brow: 0, lift: 0, bow: 0, lid: 1, sway: 0 };
    this.swayV = 0;
    this.nextBlink = 1500;
    this.blinkAt = -1000;
    this.gesture = null;
    this.nextGesture = performance.now() + 2500;
    this.browShape = '';
    this.calm = matchMedia('(prefers-reduced-motion: reduce)').matches ? 0.15 : 1;
    this.last = performance.now();
    const tick = t => { this.update(t, clamp(t - this.last, 0, 50) / 1000); this.last = t; requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }

  setMode(mode) {
    if (mode === this.mode) return;
    const spoke = this.mode === 'speaking';
    this.mode = mode;
    this.blinkAt = performance.now();           // a blink hides the change of expression
    this.gesture = null;
    this.nextGesture = this.blinkAt + 1800;
    if (spoke && mode === 'listening' && this.mood !== 'concerned') this.play('smile');
  }

  setMouth(open, round) { this.mouth = [open, round]; }
  setMood(mood) { this.mood = mood || 'friendly'; }

  play(name) {
    const now = performance.now();
    this.gesture = { name, start: now, side: Math.random() < 0.5 ? -1 : 1 };
    this.nextGesture = now + GESTURES[name][0] + 1600 + Math.random() * 3200;
  }

  update(t, dt) {
    const s = t / 1000, n = this.now, m = this.calm, mode = this.mode;
    const thinking = mode === 'thinking', listening = mode === 'listening', talking = mode === 'speaking';
    const k = rate => 1 - Math.exp(-rate * dt);
    if (t > this.nextGesture) { const list = CHOICES[mode] || CHOICES.idle; this.play(list[Math.floor(Math.random() * list.length)]); }
    let g = {};
    if (this.gesture) {
      const [length, pose] = GESTURES[this.gesture.name], at = (t - this.gesture.start) / length;
      if (at >= 1) this.gesture = null; else g = pose(clamp(at, 0, 1), this.gesture.side);
    }
    const energy = talking ? this.mouth[0] : 0, before = n.z;
    const to = {
      x: wave(s, 9) * 3 + (listening ? 3 : 0) + (thinking ? 9 : 0) + (talking ? wave(s, 2.7) * 6 : 0) + (g.x || 0),
      y: (listening ? 1 : 0) - (thinking ? 6 : 0) + (talking ? wave(s, 1.7) * 2 + energy * 4 : 0) + (g.y || 0),
      z: wave(s, 7) * 1.1 + (listening ? 3 : 0) - (thinking ? 4 : 0) + (talking ? wave(s, 3.3) * 2.2 : 0) + (g.z || 0),
      brow: (listening ? 4 : 0) + energy * 6 + (g.brow || 0),
    };
    for (const key of ['x', 'y', 'z']) n[key] = lerp(n[key], to[key] * m, k(6));
    n.brow = lerp(n.brow, to.brow, k(8));
    n.lift = lerp(n.lift, (g.lift || 0) * m, k(8));
    n.gx = lerp(n.gx, (thinking ? 6 : 0) + (g.gx || 0), k(16));
    n.gy = lerp(n.gy, thinking ? -7 : 0, k(16));
    n.open = lerp(n.open, this.mouth[0], k(28)); n.round = lerp(n.round, this.mouth[1], k(18));
    n.bow = g.bow && !talking ? 1 : 0;
    // The long hair follows the head on a damped spring.
    this.swayV += ((n.z - before) * -90 - n.sway * 60 - this.swayV * 7) * dt;
    n.sway = clamp(n.sway + this.swayV * dt, -3, 3);
    if (t > this.nextBlink) { this.blinkAt = t; this.nextBlink = t + (Math.random() < 0.15 ? 300 : 2200 + Math.random() * 3200); }
    const b = (t - this.blinkAt) / 200;
    n.lid = b >= 0 && b < 1 ? Math.abs(b * 2 - 1) : 1;
    this.draw(s);
  }

  draw(s) {
    const p = this.p, n = this.now, breath = wave(s, 4) * this.calm;
    const move = (el, x, y, extra = '') => el.setAttribute('transform', `translate(${x.toFixed(2)} ${y.toFixed(2)}) ${extra}`);
    const show = (el, on) => el.setAttribute('visibility', on ? 'visible' : 'hidden');
    const hx = n.x * 0.35, hy = -breath * 2 + n.y * 0.5 - n.lift * 0.35, turn = a => `rotate(${a.toFixed(3)} 384 590)`;
    move(p.rear, hx, hy, `${turn(n.z)} translate(${(-n.x * 0.25).toFixed(2)} 0) rotate(${n.sway.toFixed(3)} 384 340)`);
    move(p.body, hx * 0.35, -breath * 2.2 - n.lift, `rotate(${(n.z * 0.12).toFixed(3)} 384 760)`);
    move(p.neck, hx * 0.65, hy + breath * 2.2 + n.lift, turn(n.z * 0.5));
    move(p.head, hx, hy, turn(n.z));
    move(p.skull, -n.x * 0.2, -n.y * 0.2);
    move(p.nose, n.x * 1.25, n.y * 1.1);
    move(p.face, n.x, n.y);
    move(p.hair, n.x * 0.25, n.y * 0.2);
    move(p.irisL, n.gx, n.gy); move(p.irisR, n.gx, n.gy);

    const closed = n.lid < 0.3;
    show(p.bow, n.bow); show(p.shut, !n.bow && closed); show(p.eyes, !n.bow && !closed);
    move(p.eyes, 0, 410 * (1 - n.lid), `scale(1 ${n.lid.toFixed(3)})`);
    const shape = this.mode === 'thinking' ? 'raised' : this.mood === 'concerned' && this.mode === 'speaking' ? 'sad' : this.mood === 'explaining' && this.mode === 'speaking' ? 'neutral' : 'happy';
    if (shape !== this.browShape) {
      this.browShape = shape;
      for (const name of ['happy', 'neutral', 'raised', 'sad']) show(p['b_' + name], name === shape);
    }
    move(p.brows, 0, -n.brow);

    const o = clamp(n.open, 0, 1), seen = clamp((o - 0.03) / 0.09, 0, 1);
    const w = lerp(30, 47, o) * (1 - 0.45 * n.round * Math.min(1, o * 2)), y = 505 - 15 * o, h = 6 + 46 * o, l = 384 - w, r = 384 + w;
    const top = `Q384 ${y - 5 * o} ${r} ${y}`;
    const d = `M${l} ${y}${top}C${r + 1} ${y + h * 0.55} ${384 + w * 0.62} ${y + h} 384 ${y + h}C${384 - w * 0.62} ${y + h} ${l - 1} ${y + h * 0.55} ${l} ${y}Z`;
    p.mouth.setAttribute('d', d); p.mouthClip.setAttribute('d', d);
    p.mouthG.setAttribute('opacity', seen); p.smile.setAttribute('opacity', 1 - seen);
    p.tongue.setAttribute('cy', y + h + 2); p.tongue.setAttribute('rx', w * 0.62); p.tongue.setAttribute('ry', 4 + 15 * o);
    p.teeth.setAttribute('d', `M${l} ${y}${top}`); p.teeth.setAttribute('stroke-width', 26 * o);
    move(p.chin, 0, Math.max(0, o * 46 - 28));
  }
}
