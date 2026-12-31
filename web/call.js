import { Avatar } from '/static/avatar.js';

const $ = id => document.getElementById(id);
const body = document.body;
const avatar = new Avatar($('avatar'));
// The few words on screen follow the language of the call.
const WORDS = {
  fr: { editing: 'Corrigez votre question', muted: 'Micro coupé', mute: 'Couper le micro', unmute: 'Réactiver le micro', edit: 'Corriger ma question', send: 'Envoyer',
    idle: 'Appel terminé', connecting: 'Connexion…', listening: 'Je vous écoute', hearing: 'Je vous écoute', transcribing: 'Un instant…', thinking: 'Je cherche…', speaking: 'MaintiDoc',
    hangup: 'Raccrocher', redial: 'Rappeler', tap: 'Touchez l’écran pour commencer', lost: 'La connexion a été interrompue.', advice: 'Ne remplace pas un médecin',
    mic: 'Autorisez le micro, puis rappelez.', telegram: 'Telegram bloque le micro ici.', browser: 'Continuer dans le navigateur' },
  en: { editing: 'Correct your question', muted: 'Microphone off', mute: 'Mute', unmute: 'Unmute', edit: 'Correct my question', send: 'Send',
    idle: 'Call ended', connecting: 'Connecting…', listening: 'Listening', hearing: 'Listening', transcribing: 'One moment…', thinking: 'Searching…', speaking: 'MaintiDoc',
    hangup: 'Hang up', redial: 'Call again', tap: 'Tap the screen to start', lost: 'The connection was lost.', advice: 'Does not replace a doctor',
    mic: 'Allow the microphone, then call again.', telegram: 'Telegram blocks the microphone here.', browser: 'Continue in the browser' },
  ar: { editing: 'صحّح سؤالك', muted: 'الميكروفون مغلق', mute: 'كتم الميكروفون', unmute: 'تشغيل الميكروفون', edit: 'تصحيح سؤالي', send: 'إرسال',
    idle: 'انتهت المكالمة', connecting: 'جارٍ الاتصال…', listening: 'أنا أستمع', hearing: 'أنا أستمع', transcribing: 'لحظة…', thinking: 'أبحث…', speaking: 'MaintiDoc',
    hangup: 'إنهاء المكالمة', redial: 'اتصل مجددا', tap: 'المس الشاشة للبدء', lost: 'انقطع الاتصال.', advice: 'لا يغني عن الطبيب',
    mic: 'اسمح باستخدام الميكروفون ثم اتصل مجددا.', telegram: 'تيليغرام يمنع الميكروفون هنا.', browser: 'المتابعة في المتصفح' },
};
let words = WORDS[localStorage.getItem('lastLanguage')] || WORDS.fr;
const START_FRAMES = 4, END_FRAMES = 26, MIN_FRAMES = 9, MAX_FRAMES = 900, PRE_ROLL = 10;  // 32 ms each

let call = null;

// Inside Telegram, the address carries a signed identity; a pass does the same in a normal browser.
const opened = new URLSearchParams(location.hash.slice(1));
let identity = opened.get('tgWebAppData') ? { telegram: opened.get('tgWebAppData') } : opened.get('pass') ? { pass: opened.get('pass') } : {};
let telegram = null;
if (identity.telegram) {
  const script = document.createElement('script');
  script.src = 'https://telegram.org/js/telegram-web-app.js';
  script.onload = () => {
    telegram = window.Telegram.WebApp;
    telegram.ready(); telegram.expand();
    if (telegram.isVersionAtLeast('6.9')) { telegram.setHeaderColor('#dcebea'); telegram.setBackgroundColor('#ffffff'); }
    if (telegram.isVersionAtLeast('7.7')) telegram.disableVerticalSwipes();   // scrolling must not close a call
  };
  document.head.append(script);
} else if (identity.pass) history.replaceState(null, '', location.pathname);  // keep it out of the browser history

function setState(value) {
  body.dataset.state = value;
  $('status').textContent = (value === 'listening' && call?.muted ? words.muted : words[value]) || '';
  avatar.setMode({ hearing: 'listening', editing: 'listening', transcribing: 'thinking' }[value] || value);
}

function say(text) {
  $('caption').textContent = text;
  $('caption').scrollTop = 0;
}

function setLanguage(language) {
  words = WORDS[language] || words;
  localStorage.setItem('lastLanguage', language);
  labels();
}

function labels() {
  const name = call ? words.hangup : words.redial;
  $('phone').title = name; $('phone').setAttribute('aria-label', name);
  $('advice').textContent = words.advice;
  $('browser').textContent = words.browser;
  $('send').textContent = words.send;
  const muted = Boolean(call?.muted);
  $('mute').setAttribute('aria-pressed', String(muted));
  body.dataset.muted = muted;
  for (const [id, text] of [['mute', muted ? words.unmute : words.mute], ['edit', words.edit], ['heard', words.edit]]) $(id).title = text;
  for (const id of ['mute', 'edit']) $(id).setAttribute('aria-label', $(id).title);
}

function showSource(claims) {
  const source = claims[0]?.sources[0];
  $('source').hidden = !source;
  if (!source) return;
  $('source').href = source.url;
  $('source').textContent = `OMS / WHO · ${source.title}`;
}

function showHeard(text) {
  $('heard').textContent = text;
  $('heard').hidden = !text;
  $('edit').disabled = !text;
}

const glow = level => document.documentElement.style.setProperty('--level', Math.min(1, level).toFixed(2));

class Session {
  constructor() {
    this.queue = []; this.playing = null; this.server = 'connecting';
    this.muted = false; this.editing = false; this.stale = false;
    this.floor = 0.004; this.frames = []; this.pre = []; this.loud = 0; this.quiet = 0; this.talking = false;
  }

  async start() {
    this.audio = new AudioContext();
    this.audio.resume();                      // not awaited: it stays pending until a tap where autoplay is blocked
    try {
      this.mic = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
      await this.audio.audioWorklet.addModule('/static/mic-worklet.js');
      if (call !== this) return this.release();
      const tap = new AudioWorkletNode(this.audio, 'mic-tap', { numberOfOutputs: 0 });
      tap.port.onmessage = event => this.listen(event.data);
      this.audio.createMediaStreamSource(this.mic).connect(tap);
    } catch {
      if (call !== this) return this.release();
      this.mic?.getTracks().forEach(track => track.stop());
      this.mic = null;
      if (!identity.telegram) return endCall(words.mic);
    }
    if (this.mic) await this.unlock();
    if (call !== this) return this.release();
    this.socket = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws?last=${localStorage.getItem('lastLanguage') || ''}`);
    this.socket.binaryType = 'arraybuffer';
    this.socket.onopen = () => { if (identity.telegram || identity.pass) this.send({ type: 'sign_in', ...identity }); };
    this.socket.onmessage = event => { if (call === this) this.handle(JSON.parse(event.data)); };
    this.socket.onclose = () => { if (call === this) endCall(this.reason || words.lost); };
    this.began = Date.now();
    this.timer = setInterval(() => {
      const s = Math.floor((Date.now() - this.began) / 1000);
      $('clock').textContent = `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
    }, 500);
  }

  // The call starts by itself. Where the browser refuses sound without a touch, one tap anywhere is enough.
  async unlock() {
    const running = () => this.audio.state === 'running';
    for (let i = 0; i < 10 && !running(); i++) await new Promise(done => setTimeout(done, 50));
    if (running() || call !== this) return;
    say(words.tap);
    await new Promise(done => {
      const wake = () => this.audio.resume().catch(() => {});
      document.addEventListener('pointerup', wake);
      this.audio.onstatechange = () => { if (running() || this.audio.state === 'closed') { document.removeEventListener('pointerup', wake); done(); } };
    });
    say('');
  }

  send(data) { if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(data instanceof ArrayBuffer ? data : JSON.stringify(data)); }

  handle(event) {
    // The answer to the uncorrected question may still be arriving, until the service confirms.
    if (this.stale) { if (event.value === 'editing') this.stale = false; return; }
    if (event.type === 'state') { this.server = event.value; this.refresh(); }
    else if (event.type === 'ready') { if (!this.mic) this.offerBrowser(event.pass); }
    else if (event.type === 'heard') { setLanguage(event.language); $('source').hidden = true; showHeard(event.text); say(''); }
    else if (event.type === 'answer') { avatar.setMood(event.mood); showSource(event.claims); }
    else if (event.type === 'audio') { this.queue.push(event); this.play(); }
    else if (event.type === 'error') say(event.text);
    else if (event.type === 'unavailable') { this.reason = event.text; }
  }

  // Some phones do not give the microphone to pages inside Telegram. The line is freed for the browser.
  offerBrowser(pass) {
    endCall(words.telegram);
    const url = `${location.origin}/#pass=${pass}`;
    $('browser').hidden = false;
    $('browser').onclick = () => { if (telegram) telegram.openLink(url); else window.open(url, '_blank', 'noopener'); };
  }

  refresh() {
    setState(this.editing ? 'editing' : this.talking ? 'hearing' : this.playing ? 'speaking' : this.server);
  }

  async play() {
    if (this.playing || !this.queue.length) return;
    const clip = this.queue.shift();
    this.playing = { clip };
    const bytes = Uint8Array.from(atob(clip.wav), c => c.charCodeAt(0));
    const buffer = await this.audio.decodeAudioData(bytes.buffer);
    if (call !== this || !this.playing) return;
    const node = new AudioBufferSourceNode(this.audio, { buffer });
    node.connect(this.audio.destination);
    const begin = this.audio.currentTime;
    this.playing = { clip, node };
    say(clip.text);
    node.onended = () => { if (this.playing?.node === node) { this.stopVoice(false); this.play(); } };
    node.start();
    this.refresh();
    const sync = () => {
      if (this.playing?.node !== node) return;
      const at = (this.audio.currentTime - begin) / clip.step, i = Math.floor(at), mix = at - i;
      const a = clip.cues[i] || [0, 0], b = clip.cues[i + 1] || [0, 0];
      const open = a[0] + (b[0] - a[0]) * mix;
      avatar.setMouth(open, a[1] + (b[1] - a[1]) * mix); glow(open);
      requestAnimationFrame(sync);
    };
    sync();
  }

  stopVoice(clear = true) {
    const node = this.playing?.node;
    this.playing = null;
    if (clear) this.queue = [];
    try { node?.stop(); } catch { /* already ended */ }
    avatar.setMouth(0, 0); glow(0);
    if (call === this) this.refresh();
  }

  // Local endpointing: only complete utterances leave the page.
  listen(block) {
    const level = Math.sqrt(block.reduce((sum, v) => sum + v * v, 0) / block.length);
    const waiting = this.muted || this.editing || this.server !== 'listening';     // an answer is being prepared
    if (waiting) { this.resetSpeech(); return; }
    const threshold = Math.max(0.010, this.floor * 3.2) * (this.playing ? 2 : 1);
    const loud = level > threshold;
    if (!this.talking) {
      if (!loud) this.floor = this.floor * 0.97 + level * 0.03;
      this.pre.push(block); if (this.pre.length > PRE_ROLL) this.pre.shift();
      this.loud = loud ? this.loud + 1 : 0;
      if (this.loud >= START_FRAMES * (this.playing ? 2 : 1)) {
        this.talking = true; this.quiet = 0; this.voiced = this.loud; this.frames = this.pre; this.pre = [];
        this.stopVoice();                            // the caller interrupts the assistant
      }
      return;
    }
    this.frames.push(block); glow(level * 8);
    if (level > threshold * 0.6) { this.quiet = 0; this.voiced++; } else this.quiet++;
    if (this.quiet >= END_FRAMES || this.frames.length >= MAX_FRAMES) {
      const frames = this.frames, voiced = this.voiced;
      this.resetSpeech();
      if (voiced >= MIN_FRAMES) this.sendSpeech(frames); else this.refresh();
    }
  }

  toggleMute() {
    this.muted = !this.muted;
    this.mic?.getAudioTracks().forEach(track => { track.enabled = !this.muted; });   // nothing is captured while muted
    this.resetSpeech(); labels(); this.refresh();
  }

  // Correct what was understood: the current answer is dropped and waits for the new text.
  edit() {
    if (this.editing || !$('heard').textContent) return;
    this.editing = true; this.stale = true;
    this.resetSpeech(); this.stopVoice();
    this.send({ type: 'edit' });
    $('text').value = $('heard').textContent;
    $('editor').hidden = false; $('edit').disabled = true; $('source').hidden = true;
    $('text').focus(); $('text').setSelectionRange($('text').value.length, $('text').value.length);
  }

  sendEdit() {
    const text = $('text').value.trim();
    this.editing = false; $('editor').hidden = true;
    showHeard(text); say('');
    this.server = text ? 'thinking' : 'listening';
    this.send(text ? { type: 'text', text } : { type: 'resume' });
    this.refresh();
  }

  resetSpeech() { if (this.talking) glow(0); this.talking = false; this.frames = []; this.pre = []; this.loud = 0; this.quiet = 0; }

  async sendSpeech(frames) {
    this.server = 'transcribing'; this.refresh();
    const length = frames.reduce((n, f) => n + f.length, 0), rate = this.audio.sampleRate;
    const context = new OfflineAudioContext(1, Math.ceil(length * 16000 / rate), 16000);
    const buffer = context.createBuffer(1, length, rate);
    let at = 0;
    for (const frame of frames) { buffer.copyToChannel(frame, 0, at); at += frame.length; }
    const node = new AudioBufferSourceNode(context, { buffer });
    node.connect(context.destination); node.start();
    const samples = (await context.startRendering()).getChannelData(0);
    const pcm = new DataView(new ArrayBuffer(samples.length * 2));
    samples.forEach((v, i) => pcm.setInt16(i * 2, Math.max(-1, Math.min(1, v)) * 32767, true));
    this.send(pcm.buffer);
  }

  release() {
    clearInterval(this.timer);
    this.stopVoice();
    this.mic?.getTracks().forEach(track => track.stop());
    if (this.socket) { this.socket.onclose = null; this.socket.close(); }
    if (this.audio && this.audio.state !== 'closed') this.audio.close();
  }
}

function startCall() {
  say(''); showHeard(''); $('editor').hidden = true; $('source').hidden = true; $('browser').hidden = true; $('clock').textContent = '';
  body.dataset.view = 'call';
  call = new Session();
  setState('connecting'); labels();
  call.start();
}

function endCall(notice = '') {
  const ended = call;
  call = null;
  ended?.release();
  body.dataset.view = 'ended'; $('source').hidden = true; $('editor').hidden = true; showHeard('');
  setState('idle'); labels(); say(notice); glow(0);
}

$('phone').onclick = () => {
  if (!call) return startCall();
  endCall();
  telegram?.close();                            // back to the chat
};
$('mute').onclick = () => call?.toggleMute();
$('edit').onclick = $('heard').onclick = () => call?.edit();
$('editor').onsubmit = event => { event.preventDefault(); call?.sendEdit(); };
$('text').onkeydown = event => { if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); call?.sendEdit(); } };
$('source').onclick = event => { if (telegram) { event.preventDefault(); telegram.openLink($('source').href); } };
window.addEventListener('pagehide', () => { if (call) endCall(); });
startCall();
