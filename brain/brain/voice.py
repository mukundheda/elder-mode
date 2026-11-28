"""EM-04: the speaking voice. ElevenLabs when a key is set and VOICE allows it; otherwise None, and the phone (or the
browser) speaks the line with its own voice. Every line is cached on disk, so a line she hears often costs nothing
after the first time, and a daily character cap bounds what new lines can cost."""
import datetime, hashlib, json, os, threading, time, urllib.request
from pathlib import Path

MAX_CHARS = 400   # one Step line is far shorter; anything longer is not a Helper line

def _key(env):
    k = (env.get("ELEVENLABS_API_KEY") or "").strip()
    if k:
        return k
    f = env.get("ELEVENLABS_KEY_FILE")
    if f:
        try:
            return Path(f).expanduser().read_text().strip()
        except OSError:
            return ""
    return ""

def eleven(text, cfg):
    """One ElevenLabs text-to-speech call. Returns mp3 bytes; raises on any failure."""
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{cfg['voice_id']}?output_format=mp3_44100_64"
    body = json.dumps({"text": text, "model_id": cfg["model"],
                       "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}).encode()
    req = urllib.request.Request(url, data=body, method="POST",
                                 headers={"xi-api-key": cfg["key"], "content-type": "application/json",
                                          "accept": "audio/mpeg"})
    with urllib.request.urlopen(req, timeout=float(cfg["timeout"])) as r:
        data = r.read()
    if not data[:3] == b"ID3" and not data[:1] == b"\xff":
        raise ValueError("not mp3")
    return data

class Voice:
    def __init__(self, env=None, cache_dir=None, fetch=None, clock=None):
        env = os.environ if env is None else env
        key = _key(env)
        mode = (env.get("VOICE") or "auto").strip().lower()
        self.cfg = {"key": key,
                    "voice_id": env.get("ELEVENLABS_VOICE_ID") or "PxwkR1hvdP8F80sNTjMh",   # Palak M (Hindi)
                    "model": env.get("ELEVENLABS_MODEL") or "eleven_multilingual_v2",
                    "timeout": env.get("ELEVENLABS_TIMEOUT") or "8"}
        self.active = mode in ("auto", "elevenlabs") and bool(key)
        self.cap = int(env.get("TTS_DAILY_CHARS") or "20000")
        self.dir = Path(cache_dir or Path(env.get("BRAIN_DATA") or Path(__file__).parent.parent / "data") / "voice")
        self.fetch = fetch or eleven
        self.clock = clock or time.time
        self.lock = threading.Lock()
        self.inflight = {}
        self.down_until = 0.0   # after a failed call, the phone voice is used for a minute instead of retrying

    def status(self):
        return {"voice": "elevenlabs" if self.active else "phone", "chars_today": self.used_today(), "char_cap": self.cap}

    def _day(self):
        return datetime.date.fromtimestamp(self.clock()).isoformat()

    def _count_file(self):
        return self.dir / "chars.json"

    def used_today(self):
        try:
            return json.loads(self._count_file().read_text()).get(self._day(), 0)
        except (OSError, ValueError):
            return 0

    def _file(self, text):
        h = hashlib.sha256(f'{self.cfg["voice_id"]}|{self.cfg["model"]}|{text}'.encode()).hexdigest()[:32]
        return self.dir / f"{h}.mp3"

    def speak(self, text):
        """mp3 bytes for `text`, or None: then the phone's own voice says it."""
        text = (text or "").strip()
        if not self.active or not text or len(text) > MAX_CHARS:
            return None
        if self.clock() < self.down_until and not self._file(text).exists():
            return None
        f = self._file(text)
        with self.lock:   # one fetch per line, even when two requests ask for it together
            ev = self.inflight.get(text)
            if ev is None:
                if f.exists():
                    return f.read_bytes()
                used = self.used_today()
                if used + len(text) > self.cap:
                    return None
                # charged before the call, under the lock: two new lines at once cannot both pass the cap,
                # and a call that fails or times out still counts (the provider may have billed it)
                self.dir.mkdir(parents=True, exist_ok=True)
                self._count_file().write_text(json.dumps({self._day(): used + len(text)}))
                self.inflight[text] = ev = threading.Event()
                owner = True
            else:
                owner = False
        if not owner:
            ev.wait(float(self.cfg["timeout"]) + 2)
            return f.read_bytes() if f.exists() else None
        try:
            data = self.fetch(text, self.cfg)
            self.dir.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)
            return data
        except Exception:
            self.down_until = self.clock() + 60
            return None
        finally:
            with self.lock:
                self.inflight.pop(text, None)
            ev.set()
