"""Hands-free mode: say "Agent" and KPS Agent starts listening.

Uses the browser's own speech recognition (Chrome / Edge / Android; recent Safari) running in the
page itself. When it hears the wake word it puts your request into the chat box and sends it.
Works only while the KPS Agent page is open (screen on), like any website.
"""
import json

import streamlit.components.v1 as components

_PARENT_SCRIPT = r"""
(function () {
  const W = window, D = document, st = W.__kpsHF;
  const S = W.SpeechRecognition || W.webkitSpeechRecognition;
  const badge = D.createElement('div');
  badge.id = 'kps-hf-badge';
  badge.style.cssText = 'position:fixed;left:12px;bottom:14px;z-index:1001;padding:7px 13px;border-radius:999px;' +
    'font:600 13px "Segoe UI",Arial,sans-serif;color:#fff;box-shadow:0 2px 10px rgba(0,0,0,.4);cursor:pointer;' +
    'max-width:75vw;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:none';
  D.body.appendChild(badge);
  const IDLE = '👂 Say "Agent"… or tap to talk';
  function setBadge(text, bg) { badge.textContent = text; badge.style.background = bg; badge.style.display = 'block'; }
  if (!S) { st.unsupported = true; st.start = () => setBadge('Hands-free needs Chrome or Edge', '#7a2a2a'); st.stop = () => badge.style.display = 'none'; return; }

  const rec = new S();
  rec.lang = 'en-IN'; rec.continuous = true; rec.interimResults = true;
  // capture = we are recording a request; it ends after SILENCE ms of no speech (so long sentences work)
  const SILENCE = 2500, FIRST_WORDS = 9000, MAX_TALK = 45000;
  let armed = false, armTimer = null, running = false, buffer = '', lastFinal = '', maxTimer = null;

  function beep() {
    try { const a = new (W.AudioContext || W.webkitAudioContext)(), o = a.createOscillator(), g = a.createGain();
          o.frequency.value = 880; g.gain.value = 0.08; o.connect(g); g.connect(a.destination); o.start(); o.stop(a.currentTime + 0.15);
    } catch (e) {}
  }
  function speaking() { return [...D.querySelectorAll('audio')].some(a => !a.paused && !a.ended); }
  function appBusy() {
    const ta = D.querySelector('[data-testid="stChatInputTextArea"]');
    const running = D.querySelector('[data-testid="stStatusWidget"]');   // "Running..." indicator
    return !ta || ta.disabled || (running && /running|stop/i.test(running.innerText || ''));
  }
  function send(text, tries = 0) {
    // If KPS Agent is still answering the last request, wait (up to ~30 s) instead of losing the words.
    if (appBusy() && tries < 60) {
      setBadge('⏳ waiting… ' + text, '#2f8f8a');
      setTimeout(() => send(text, tries + 1), 500);
      return;
    }
    const ta = D.querySelector('[data-testid="stChatInputTextArea"]');
    if (!ta) { setBadge('Open the Assistant tab to use voice', '#7a2a2a'); return; }
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(ta, text);
    ta.dispatchEvent(new Event('input', { bubbles: true }));
    setTimeout(() => { const b = D.querySelector('[data-testid="stChatInputSubmitButton"]'); if (b) b.click(); }, 250);
    setBadge('⏳ ' + text, '#2f8f8a');
    setTimeout(() => { if (st.on && !armed) setBadge(IDLE, '#1f5d6e'); }, 6000);
  }
  function stopSpeaking() { D.querySelectorAll('audio').forEach(a => { try { a.pause(); } catch (e) {} }); }
  st.state = () => ({armed, buffer, lastFinal, running});  // testing
  st.simulate = (texts, isFinal = true) => rec.onresult({resultIndex: 0, results: texts.map(t => Object.assign([{transcript: t}], {isFinal}))});  // testing
  st.send = send;  // also used for testing

  const WAKE = /\b(?:hey |hi |ok |okay )?(?:k\.? ?p\.? ?s\.? )?agent\b[\s,.!?:-]*/i;

  function newPart(text) {
    // Android Chrome repeats earlier words in each final result; keep only the new words
    const t = text.trim();
    if (lastFinal && t.toLowerCase().startsWith(lastFinal.toLowerCase())) {
      const delta = t.slice(lastFinal.length).trim(); lastFinal = t; return delta;
    }
    lastFinal = t; return t;
  }
  function freshSession() {
    // Android Chrome keeps repeating earlier words in later results; a new session forgets them.
    lastFinal = '';
    try { rec.abort(); } catch (e) {}   // onend restarts listening automatically
  }
  function finishCapture() {
    clearTimeout(armTimer); clearTimeout(maxTimer);
    const text = buffer.trim(); armed = false; buffer = '';
    if (text) send(text); else if (st.on) setBadge(IDLE, '#1f5d6e');
    freshSession();
  }
  function waitForSilence(ms) { clearTimeout(armTimer); armTimer = setTimeout(finishCapture, ms); }
  function startCapture(initial) {
    armed = true; buffer = initial || ''; clearTimeout(maxTimer);
    maxTimer = setTimeout(finishCapture, MAX_TALK);
    if (!buffer) beep();
    setBadge('🎙️ Listening… ' + (buffer || 'say your request (I wait until you stop)'), '#c8663a');
    waitForSilence(buffer ? SILENCE : FIRST_WORDS);
  }

  rec.onresult = (e) => {
    if (!st.on) return;
    let finals = '', interim = '';
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const r = e.results[i];
      if (r.isFinal) finals += ' ' + newPart(r[0].transcript); else interim += ' ' + r[0].transcript;
    }
    finals = finals.trim(); interim = interim.trim();
    if (speaking() && !armed) {
      // KPS Agent is talking: ignore its own voice, but "Agent" from the person interrupts it.
      if (!WAKE.test(finals + ' ' + interim)) return;
      stopSpeaking();
    }
    if (armed) {  // keep adding words while the person is still talking
      if (finals) buffer = (buffer + ' ' + finals).trim();
      setBadge('🎙️ ' + ((buffer + ' ' + interim).trim().slice(-70) || 'Listening…'), '#c8663a');
      waitForSilence(SILENCE);
      return;
    }
    if (!finals) return;
    const all = [...finals.matchAll(new RegExp(WAKE.source, 'gi'))];
    if (!all.length) return;   // ordinary talk (not for KPS Agent): ignore
    const m = all[all.length - 1];  // the most recent "Agent", never an older one
    startCapture(finals.slice(m.index + m[0].length).trim());
  };
  // Watchdog: if listening stopped for any reason (phone, network, Chrome limit), start it again.
  setInterval(() => { if (st.on && !running) { try { rec.start(); } catch (e) {} } }, 4000);
  rec.onstart = () => { running = true; if (!armed) setBadge(IDLE, '#1f5d6e'); };
  rec.onend = () => { running = false; lastFinal = ''; if (st.on) setTimeout(() => { try { rec.start(); } catch (e) {} }, 400); };
  rec.onerror = (e) => {
    if (e.error === 'not-allowed' || e.error === 'service-not-allowed') {
      st.on = false; setBadge('🎙️ Tap here to start hands-free (allow the microphone)', '#a8442a');
    }
  };
  badge.onclick = () => {
    if (!st.on) { st.on = true; }
    stopSpeaking();
    if (!running) { try { rec.start(); } catch (e) {} }
    // tap = talk now (no need to say "Agent"); tap again while talking = send now
    if (armed && buffer) { finishCapture(); return; }
    lastFinal = ''; startCapture('');
  };
  st.start = () => { if (!running) { try { rec.start(); } catch (e) {} } };
  st.stop = () => { try { rec.abort(); } catch (e) {} badge.style.display = 'none'; };
})();
"""


def render(enabled):
    """Add (or turn off) the listener. Invisible except a small status pill at the bottom left."""
    js = f"""
<script>
const P = window.parent;
if (!P.__kpsHF) {{
  P.__kpsHF = {{on: false}};
  const s = P.document.createElement('script');
  s.textContent = {json.dumps(_PARENT_SCRIPT)};
  P.document.head.appendChild(s);
}}
const want = {str(bool(enabled)).lower()};
if (want && !P.__kpsHF.on) {{ P.__kpsHF.on = true; P.__kpsHF.start(); }}
if (!want && P.__kpsHF.on) {{ P.__kpsHF.on = false; P.__kpsHF.stop(); }}
</script>"""
    components.html(js, height=0)
