"""In-app reminders for timetable blocks (the timetable is NOT in Google Calendar).

While KPS Agent is open (on screen, or recently in the background) it checks every 20 seconds and, 15 minutes
before a block with 🔔 ticked, shows a banner, beeps, vibrates, says the reminder out loud and — if the person
allowed it — shows a phone/computer notification. Browsers can't alert from a closed website.
"""
import json

import streamlit.components.v1 as components

_PARENT_SCRIPT = r"""
(function () {
  const W = window, D = document, N = W.__kpsNotify;
  const firedKey = 'kps_fired_alerts';
  const fired = new Set(JSON.parse((() => { try { return localStorage.getItem(firedKey) || '[]'; } catch (e) { return '[]'; } })()));
  function remember(k) { fired.add(k); try { localStorage.setItem(firedKey, JSON.stringify([...fired].slice(-300))); } catch (e) {} }

  // banner
  const box = D.createElement('div');
  box.style.cssText = 'position:fixed;top:14px;left:50%;transform:translateX(-50%);z-index:1002;max-width:92vw;' +
    'background:#1f5d6e;color:#fff;border-radius:16px;padding:12px 16px;box-shadow:0 8px 28px rgba(0,0,0,.25);' +
    'font:600 15px "Plus Jakarta Sans","Segoe UI",sans-serif;display:none;gap:12px;align-items:center';
  D.body.appendChild(box);

  // "enable notifications" chip (needs a tap: browsers only ask permission after a tap)
  const chip = D.createElement('div');
  chip.textContent = '🔔 Turn on reminders';
  chip.style.cssText = 'position:fixed;right:12px;bottom:14px;z-index:1001;padding:7px 13px;border-radius:999px;' +
    'background:#c8663a;color:#fff;font:600 13px "Segoe UI",sans-serif;cursor:pointer;box-shadow:0 2px 10px rgba(0,0,0,.3);display:none';
  D.body.appendChild(chip);
  const canNotify = 'Notification' in W;
  function updateChip() { chip.style.display = (canNotify && Notification.permission === 'default' && N.alerts.length) ? 'block' : 'none'; }
  async function getReg() {
    if (!('serviceWorker' in navigator)) return null;
    try {
      const url = new URL('app/static/kps-sw.js', D.baseURI).href;
      return await navigator.serviceWorker.register(url);
    } catch (e) { return null; }
  }
  chip.onclick = async () => { try { await Notification.requestPermission(); } catch (e) {} await getReg(); updateChip(); };

  function beep() {
    try { const a = new (W.AudioContext || W.webkitAudioContext)();
      [0, 0.25].forEach(t => { const o = a.createOscillator(), g = a.createGain(); o.frequency.value = 988; g.gain.value = 0.12;
        o.connect(g); g.connect(a.destination); o.start(a.currentTime + t); o.stop(a.currentTime + t + 0.18); });
    } catch (e) {}
  }
  async function systemNote(title, body) {
    if (!canNotify || Notification.permission !== 'granted') return;
    try { const reg = await getReg(); if (reg) { await reg.showNotification(title, {body, tag: title, renotify: true, vibrate: [200, 100, 200]}); return; } } catch (e) {}
    try { new Notification(title, {body}); } catch (e) {}
  }
  function fire(a) {
    remember(a.key);
    box.innerHTML = '';
    const msg = D.createElement('div'); msg.innerHTML = '<div style="font-size:16px">' + a.title + '</div>' +
      '<div style="font-weight:500;opacity:.85;font-size:13px">' + a.body + '</div>';
    const x = D.createElement('div'); x.textContent = '✕'; x.style.cssText = 'cursor:pointer;font-size:18px;padding:0 4px';
    x.onclick = () => box.style.display = 'none';
    box.appendChild(msg); box.appendChild(x); box.style.display = 'flex';
    setTimeout(() => { box.style.display = 'none'; }, 60000);
    beep();
    try { navigator.vibrate && navigator.vibrate([250, 120, 250]); } catch (e) {}
    if (N.speak && 'speechSynthesis' in W) {
      try { const u = new SpeechSynthesisUtterance('Reminder. ' + a.body); u.lang = 'en-IN'; speechSynthesis.speak(u); } catch (e) {}
    }
    systemNote(a.title, a.body);
  }
  function check() {
    const now = Date.now();
    for (const a of N.alerts) {
      if (!fired.has(a.key) && now >= a.at && now - a.at < 10 * 60 * 1000) fire(a);
    }
  }
  N.check = check; N.fire = fire; N.updateChip = updateChip;  // also used for testing
  setInterval(check, 20000);
  D.addEventListener('visibilitychange', check);
  updateChip(); check();
  if (canNotify && Notification.permission === 'granted') getReg();
})();
"""


def render(alerts, speak=True):
    """alerts: list of {at (epoch ms), key, title, body}. Invisible unless a reminder is due."""
    js = f"""
<script>
const P = window.parent;
const first = !P.__kpsNotify;
if (first) P.__kpsNotify = {{alerts: [], speak: true}};
P.__kpsNotify.alerts = {json.dumps(alerts)};
P.__kpsNotify.speak = {str(bool(speak)).lower()};
if (first) {{
  const s = P.document.createElement('script');
  s.textContent = {json.dumps(_PARENT_SCRIPT)};
  P.document.head.appendChild(s);
}} else {{ P.__kpsNotify.updateChip && P.__kpsNotify.updateChip(); P.__kpsNotify.check && P.__kpsNotify.check(); }}
</script>"""
    components.html(js, height=0)
