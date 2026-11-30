"""Choose the next Step. The thinker (Claude) does Live reading; this module enforces the rules
the thinker is never trusted with: payment screens, made-up nodes, screen positions, and done."""
from . import lesson, lines, private, screen

KINDS = {"tap", "pick", "swipe_down", "scroll", "home", "back", "wait", "done"}

def _out(kind, say, source, node=None, bounds=None, done=False, pick=False):
    o = {"kind": kind, "node": node, "bounds": bounds, "say": say, "done": done, "source": source}
    if pick:
        o["pick"] = True
    return o

def _refused(task_id, n, scr):
    """Nodes the Helper never circles, whoever picked them."""
    if screen.has_payment_words(n):
        return True   # never leads her into a payment, even from a menu entry (screen.MENU_ENTRY)
    if task_id == "storage":
        return not lesson.storage_ok(scr, n)
    return False

def _finish(step, scr, source, task_id=None):
    kind = step.get("kind")
    if kind in ("tap", "pick"):
        try:
            node_id = int(step.get("node"))
        except (TypeError, ValueError):
            return None
        n = screen.find(scr, node_id)
        if n is None or not (n.get("click") or n.get("range")) or _refused(task_id, n, scr):
            return None
        say = step.get("say") if lines.safe(step.get("say"), task_id) else lines.TAP_CIRCLE
        # A pick is a choice that is hers (which photo): any tap there is right, so it is never a wrong tap.
        return _out("tap", say, source, n["id"], list(n["bounds"]), pick=(kind == "pick"))
    if kind in KINDS:
        return _out(kind, step.get("say") if lines.safe(step.get("say"), task_id) else lines.WAIT, source, done=(kind == "done"))
    return None

def _moved(now, start, way, steps=0, share=0.0):
    """Did a [now, max] reading move the asked way since the Ask, by `steps` or by `share` of its max?"""
    try:
        cur, top, base = float(now[0]), float(now[1]), float(start[0])
    except (TypeError, ValueError, IndexError, KeyError):
        return False
    need = max(steps, share * top, 1.0)
    return (cur - base if way == "up" else base - cur) >= need

def task_done(task_id, scr, goal=None):
    """Done is decided from the phone's own state where one exists, never from the thinker alone.
    True / False from the phone; None only where the phone has no signal and the thinker's word is used."""
    d = scr.get("device") or {}
    g = goal or {}
    start = g.get("start") or {}
    if task_id == "wifi":
        return bool(d.get("wifiConnected")) and d.get("internet", True) is not False
    if task_id == "wifi_off":
        return not d.get("wifiOn")
    if task_id == "airplane_off":
        return not d.get("airplane")
    if task_id == "volume":
        # Any of ring, media or call moved two steps the asked way (a phone has 7 to 25 steps per stream).
        now, was = d.get("volume") or {}, start.get("volume") or {}
        return any(_moved(now[k], was[k], g.get("dir", "up"), steps=2) for k in now if k in was)
    if task_id == "brightness":
        return bool(d.get("brightness") and start.get("brightness")) and _moved(d["brightness"], start["brightness"], g.get("dir", "up"), share=0.1)
    if task_id == "storage":
        try:
            return float(d["freeMb"]) - float(start["freeMb"]) >= 50
        except (KeyError, TypeError, ValueError):
            return False
    if task_id == "video_call":
        return in_call(scr)
    if task_id == "photo":
        return bool(g.get("sent")) and not is_preview(scr)
    return None

CALL_MARKS = ["ringing", "calling", "रिंग हो रहा", "कॉल किया जा रहा", "बज रही"]
END_CALL = ["end call", "कॉल खत्म", "कॉल समाप्त"]

def in_call(scr):
    if "whatsapp" not in (scr.get("package") or ""):
        return False
    labels = [screen.norm(screen.label(n)) + " " + screen.norm(n.get("desc") or "") for n in screen.nodes(scr)]
    return any(any(m in t for m in END_CALL) for t in labels) and any(any(m in t for m in CALL_MARKS) for t in labels)

def is_preview(scr):
    """WhatsApp's photo preview: a caption box and a Send button."""
    t = screen.all_text(scr) + " " + " ".join(screen.norm(n.get("desc") or "") for n in screen.nodes(scr))
    return "whatsapp" in (scr.get("package") or "") and ("caption" in t or "कैप्शन" in t) and ("send" in t or "भेजें" in t)

def is_send(n):
    t = screen.norm(screen.label(n)) + " " + screen.norm(n.get("desc") or "")
    return t.strip() in ("send", "भेजें") or t.strip().startswith("send ")

NOTHING_TO_CLEAN = ["nothing to remove", "aren't any older files", "no junk", "nothing to clean", "all clean",
                    "हटाने के लिए कुछ नहीं", "कोई फ़ालतू फ़ाइल नहीं"]

def next_step(task_id, ask, scr, history, thinker, allow_thinker=True, listener="maa", goal=None):
    if screen.is_money(scr):   # round 5: the shared money test (a UPI app or the phone's mark too), not words only
        return _out("stop", lines.PAYMENT, "guard")
    if private.is_id(scr):   # decision 108(b): the Fixed lesson can quote a label (a name); the DigiLocker Task never comes here
        return _out("home", lines.ID_HOME, "guard")
    if task_id == "storage" and not task_done(task_id, scr, goal) and any(m in screen.all_text(scr) for m in NOTHING_TO_CLEAN):
        return _out("stop", lines.STORAGE_NOTHING, "phone")
    done = task_done(task_id, scr, goal)
    if done:
        say = lines.done_line(task_id, listener) if history else lines.already_line(task_id)
        return _out("done", say, "phone", done=True)
    live = None
    if allow_thinker:
        try:
            # Decision 104: the raw screen goes to the guard, which alone builds the model's text and refuses a private one.
            live = private.guard(thinker).next_step(task_id, ask, scr, history, lines.who(listener))
        except Exception:
            live = None
    if live:
        if live.get("kind") == "done" and done is False:
            live = None  # the thinker thinks it is done; the phone says not yet
        else:
            s = _finish(live, scr, "live", task_id)
            if s:
                return s
    fb = lesson.next_step(task_id, scr, history, goal or {})
    return _finish(fb, scr, "fixed_lesson", task_id) or _out("wait", lines.WAIT, "fixed_lesson")
