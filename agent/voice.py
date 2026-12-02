"""Free text-to-speech for the spoken replies."""
import io
import re


def speak(text):
    """Return MP3 bytes, or None if speech could not be made (the text reply still shows)."""
    clean = re.sub(r"https?://\S+", "link", text)
    clean = re.sub(r"[*_#`>|]", "", clean).strip()
    if not clean:
        return None
    try:
        from gtts import gTTS

        buf = io.BytesIO()
        gTTS(clean[:1500], lang="en", tld="co.in").write_to_fp(buf)
        return buf.getvalue()
    except Exception:
        return None
