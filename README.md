# 🎓 KPS Agent — PhD voice assistant

Say **"Agent, …"** (or type) to book meetings in **Google Calendar** and **Outlook / MS Teams**, see your
**month / week / day calendar**, keep a **daily timetable** with reminders, **check in** what you finished,
get a **Focus Score** (work, meetings, tasks, PhD log), and keep a **PhD progress log** with weekly updates
for your guide. Runs as a free Streamlit website on laptop and phone.

| Part | Free service |
|---|---|
| Brain | Smart mode: Gemini API free tier · Basic mode: no AI needed · optional local Ollama |
| Voice | Browser speech recognition ("Agent …", tap-to-talk) + gTTS spoken replies |
| Calendars | Google Calendar API · Outlook read-only via published ICS link · Teams via pre-filled form |
| Timetable reminders | Hidden "KPS Timetable" Google calendar (main calendar never touched) |
| PhD log, timetable, check-ins | Your own Google Sheet "PhD Progress Log" (tabs Log, Timetable, Progress) |
| Website | Streamlit Community Cloud |

**Safety:** it books your own events straight away. If other people would get an
invite, or the time clashes, or you ask to cancel, it asks "yes/no" first.

## Folder map

```
phd-agent/                 ← this folder (private GitHub repo premsingh28/KPS_Agent)
├─ app.py                  the website: Home dashboard, Ask, Calendar, Plan, Log tabs, ☰ menu
├─ agent/                  all the logic
│  ├─ brain.py             Smart mode (Gemini / Ollama) — understands any sentence, uses tools
│  ├─ basic.py             Basic mode — simple sentences, no AI key
│  ├─ tools.py             actions: book / move / cancel, free slots, log, check-in, scores, timetable
│  ├─ google_cal.py        Google Calendar + Sheets      outlook_ics.py  Outlook (read-only)
│  ├─ outlook_cal.py       full Outlook (only if IT approves)   forms.py  Teams/Outlook pre-filled forms
│  ├─ timetable.py         daily routine + hidden reminder calendar
│  ├─ progress.py          daily check-in and scores     phd_log.py  PhD notes
│  ├─ session.py           lab version: per-person sign-in and settings
│  ├─ handsfree.py         "Agent…" voice listener       voice.py  spoken replies
│  ├─ notify.py            in-app reminders (used only if the timetable is app-only)
│  ├─ calview.py, ui.py    calendar drawing, colours and layout
│  └─ config.py, timeutil.py
├─ pages/privacy.py        in-app privacy page
├─ static/kps-sw.js        helper for phone notifications
├─ setup_*.py              one-time setup scripts (Gemini key, Google, Outlook link, Microsoft)
├─ .streamlit/             config.toml (theme) · secrets.toml (PRIVATE, not on GitHub)
├─ lab/                    PRIVATE settings for the lab app (not on GitHub)
├─ CLAUDE.md               full handover notes for any new chat / AI
└─ README.md               this file
Related folders next to it:
  kps-agent-lab/  public code-only copy → https://kps-agent-lab.streamlit.app (lab & friends)
  kps-agent-site/ public privacy/terms pages → https://premsingh28.github.io/kps-agent-site/
```

---

## A. Install and first run (on your laptop)

Open PowerShell in this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python setup_basic.py
streamlit run app.py
```

`setup_basic.py` asks (hidden typing) for: a website password and your Gemini key
(get it free at https://aistudio.google.com → **Get API key**, no card needed).
Never paste keys into chats or code.

The website opens at http://localhost:8501. You can already chat and keep a PhD log;
calendars come next.

## B. Connect Google Calendar (≈10 min, free)

1. Go to https://console.cloud.google.com → create a project, e.g. `phd-assistant`.
2. **APIs & Services → Library** → enable **Google Calendar API** and **Google Sheets API**.
3. **APIs & Services → OAuth consent screen** (Google Auth Platform):
   - User type **External**, app name `PhD Assistant`, your email as support/developer email.
   - **Audience / Test users**: add your own Google address.
   - ⚠️ Then click **Publish app** (status "In production"). In "Testing" mode Google
     logs you out every 7 days. You'll see an "unverified app" warning when signing in:
     click **Advanced → Go to PhD Assistant**. That's normal for your own private app.
4. **Clients / Credentials → Create OAuth client** → type **Desktop app** → **Download JSON**.
   Rename it to `google_client_secret.json` and put it in this folder.
5. Run:
   ```powershell
   python setup_google.py
   ```
   Sign in in the browser. It also creates a **"PhD Progress Log"** Google Sheet.

## C. Connect institute Outlook + Teams (≈10 min, free)

1. Go to https://portal.azure.com (or https://entra.microsoft.com), sign in with your
   **institute** account.
2. **Microsoft Entra ID → App registrations → New registration**
   - Name: `PhD Assistant`
   - Supported accounts: **Accounts in this organizational directory only**
   - Redirect URI: leave empty → **Register**.
3. Copy the **Application (client) ID** and **Directory (tenant) ID** from the Overview page.
4. **Authentication** → **Allow public client flows** → **Yes** → Save.
5. **API permissions → Add → Microsoft Graph → Delegated** → tick `Calendars.ReadWrite`
   and `User.Read` → Add.
6. Run:
   ```powershell
   python setup_microsoft.py
   ```
   Paste the two IDs, then open the link it shows and type the code.

**If you get "You don't have permission to register apps" or "Need admin approval"
(AADSTS65001 / 90094):** your institute blocks this by default. Email IT and ask them
to allow (or admin-consent) a personal app with delegated `Calendars.ReadWrite` and
`User.Read`. Until then the assistant works with Google Calendar only.

Microsoft sign-ins last about 90 days; if Outlook stops working, re-run `setup_microsoft.py`.

## D. Put it online (Streamlit Community Cloud, free)

1. Create a **private** repository on GitHub and upload this folder.
   `.gitignore` keeps `secrets.toml`, `google_client_secret.json` and `data/` out of it.
   Check on GitHub that **secrets.toml is NOT there**.
2. Go to https://share.streamlit.io → **Create app** → choose the repo → main file `app.py`.
3. **Advanced settings → Secrets**: paste the whole content of your local
   `.streamlit/secrets.toml` → Deploy.
4. You get a link like `https://your-app.streamlit.app`. Open it on any laptop or phone,
   log in with your password, allow the microphone. On a phone: Chrome menu →
   **Add to Home screen**.

The free app sleeps when unused and wakes in ~30 s when opened.

## C2. Outlook without IT approval (what KPS Agent uses now)

If your institute blocks app registration (Entra portal says "You don't have access"):

- **See Outlook events (read-only):** Outlook on the web → Settings → Calendar →
  Shared calendars → Publish a calendar → Calendar + "Can view all details" → Publish →
  copy the **ICS** link → `python setup_outlook_link.py`.
- **Book Teams / Outlook meetings:** just ask. KPS Agent checks both calendars for clashes,
  then shows an **Open Teams and send** button with everything pre-filled. Press Send there.
- Moving/cancelling Outlook meetings: click the event in the Schedule tab to open it in Outlook.

## Updating the online app

- **Code changes:** commit and `git push`; Streamlit Cloud redeploys automatically.
- **Settings changes** (new Google login, new keys, Outlook link): copy your local
  `.streamlit/secrets.toml` into share.streamlit.io → app ⋮ → Settings → Secrets → Save.
- Website password is optional (`APP_PASSWORD`). Without it, keep the app **private**
  in Streamlit (Share → "Make this app public" off).
- Google sign-in app is published ("In production") with public pages at
  https://premsingh28.github.io/kps-agent-site/ so the Google login doesn't expire weekly.

## E. If Gemini stops being free → local model

1. Install Ollama from https://ollama.com, then:
   ```powershell
   ollama pull qwen2.5:7b
   pip install faster-whisper
   ```
2. In `secrets.toml` set `BRAIN = "ollama"`. Nothing else changes.

Your laptop (16 GB RAM) can run it locally. Streamlit Cloud is too small for a local
model, so for 24/7 use it on a free Oracle Cloud server instead.

## Things you can say

- "Schedule a Teams meeting with my advisor tomorrow 3 to 4 pm about chapter 2"
- "Block 10 to 12 on Friday for writing"
- "When am I free next Tuesday for one hour?"
- "What's on my calendar today?"
- "Move my 3 pm meeting to 5 pm" / "Cancel tomorrow's lab meeting"
- "Log: finished the simulation runs for chapter 3, results look stable"
- "Write my weekly PhD update for my advisor"
