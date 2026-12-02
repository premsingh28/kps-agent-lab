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
  rec.lang = 'en-IN'; rec.continuous = true; rec.interimResults = false;
  let armed = false, armTimer = null, running = false;

  function beep() {
    try { const a = new (W.AudioContext || W.webkitAudioContext)(), o = a.createOscillator(), g = a.createGain();
          o.frequency.value = 880; g.gain.value = 0.08; o.connect(g); g.connect(a.destination); o.start(); o.stop(a.currentTime + 0.15);
    } catch (e) {}
  }
  function speaking() { return [...D.querySelectorAll('audio')].some(a => !a.paused && !a.ended); }
  function send(text) {
    const ta = D.querySelector('[data-testid="stChatInputTextArea"]');
    if (!ta) { setBadge('Open the Assistant tab to use voice', '#7a2a2a'); return; }
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(ta, text);
    ta.dispatchEvent(new Event('input', { bubbles: true }));
    setTimeout(() => { const b = D.querySelector('[data-testid="stChatInputSubmitButton"]'); if (b) b.click(); }, 200);
    setBadge('⏳ ' + text, '#2f8f8a');
    setTimeout(() => { if (st.on && !armed) setBadge(IDLE, '#1f5d6e'); }, 6000);
  }
  st.send = send;  // also used for testing

  const WAKE = /\b(?:hey |hi |ok |okay )?(?:k\.? ?p\.? ?s\.? )?agent\b[\s,.!?:-]*/i;
  rec.onresult = (e) => {
    if (!st.on || speaking()) return;
    const r = e.results[e.results.length - 1];
    if (!r.isFinal) return;
    const text = r[0].transcript.trim();
    if (armed) { armed = false; clearTimeout(armTimer); if (text) send(text); return; }
    const m = text.match(WAKE);
    if (!m) return;
    const cmd = text.slice(m.index + m[0].length).trim();
    if (cmd.split(/\s+/).length >= 2) { send(cmd); return; }
    armed = true; beep();
    setBadge('🎙️ Listening… say your request', '#c8663a');
    armTimer = setTimeout(() => { armed = false; if (st.on) setBadge(IDLE, '#1f5d6e'); }, 8000);
  };
  rec.onstart = () => { running = true; if (!armed) setBadge(IDLE, '#1f5d6e'); };
  rec.onend = () => { running = false; if (st.on) setTimeout(() => { try { rec.start(); } catch (e) {} }, 400); };
  rec.onerror = (e) => {
    if (e.error === 'not-allowed' || e.error === 'service-not-allowed') {
      st.on = false; setBadge('🎙️ Tap here to start hands-free (allow the microphone)', '#a8442a');
    }
  };
  badge.onclick = () => {
    if (!st.on) { st.on = true; }
    if (!running) { try { rec.start(); } catch (e) {} }
    // tap = talk now: the next sentence is the request (no need to say "Agent")
    armed = true; beep(); clearTimeout(armTimer);
    setBadge('🎙️ Listening… say your request', '#c8663a');
    armTimer = setTimeout(() => { armed = false; if (st.on) setBadge(IDLE, '#1f5d6e'); }, 8000);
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
