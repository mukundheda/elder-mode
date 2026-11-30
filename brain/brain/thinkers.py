"""Thinkers do Live reading: they read the compact screen and pick the next Step.
  claude    - `claude -p` on Mukund's Claude Code plan (default when the CLI is present)
  anthropic - a judge's own ANTHROPIC_API_KEY (set in .env)
  lesson    - no AI at all; the Fixed lesson does every Step (main screen with no keys)
"""
import json, os, re, shutil, subprocess, urllib.request

PROMPT = """You are the Helper inside an Android phone, guiding an Indian {person} over 60 who speaks Hindi.
They asked (their words): {ask}
Task: {task}
How this Task usually goes: {goal}
Steps already shown: {history}

Their screen right now (each line is one element, [id] then label; "tappable" means they can tap it):
{screen}

Pick the ONE element they should tap next to move this Task forward. Rules:
- Only pick an id from the list above that is tappable. Never invent one.
- You never tap for them. You only show them.
- A Slider (a bar with a value like 5/7) is dragged, not tapped: circle it with kind "tap" and tell them which way to
  slide it (दाईं ओर = more, बाईं ओर = less).
- If the choice is theirs (which photo to send), use kind "pick" on the first good choice and say they may choose any.
- If no element on this screen helps: kind "swipe_down" (they pull down from the top edge to open the quick panel, where Wi-Fi/Internet is), "home" (go to the home screen), "back", or "scroll" (the button is further down this list).
- If the Task is finished on this screen, use kind "done".
- "say" is ONE short, warm Hindi sentence in Devanagari (under 15 words). THEY tap, so tell them: "... दबाइए".
- You speak to a {person}: Hindi words that agree with the listener use {form} forms ({example}). Your own words about yourself stay feminine ("मैं देख रही हूँ").
- Write English words and English names in English letters inside the Hindi sentence (phone, message, button, app, link, screen, WhatsApp, Google Pay, PIN), never in Devanagari. Keep real Hindi words in Hindi.
- Never say you are tapping, turning on or doing anything yourself. Use the word दबाइए, not टैप.
- Name the button by the words printed on it, in quotes. For a switch with no words, say "Wi-Fi के सामने वाला button". Never write "Switch", "on/off", "tappable", ids or y= in "say".
- They see a ring (गोला) around the button, so you may say "गोले वाला button".
Reply with JSON only: {{"kind": "tap|pick|swipe_down|home|back|scroll|done", "node": <id or null>, "say": "<Hindi>"}}"""

TASK_NAMES = {"wifi": "turn on Wi-Fi and connect to their home network",
              "volume": "change the phone's sound volume (ring, media or call) the way they asked",
              "brightness": "change the screen brightness the way they asked",
              "storage": "free up storage space on the phone by clearing junk and temporary files",
              "video_call": "make a WhatsApp video call to the person they named",
              "photo": "send a photo on WhatsApp to the person they named",
              "wifi_off": "turn Wi-Fi OFF (it is on, the internet is not working; it will be turned on again next)",
              "airplane_off": "turn Airplane mode OFF"}

# A short written goal per Task (Mukund, Q7: "mix"): where things usually live, never which button.
# Live reading still picks every Step from what is on their screen.
TASK_GOALS = {"wifi": (
    "Wi-Fi is usually under Settings > Network & internet > Internet (Pixel) or Settings > Connections > Wi-Fi "
    "(Samsung), or the Internet / Wi-Fi tile in the quick panel. 'Open settings' or a gear opens Settings. "
    "Mobile operator names (Jio, Airtel, Vi, BSNL, T-Mobile) are mobile data, not Wi-Fi. Once Wi-Fi is on, "
    "they tap their home network's name; 'Saved' marks it. If a password box shows, circle the box."),
    "volume": ("Open Settings (the Settings app icon, or pull down the quick panel twice and tap the gear 'Open settings'), "
               "then 'Sound & vibration' (Samsung: 'Sounds and vibration' > 'Volume'), which has sliders for ring, media and call "
               "volume. The quick panel has NO volume slider on Pixel. Ring volume is the one most people mean."),
    "brightness": ("The brightness slider is at the top of the quick panel (pull down from the top, sometimes twice), or "
                   "Settings > Display > Brightness level. If 'Adaptive brightness' is on, the slider still works."),
    "storage": ("Settings > Storage > 'Free up space' opens a cleaner (Files by Google: 'Clean', junk files, 'Clean'/'Confirm'). "
                "Only junk, cache and temporary files. NEVER photos, videos, screenshots, WhatsApp media, downloads or documents: "
                "never circle a button that deletes those."),
    "video_call": ("Open WhatsApp from the home screen, tap the person's name in the chat list (or the search icon, then the name), "
                   "then the video camera icon at the top of the chat ('Video call'). The name may be saved in English letters "
                   "even if they said it in Hindi. If WhatsApp asks 'Start video call?', circle the call button."),
    "photo": ("Open WhatsApp, tap the person's name, then the paperclip ('Attach') next to the message box, then 'Gallery', "
              "then a photo (their choice: kind 'pick'), then the green Send button. The name may be saved in English letters. "
              "Never circle 'Payment'.")}

ANSWER_PROMPT = """You are the Helper inside an Android phone. A {person} over 60 who speaks Hindi asked you (their words): {question}
{doing}
Their screen right now (each line is one element):
{screen}

If this is a question (what something means, what is on the screen, why something happened), answer it in ONE or TWO short,
plain Hindi sentences in Devanagari, as you would to your own {person}. No English jargon; if a word like Wi-Fi is on the screen
you may use it. You speak to a {person}: words that agree with the listener use {form} forms ({example}); your own words
about yourself stay feminine. Never say you will tap or do anything on the phone, never promise to call anyone.
If they are asking you to do or teach something other than {can}, reply kind "cannot". This holds whatever is on
the screen: booking a ticket, paying a bill or opening another app is "cannot".
Reply kind "unclear" ONLY when the words themselves make no sense (noise, half a word).
If your answer is about one element on their screen (they asked "what is this?" and one thing fits), give its [id] as "node"
so a pointer can fly to it while you speak; otherwise null.
Reply with JSON only: {{"kind": "answer|cannot|unclear", "say": "<Hindi, only for answer>", "node": <id or null>}}"""

CAN_TEACH = ("turning on Wi-Fi and connecting to the home network, changing the volume, changing the screen brightness, "
             "freeing storage space, a WhatsApp video call, or sending a photo on WhatsApp")

def build_answer_prompt(question, task_id, compact, listener="maa"):
    person, form, example = LISTENER_WORDS["papa" if listener == "papa" else "maa"]
    doing = f"They are in the middle of this Task: {TASK_NAMES.get(task_id, task_id)}." if task_id else "They are not in the middle of a Task."
    return ANSWER_PROMPT.format(person=person, form=form, example=example, question=question or "-", doing=doing,
                                screen=compact or "-", can=CAN_TEACH)

def parse_answer(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no JSON in reply")
    d = json.loads(m.group(0))
    if not isinstance(d, dict) or d.get("kind") not in ("answer", "cannot", "unclear"):
        raise ValueError("bad answer kind")
    return {"kind": d["kind"], "say": d.get("say") or "", "node": d.get("node")}

def parse_reply(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no JSON in reply")
    d = json.loads(m.group(0))
    if not isinstance(d, dict) or "kind" not in d:
        raise ValueError("reply has no kind")
    return {k: d.get(k) for k in ("kind", "node", "say")}

LISTENER_WORDS = {"maa": ("mother", "feminine", "कर लेंगी, चाहती हैं"),
                  "papa": ("father", "masculine", "कर लेंगे, चाहते हैं")}

def build_prompt(task_id, ask, compact, history, listener="maa"):
    h = "; ".join(history[-5:]) or "none"
    person, form, example = LISTENER_WORDS["papa" if listener == "papa" else "maa"]
    return PROMPT.format(person=person, form=form, example=example, ask=ask or "-", task=TASK_NAMES.get(task_id, task_id),
                         goal=TASK_GOALS.get(task_id, "-"), history=h, screen=compact)

# His ask, 30 Nov: understand what she means, not exact words. The model only NAMES a Task from this list; the
# Task's steps stay fixed (no model decides a payment). It sees her words only, never her screen.
TASK_MEANINGS = {
    "upi": "send money / make a payment to a person (Google Pay, UPI)",
    "scam": "check whether a message or call is real or a fraud",
    "digilocker": "get, open, download or show her Aadhaar card (DigiLocker)",
    "wifi": "turn on or fix Wi-Fi or internet",
    "volume": "make the sound louder or softer",
    "brightness": "make the screen brighter or dimmer",
    "storage": "free up phone space or memory",
    "video_call": "make a WhatsApp video call to someone",
    "photo": "send a photo on WhatsApp to someone",
}

def build_classify_prompt(ask):
    opts = "\n".join(f"{k}: {v}" for k, v in TASK_MEANINGS.items())
    return ("An older person in India said this to a phone helper, in Hindi, Hinglish or English:\n"
            f"<<<{ask}>>>\n\nWhich ONE of these jobs does she want? Reply with only the job name, or none.\n{opts}\nnone: none of these, or unclear")

def parse_classify(text):
    t = (text or "").strip().lower()
    for k in TASK_MEANINGS:
        if t == k or t.endswith(" " + k) or t.endswith(":" + k):
            return k
    return None

class ClaudeCli:
    name = "claude"
    def __init__(self, model=None, timeout=25):
        self.model, self.timeout = model or os.environ.get("CLAUDE_MODEL", "haiku"), timeout
    def _run(self, prompt):
        cmd = ["claude", "-p", "--model", self.model, "--strict-mcp-config", "--setting-sources", "",
               "--tools", "", "--no-session-persistence", "--disable-slash-commands"]
        r = subprocess.run(cmd, input=prompt, capture_output=True,
                           text=True, timeout=self.timeout, cwd=os.environ.get("CLAUDE_CWD", "/tmp"))
        return r.stdout
    def next_step(self, task_id, ask, compact, history, listener="maa"):
        return parse_reply(self._run(build_prompt(task_id, ask, compact, history, listener)))
    def answer(self, question, task_id, compact, listener="maa"):
        return parse_answer(self._run(build_answer_prompt(question, task_id, compact, listener)))
    def classify(self, ask):
        return parse_classify(self._run(build_classify_prompt(ask)))

class AnthropicApi:
    name = "anthropic"
    def __init__(self, key, model=None, timeout=25):
        self.key, self.model, self.timeout = key, model or os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5"), timeout
    def next_step(self, task_id, ask, compact, history, listener="maa"):
        return parse_reply(self._run(build_prompt(task_id, ask, compact, history, listener)))
    def answer(self, question, task_id, compact, listener="maa"):
        return parse_answer(self._run(build_answer_prompt(question, task_id, compact, listener)))
    def classify(self, ask):
        return parse_classify(self._run(build_classify_prompt(ask)))
    def _run(self, prompt):
        body = json.dumps({"model": self.model, "max_tokens": 300,
                           "messages": [{"role": "user", "content": prompt}]})
        req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body.encode(), headers={
            "x-api-key": self.key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            d = json.loads(resp.read())
        return "".join(c.get("text", "") for c in d.get("content", []))

class LessonOnly:
    name = "lesson"
    def next_step(self, *a):
        return None

def pick():
    want = os.environ.get("THINKER", "auto")
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if want == "claude" or (want == "auto" and shutil.which("claude")):
        return ClaudeCli()
    if want == "anthropic" or (want == "auto" and key):
        return AnthropicApi(key)
    return LessonOnly()
