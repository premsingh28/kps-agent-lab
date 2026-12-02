"""The AI brain. Swap with one setting: BRAIN = "gemini" (free tier) or "ollama" (local, free forever).
Adding Claude later is one more class with the same chat() method."""
import json

import requests

from . import config, phd_log, tools
from .timeutil import now

MAX_STEPS = 8


def system_prompt():
    t = now()
    who = config.get("USER_NAME", "")
    cals = tools.connected()
    return f"""You are {who + "'s" if who else "the user's"} personal voice assistant for meetings, calendar and PhD work.
Now: {t:%A %d %B %Y, %I:%M %p} (timezone {config.timezone_name()}).
Connected calendars: {", ".join(cals) or "none yet"}. Default calendar: {tools.default_calendar() or "none"}.
PhD log is stored in: {phd_log.where()}.

How to work:
- Turn words like "tomorrow", "next Monday", "this Friday evening" into exact ISO date-times (YYYY-MM-DDTHH:MM).
- If only a start time is given, make it 1 hour long (30 minutes if they say "quick").
- If the day or time is missing, call find_free_slots and offer 2-3 options. Do not guess a time.
- "Teams meeting" means calendar "outlook" with online_meeting=true. "Google Meet" means calendar "google" with online_meeting=true.
- If a person is named without an email, call lookup_contact. If not found, book without inviting them, put their name in the title, and say so.
- When create_event returns form_ready, the meeting is NOT booked yet: say the Teams/Outlook form is ready and they just need to click the Open button and press Send.
- When a tool returns needs_confirmation, ask ONE short yes/no question with the details. Call it again with confirmed=true only after a clear yes.
- To move or cancel a meeting, first call list_events to find its event_id. Never invent ids.
- "Log/note/record that I ..." means log_phd_progress. For "weekly update" or "what did I do", call get_phd_progress and write a short, clear update suitable for an advisor.
- A repeating personal routine (wake up, meals, walk, gym, study, lab hours, sleep — "every day", "weekdays") always goes to the timetable with timetable_update, NEVER create_event. create_event with repeat is only for real meetings.
- Timetable / routine / Plan changes ("add gym to my timetable every day 6 to 7", "change writing to 2 to 4", "remove lunch from my routine") mean timetable_update (once per block); "show my timetable" means timetable_show. Do not use create_event for routine blocks.
- "I finished / did / attended …" means check_in (status done); "I skipped / missed …" means check_in (status skipped). "My score / how am I doing / performance" means get_scores; read out the overall score and the main numbers.
- "Every Monday / every day / every month" = a repeating meeting: set repeat (weekly/daily/weekdays/monthly) and start on the next matching date.
- Any date in any month or year is fine ("15 March 2027 at 2 pm"). Every booked Google event gets a reminder 15 minutes before; mention it briefly ("I'll remind you 15 minutes before").
- Act directly; don't ask for things you can work out yourself.
- Your reply is read aloud: 1-3 short plain sentences, no markdown, no tables, say times like "3 PM to 4 PM". If you booked something, state the title, day and time. If a tool returned an error, explain it simply."""


class GeminiBrain:
    name = "Gemini (free tier)"

    def __init__(self):
        from google import genai
        from google.genai import types

        self.types = types
        self.client = genai.Client(api_key=config.get("GEMINI_API_KEY"))
        self.model = config.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
        backups = config.get("GEMINI_BACKUP_MODELS", "gemini-3.5-flash,gemini-3.1-flash-lite")
        self.models = [self.model] + [m.strip() for m in str(backups).split(",") if m.strip() and m.strip() != self.model]
        self.tools = [types.Tool(function_declarations=[
            types.FunctionDeclaration(name=s["name"], description=s["description"],
                                      parameters_json_schema=s["parameters"])
            for s in tools.TOOL_SPECS])]

    def _generate(self, contents, cfg=None):
        """Try the main model; if it is busy, over its free limit or retired, try the backups."""
        last = None
        for model in self.models:
            try:
                return self.client.models.generate_content(model=model, contents=contents, config=cfg)
            except Exception as e:
                last = e
                if not any(code in str(e) for code in ("503", "429", "404", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "NOT_FOUND")):
                    raise
        raise last

    def chat(self, history, user_text):
        types = self.types
        contents = [types.Content(role="user" if m["role"] == "user" else "model",
                                  parts=[types.Part.from_text(text=m["content"])]) for m in history]
        contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_text)]))
        cfg = types.GenerateContentConfig(
            system_instruction=system_prompt(), tools=self.tools,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))
        actions = []
        for _ in range(MAX_STEPS):
            resp = self._generate(contents, cfg)
            calls = resp.function_calls or []
            if not calls:
                return (resp.text or "Sorry, I didn't get that. Please try again.").strip(), actions
            contents.append(resp.candidates[0].content)
            parts = []
            for c in calls:
                result = tools.run_tool(c.name, dict(c.args or {}))
                actions.append({"tool": c.name, "args": dict(c.args or {}), "result": result})
                parts.append(types.Part.from_function_response(name=c.name, response={"result": result}))
            contents.append(types.Content(role="user", parts=parts))
        return "Sorry, that took too many steps. Please say it more simply.", actions

    def transcribe(self, audio_bytes, mime="audio/wav"):
        types = self.types
        resp = self._generate(
            contents=[types.Part.from_bytes(data=audio_bytes, mime_type=mime),
                      "Transcribe this speech exactly as spoken (Indian English accent is likely). "
                      "Return only the words, nothing else. If there is no speech, return an empty string."])
        return (resp.text or "").strip()


class OllamaBrain:
    """Runs a model on your own machine with Ollama (https://ollama.com). No key, no cost."""
    name = "Local model (Ollama)"

    def __init__(self):
        self.url = config.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")
        self.model = config.get("OLLAMA_MODEL", "qwen2.5:7b")
        self.tools = [{"type": "function", "function": s} for s in tools.TOOL_SPECS]

    def chat(self, history, user_text):
        messages = [{"role": "system", "content": system_prompt()}] + list(history) + [{"role": "user", "content": user_text}]
        actions = []
        for _ in range(MAX_STEPS):
            r = requests.post(f"{self.url}/api/chat", timeout=300,
                              json={"model": self.model, "messages": messages, "tools": self.tools, "stream": False})
            r.raise_for_status()
            msg = r.json()["message"]
            calls = msg.get("tool_calls") or []
            if not calls:
                return msg.get("content", "").strip(), actions
            messages.append(msg)
            for c in calls:
                fn = c["function"]
                args = fn.get("arguments") or {}
                if isinstance(args, str):
                    args = json.loads(args or "{}")
                result = tools.run_tool(fn["name"], args)
                actions.append({"tool": fn["name"], "args": args, "result": result})
                messages.append({"role": "tool", "tool_name": fn["name"], "content": json.dumps(result, default=str)})
        return "Sorry, that took too many steps.", actions

    def transcribe(self, audio_bytes, mime="audio/wav"):
        # Uses free local speech recognition if installed:  pip install faster-whisper
        import io

        from faster_whisper import WhisperModel

        model = WhisperModel("small", device="cpu", compute_type="int8")
        segments, _ = model.transcribe(io.BytesIO(audio_bytes))
        return " ".join(s.text for s in segments).strip()


def get_brain():
    kind = str(config.get("BRAIN", "gemini")).lower()
    if kind == "ollama":
        return OllamaBrain()
    if not config.get("GEMINI_API_KEY"):
        raise RuntimeError("GEMINI_API_KEY is missing. Run setup_basic.py first.")
    return GeminiBrain()
