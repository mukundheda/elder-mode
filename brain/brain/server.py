"""The Brain's HTTP server. Standard library only, so `docker compose up` needs nothing else.
  POST /ask   {ask, listener, screen, session?}     -> {session, task, say, step, seconds}
  POST /step  {session, screen, tapped?}   -> {step, seconds}   (tapped: bounds of her last tap, if any)
  POST /speak {text}              -> mp3 of a line the Brain said, in the Helper voice; 204: the phone speaks it
  GET  /health                    -> {ok, thinker, used_today, cap, voice, lan_url}
  POST /family/*                  -> D13 family screen share (see family.py);  GET /family -> the son's page
  POST /feedback {session, answer} -> D12 "काम हो गया?";  GET /feedback -> what it could not do (this computer only)
  GET  /  and /static/*           -> main screen;  GET /pretend -> the Pretend phone;  GET /app.apk -> the app
"""
import json, os, time, uuid, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import re
from collections import OrderedDict
from . import cap, digilocker, secret, family, feedback, fix, lines, private, scam, screen, stepper, task, thinkers, upi, voice

HERE = Path(__file__).parent
DATA = Path(os.environ.get("BRAIN_DATA", HERE.parent / "data"))
SESSION_TTL = 1800   # an untouched Task is forgotten after 30 minutes
MAX_SESSIONS = 200   # past this the least recently used Task is dropped
FEEDBACK_TTL = 600   # D12: "काम हो गया?" can be answered for 10 minutes after the Task ends
MAX_BODY = 4 * 1024 * 1024   # a screen dump is well under 1 MB; the port is open on the Wi-Fi with no sign-in

class State:
    def __init__(self, thinker=None, daily_cap=None, cap_path=None):
        self.thinker = thinker or thinkers.pick()   # held behind the guard (decision 104), see the property below
        self.cap = cap.DailyCap(daily_cap or int(os.environ.get("DAILY_CAP", "300")),
                                cap_path or (DATA / "cap.json"))
        self.sessions, self.lock = {}, threading.Lock()
        self.log = DATA / "steps.jsonl"
        self.clock = time.time
        self.voice = voice.Voice()
        self.said = OrderedDict()   # lines the Brain returned lately: the only text /speak will voice
        self.feedback = feedback.Log(DATA / "feedback.jsonl")   # D3b/D12: text only, only with her consent
        self.family = family.Family()   # D13 level 1: her son sees her screen and points
        self.ended = {}   # D12: Tasks that ended done, waiting for her answer to "काम हो गया?"

    @property
    def thinker(self):
        return self._thinker

    @thinker.setter
    def thinker(self, t):
        # Decision 104: whatever thinker is set, now or later, is held behind the one guard every model call passes.
        self._thinker = private.guard(t)

    def remember(self, text):
        if text:
            with self.lock:
                self.said[text] = True
                self.said.move_to_end(text)
                while len(self.said) > 2000:
                    self.said.popitem(last=False)

    def record(self, row):
        try:
            self.log.parent.mkdir(parents=True, exist_ok=True)
            with self.log.open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:
            pass

def _runner(st, sess, scr):
    """Live reading for a (sub-)Task on this screen. The thinker is called at most once per Step."""
    def run(task_id):
        use_ai = getattr(st.thinker, "name", "") != "lesson" and st.cap.take()
        return stepper.next_step(task_id, _thinker_ask(sess), scr, sess["history"], st.thinker, allow_thinker=use_ai,
                                 listener=sess["listener"], goal=sess["goal"])
    return run

def _thinker_ask(sess):
    """Her words, plus the details read from them, so Live reading never has to guess who or which way."""
    g, extra = sess["goal"], []
    if g.get("who"):
        extra.append(f'person: {g["who"]}')
    if sess["task"] in ("volume", "brightness"):
        extra.append("way: " + ("less / softer / dimmer" if g.get("dir") == "down" else "more / louder / brighter"))
    return sess["ask"] + (f' [{"; ".join(extra)}]' if extra else "")

def _overlaps(a, b):
    """Her tap and the Circle are the same button when either one's centre lies inside the other."""
    try:
        def inside(p, r): return r[0] <= p[0] <= r[2] and r[1] <= p[1] <= r[3]
        ca, cb = ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2), ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
        return inside(ca, b) or inside(cb, a)
    except (TypeError, IndexError):
        return True  # cannot tell: never scold her for it

def _who_answer(sess, text):
    t = (text or "").lower()
    unsure = any(u in t for u in fix.UNSURE) or set(re.findall(r"[\wऀ-ॿ]+", t)) <= (fix.NO | fix.YES)
    name = None if unsure else task.clean_name(text)
    if name:
        sess["pending"], sess["goal"]["who"] = None, name
        return None
    if sess.get("unclear", 0) == 0:
        sess["unclear"] = 1
        return fix._out("question", lines.WHO_AGAIN, listen=True, hint="बोलिए: नाम")
    return fix._out("stop", lines.WHO_GAVE_UP)

def _step(st, sess, scr, answer=None, tapped=None, asking=False):
    """The next Step. `answer` is her spoken reply to a question the Helper asked; `tapped` is where her last tap
    landed (the phone sends it), to tell a wrong tap from a right one. `asking`: the request is hers (/ask), not the
    phone's /step (decision 115: after the pause Step an /ask never repeats the pause in the money Task)."""
    t0 = time.time()
    sess["app"] = scr.get("package") or sess.get("app")
    run = _runner(st, sess, scr)
    prev = sess.get("prev") or {}
    circle = prev.get("bounds") if prev.get("kind") == "tap" and not prev.get("pick") else None
    wrong = bool(tapped and circle and not _overlaps(tapped, circle))
    if tapped and prev.get("send") and _overlaps(tapped, prev["bounds"]):
        sess["goal"]["sent"] = True   # she pressed the circled Send button
    if wrong:
        sess["history"].append("she made a wrong tap (not the circled button); show the right one again")
    s = None
    id_screen = sess["task"] != "digilocker" and private.is_id(scr)
    if id_screen and (sess["task"] == "upi" or not private.is_money(scr)):
        # Decision 108(b): outside its own Task an ID screen gets one fixed line and Home, before any answer is read,
        # any lesson or any Task's own Steps (the money Task too). Beside a money screen, other Tasks get the stop below.
        s = stepper._out("home", lines.ID_HOME, "guard")
    elif sess["task"] == "upi" and (upi.is_upi_app(scr) or not screen.is_payment(scr)):
        s = upi.step(sess, scr, answer, asking=asking)   # build 8: inside a UPI app the Task's own rules replace the payment stop
    elif private.is_money(scr):
        # Decision 104: a money screen outside its own Task (payment words, a UPI app, the phone's "moneyApp" mark) gets
        # the payment stop. An ID screen outside its Task gets the branch above (decision 108(b)).
        s = stepper._out("stop", lines.PAYMENT, "guard")
    elif sess["task"] == "digilocker":
        s = digilocker.step(sess, scr)   # build 10: fixed Steps only, never the thinker
    elif answer is not None and sess.get("pending") == "who":
        s = _who_answer(sess, answer) or run(sess["task"])
    elif answer is not None:
        s = fix.answer(sess, answer, st.clock(), run)
    elif sess.get("pending") == "who":
        s = fix._out("question", sess["pending_say"], listen=True, hint="बोलिए: नाम")
    elif sess["task"] == "wifi":
        s = fix.wifi(sess, scr, st.clock(), run)
    else:
        s = run(sess["task"])
    shown = upi.screen_amount(scr) if sess["task"] == "upi" else None   # an amount on her screen may be said back to her
    s["say"] = lines.mask_digits(s["say"], keep={sess["goal"].get("amount"), shown} - {None})   # M4: no phone number spoken or logged
    moving = s["kind"] not in ("done", "stop", "question")
    n = screen.find(scr, s.get("node")) if s["kind"] == "tap" else None
    target = (scr.get("package"), s.get("bounds"), screen.norm(screen.label(n)) if n else None)
    # Round 8 (decision 115, same class): the money Task's lines are fixed, so a changed line there is a changed Step
    # ("looking" after an /ask, then "I am still on"; "still on", then "go back to the page"), never new words for it.
    fixed = s.get("source") == "upi"
    if moving and not wrong and not fixed and s["kind"] == prev.get("kind") and target == prev.get("target") and prev.get("say"):
        s["say"] = prev["say"]   # the same Step keeps its first words: she hears it once, not in new words every look
    elif moving and wrong:
        s["say"] = f'{lines.WRONG_TAP} {s["say"]}'
    s_send = bool(n and stepper.is_send(n))
    if s["kind"] in ("tap", "swipe_down", "scroll", "home", "back", "blind", "pause"):
        sess["last_step"] = dict(s)
    sess["prev"] = {"kind": s["kind"], "target": target, "bounds": s.get("bounds"), "pick": s.get("pick"),
                    "say": s["say"].replace(lines.WRONG_TAP, "").strip(), "send": s_send}
    secs = round(time.time() - t0, 2)
    sess["history"].append(f'{s["kind"]} {s.get("node")}: {s["say"][:40]}')
    st.record({"t": time.time(), "session": sess["id"], "task": sess["task"], "pkg": scr.get("package"),
               "kind": s["kind"], "node": s.get("node"), "bounds": s.get("bounds"), "source": s["source"],
               "seconds": secs, "say": s["say"]})
    dump_dir = os.environ.get("DUMP_DIR")
    # Saves every real screen the phone sends, to grow the test fixtures. Decision 104: a private screen (money or ID,
    # the phone's marks included) is never kept, nor any screen of the money or DigiLocker Task.
    if dump_dir and sess["task"] not in private.BLIND_TASKS and not private.is_private(scr):
        d = Path(dump_dir); d.mkdir(parents=True, exist_ok=True)
        (d / f'{sess["id"]}-{len(sess["history"]):02d}.json').write_text(json.dumps(scr, ensure_ascii=False, indent=1))
    if s["done"] or s["kind"] == "stop":
        with st.lock:
            st.sessions.pop(sess["id"], None)
    return s, secs

def _two_sentences(text):
    parts = re.findall(r"[^।?!.]+[।?!.]?", (text or "").strip())
    return " ".join(p.strip() for p in parts[:2] if p.strip())

def _point(scr, node):
    """Build 8: the bounds of the element an answer is about, only if it is really on her screen."""
    try:
        n = screen.find(scr or {}, int(node))
    except (TypeError, ValueError):
        return None
    return n.get("bounds") if n and n.get("bounds") else None

def _understand(st, ask):
    """His ask, 30 Nov: no fixed words matched, so the model names which Task she means (or None). Charged to the cap."""
    from . import thinkers
    if task.is_what_is(ask) or not st.cap.take():
        return None
    try:
        t = st.thinker.classify(ask)
    except Exception:
        return None
    return t if t in thinkers.TASK_MEANINGS else None

def _talk(st, ask, task_id, scr, listener, out=None):
    """D4/D3: (say, cannot). say is one or two plain lines, or None when there is no answer to give.
    `out` (a dict) gets "point": the bounds of the thing the answer is about, for the guide."""
    if not st.thinker.can_answer or not st.cap.take():
        return None, False
    # H2, build 10, decision 104: in the money or DigiLocker Task, or on any private screen (money or ID, the phone's
    # marks included), the guard asks the model blind and drops its point: text on such a screen never steers the guide.
    try:
        a = st.thinker.answer(ask, task_id, scr, listener)
    except Exception:
        return None, False
    if not isinstance(a, dict):
        return None, False
    if a.get("kind") == "cannot":
        return lines.CANNOT, True  # always our line: the thinker never offers what we do not build
    if a.get("kind") == "answer" and lines.safe(_two_sentences(a.get("say"))):
        p = _point(scr, a.get("node"))
        if p and out is not None:
            out["point"] = p
        return lines.mask_digits(_two_sentences(a["say"])), False
    return None, False

def _resume(sess, say, extra=None):
    return 200, {"session": sess["id"], "task": sess["task"], "say": f"{say} {lines.CARRY_ON}".strip(),
                 "step": {"kind": "resume", "node": None, "bounds": None, "say": lines.CARRY_ON, "done": False,
                          "source": "talk"}, **(extra or {})}

def _fresh(st, live, scr, said, extra, locked=False, asking=True):
    """Decision 113(d): an answer (a question's, or the scam check's) followed by the Task's own Step for this screen.
    The phone speaks "say" (the answer, then the Step's line) and draws the Step, as for any reply with a Step."""
    def run():
        s, secs = _step(st, live, scr, asking=asking)   # decision 115: an /ask, never the pause again
        return 200, _share(st, live, {"session": live["id"], "task": live["task"], "say": f'{said} {s["say"]}'.strip(),
                                      "step": s, "seconds": secs, **extra})
    if locked:
        return run()
    with live["lock"]:
        return run()

def _abandon(st, live):
    """Build 8: "रहने दो" ends the Task now. Nothing is asked, nothing logged."""
    if live:
        with st.lock:
            st.sessions.pop(live["id"], None)
    step = {"kind": "stop", "node": None, "bounds": None, "say": lines.ABANDON, "done": False, "source": "her"}
    return 200, {"session": None, "task": live["task"] if live else None, "say": lines.ABANDON, "step": step if live else None}

def _replay(live):
    """Build 8: "फिर से बताओ" says the last Step again, word for word, and the guide flies to it again."""
    last = dict(live.get("last_step") or {})
    if not last:
        return 200, {"session": live["id"], "task": live["task"], "say": "", "step": None, "replay": True}
    last["kind"], last["replay_of"] = "replay", last.get("kind")
    return 200, {"session": live["id"], "task": live["task"], "say": last.get("say", ""), "step": last}

def _sweep(st, now):
    with st.lock:
        for sid in [k for k, v in st.sessions.items() if now - v["seen"] > SESSION_TTL]:
            st.sessions.pop(sid, None)
        while len(st.sessions) > MAX_SESSIONS:
            st.sessions.pop(min(st.sessions, key=lambda k: st.sessions[k]["seen"]), None)

def _get(st, sid, now):
    with st.lock:
        sess = st.sessions.get(sid or "")
        if sess:
            sess["seen"] = now
        return sess

def _stop_payment(st, live):
    """Every /ask branch stops here on a payment screen, before any thinker call, answer or resume."""
    if live:
        with st.lock:
            st.sessions.pop(live["id"], None)
    step = {"kind": "stop", "node": None, "bounds": None, "say": lines.PAYMENT, "done": False, "source": "guard"}
    return 200, {"session": None, "task": live["task"] if live else None, "say": lines.PAYMENT, "step": step}

def _ended(st, sess):
    """D12: a Task ended done; keep what is needed to log her "nahi" (text only) for FEEDBACK_TTL."""
    with st.lock:
        st.ended[sess["id"]] = {"task": sess["task"], "ask": sess["ask"], "who": sess["goal"].get("who"),
                                "app": sess.get("app"), "consent": sess.get("consent") is True, "t": st.clock(), "unclear": 0}
    return {"session": sess["id"], "say": lines.DONE_Q}

def _log(st, sess, kind, **extra):
    if sess.get("consent") is True:
        st.feedback.add(kind, sess["ask"], sess.get("app"), task=sess["task"], names=[(sess.get("goal") or {}).get("who")], **extra)

def _share(st, sess, r):
    """After a Step: D12 asks "काम हो गया?" when a Task ends done and logs a failed one; D3b offers the WhatsApp
    share when the Helper could not get her there. A payment stop is neither (its line is in neither set)."""
    s = r.get("step") or {}
    if s.get("done"):
        r["feedback"] = _ended(st, sess)
    if s.get("kind") == "stop" and s.get("say") in lines.FAILED:
        _log(st, sess, "failed", where=s["say"])
    if s.get("kind") == "stop" and s.get("say") in lines.GAVE_UP:
        r["share"] = True
    return r

def _done_answer(st, body):
    """POST /feedback {session, answer}: her answer to "काम हो गया?". One answer per Task; consent is the one she
    had when the Task started, whatever this request says."""
    sid, ans = body.get("session"), secret.redact(body.get("answer"), True)   # build 11: an answer is never a number
    now = st.clock()
    with st.lock:
        for k in [k for k, v in st.ended.items() if now - v["t"] > FEEDBACK_TTL]:
            st.ended.pop(k, None)
        e = st.ended.get(sid) if isinstance(sid, str) else None
    if not e or not isinstance(ans, str):
        return 404, {"error": "unknown session"}
    yes = fix.yes_no(ans)
    if yes is None and e["unclear"] == 0:
        e["unclear"] = 1
        return 200, {"say": lines.SAY_YES_NO, "listen": True}
    with st.lock:
        st.ended.pop(sid, None)
    if yes is None:
        return 200, {"say": lines.DONE_YES_NO_GAVE_UP}
    if yes:
        return 200, {"say": lines.DONE_YES}
    if e["consent"]:
        st.feedback.add("nahi", e["ask"], e["app"], task=e["task"], names=[e["who"]])
    return 200, {"say": lines.done_no(e["consent"]), "share": True}

def may_see_feedback(client, query, env=os.environ, headers=None):
    """D12's page shows what elders asked. With FEEDBACK_KEY set it needs ?key=; without one, only this computer."""
    key = env.get("FEEDBACK_KEY") or ""
    if key:
        import hmac, urllib.parse
        got = (urllib.parse.parse_qs(query or "").get("key") or [""])[0]
        return hmac.compare_digest(got.encode(), key.encode())
    # A proxy on this computer also connects from 127.0.0.1: a forwarded request is not "this computer".
    if any((headers or {}).get(h) for h in ("X-Forwarded-For", "Forwarded", "Via", "X-Real-IP")):
        return False
    return client in ("127.0.0.1", "::1")

GATED_POSTS = ("/ask", "/step", "/speak", "/feedback")

def brain_key_ok(headers, env=os.environ):
    """BRAIN_KEY (30 Nov): optional sign-in so a family's Brain can sit on the internet. Unset, the Brain stays
    open (docker compose up with no keys). Set, asking, steps, voice and her answers need the X-Brain-Key header."""
    key = env.get("BRAIN_KEY") or ""
    if not key:
        return True
    import hmac
    got = (headers or {}).get("X-Brain-Key") or ""
    return hmac.compare_digest(got.encode(), key.encode())

def lan_url():
    """The address a phone on the same Wi-Fi opens: PUBLIC_URL if set, else this computer's own LAN address.
    Inside docker the guess is the container's address, so the main screen lets you type the right one."""
    if os.environ.get("PUBLIC_URL"):
        return os.environ["PUBLIC_URL"].rstrip("/")
    import socket
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as so:
            so.connect(("10.255.255.255", 1))   # no packet is sent; this only picks the outgoing interface
            ip = so.getsockname()[0]
    except OSError:
        return None
    if ip.startswith("127.") or ip.startswith("0."):
        return None   # no network: a phone can never open this computer's loopback address
    return f'http://{ip}:{os.environ.get("PORT", "8787")}'

def speak(st, body):
    """EM-04: (code, bytes, content type). 204 means: no Helper voice for this line, the phone speaks it itself.
    Only lines the Brain said (or the phone's own fixed lines) are voiced, so nobody can spend the voice credit."""
    text = (body or {}).get("text") if isinstance(body, dict) else None
    text = text.strip() if isinstance(text, str) else ""
    with st.lock:
        known = text in st.said or text in lines.APP_LINES
    data = st.voice.speak(text) if known else None
    return (200, data, "audio/mpeg") if data else (204, b"", "audio/mpeg")

def handle(method, path, body, st):
    code, r = _handle(method, path, body, st)
    if isinstance(r, dict):
        st.remember(r.get("say"))
        st.remember((r.get("step") or {}).get("say"))
    return code, r

def _handle(method, path, body, st):
    if method == "GET" and path == "/health":
        return 200, {"ok": True, "thinker": getattr(st.thinker, "name", "?"), "used_today": st.cap.used(), "cap": st.cap.limit,
                     "lan_url": lan_url(), **st.voice.status()}
    if method == "POST" and path == "/ask":
        ask, scr = (body or {}).get("ask", ""), (body or {}).get("screen") or {}
        listener = lines.who((body or {}).get("listener"))
        now = st.clock(); _sweep(st, now)
        live = _get(st, (body or {}).get("session"), now)
        # Build 11 (decision 101): her words lose any identity number, OTP or PIN before anything here keeps or sends them.
        # The phone did this already; this is the second guard. A Task is named by words, never by digits.
        ident = (task.task_from_ask(ask if isinstance(ask, str) else "") == "digilocker" or private.is_id(scr)
                 or bool(live and live["task"] == "digilocker"))
        ask = secret.redact(ask, ident)
        t = task.task_from_ask(ask)
        if t is None and not live and ask.strip() and not task.is_replay(ask) and not task.is_abandon(ask):
            t = _understand(st, ask)
        if t == "scam":
            # Build 9: a one-off answer from fixed rules, never a Task and never a Circle. Mid-Task, the Task carries on.
            # Codex round 2: on a payment screen (any app, any Task, the money Task too) it is the payment stop and
            # nothing else: no verdict, no point, the Task ends (decision 93).
            # Round 7 (decision 114): inside a message app only a UPI app screen stops it (its words are the message).
            if screen.stops_message_check(scr):   # Codex round 3: any UPI app screen too (a person page shows only "Pay")
                return _stop_payment(st, live)
            say, b = scam.check(scr)
            extra = {"point": b} if b else {}
            if live and live["task"] in private.BLIND_TASKS:
                return _fresh(st, live, scr, say, extra, asking=True)   # decision 113(d): never the old Step on a changed screen
            if live:
                return _resume(live, say, extra)
            return 200, {"session": None, "task": "scam", "step": None, "say": say, **extra}
        money = (live["task"] if live else t) == "upi" and upi.is_upi_app(scr)   # a bank app's pay page still stops
        if screen.is_payment(scr) and not money:
            return _stop_payment(st, live)
        if task.is_abandon(ask):
            return _abandon(st, live)
        if live:
            with live["lock"]:
                if live.get("pending"):  # her spoken answer to the Helper's question
                    s, secs = _step(st, live, scr, answer=ask, asking=True)   # decision 115: her answer is an /ask
                    return 200, {"session": live["id"], "task": live["task"], "say": s["say"], "step": s, "seconds": secs}
                if task.is_replay(ask):
                    if live["task"] in ("upi", "digilocker"):
                        # M2: in the money Task "फिर से बताओ" looks at the screen again; an old Step is never re-pointed
                        s, secs = _step(st, live, scr, asking=True)   # decision 115: never the pause again
                        return 200, {"session": live["id"], "task": live["task"], "say": s["say"], "step": s,
                                     "seconds": secs, "replay": True}
                    return _replay(live)
                # Build 8 (changes decision 5): an Ask that names ANOTHER Task ends this one and starts that one.
                # Anything else mid-Task is a question; then carry on.
                if t is None or t == live["task"]:
                    extra = {}
                    said = _talk(st, ask, live["task"], scr, listener, extra)[0] or lines.NO_ANSWER
                    if live["task"] in private.BLIND_TASKS:
                        # Decision 113(d): in the money and DigiLocker Tasks the answer comes with the Task's Step for the
                        # screen as it is now (the screen in this /ask), never "resume", so the phone never redraws an
                        # old Pay circle on a changed screen. The answer was asked blind, so it points at nothing.
                        return _fresh(st, live, scr, said, {}, locked=True, asking=True)
                    return _resume(live, said, extra)
            with st.lock:
                st.sessions.pop(live["id"], None)
        if task.is_replay(ask):   # no Task: the phone says its own last line again
            return 200, {"session": None, "task": None, "step": None, "say": "", "replay": True}
        if t is None:
            extra = {}
            say, cannot = _talk(st, ask, None, scr, listener, extra)
            r = {"session": None, "task": None, "step": None, "say": say or lines.unknown(listener), **extra}
            if cannot:   # D3b: the phone offers WhatsApp with her screenshot; the question is kept (with consent)
                r["share"] = True
                if feedback.consented(body):
                    st.feedback.add("cantdo", ask, scr.get("package"))
            return 200, r
        d = scr.get("device") or {}
        goal = {"dir": task.direction(ask), "who": task.who(ask),
                "start": {k: d.get(k) for k in ("volume", "brightness", "freeMb")}}
        if t == "upi":
            goal["amount"] = upi.amount(ask)
        sess = {"id": uuid.uuid4().hex[:12], "task": t, "ask": ask, "history": [], "listener": listener,
                "seen": now, "lock": threading.Lock(), "goal": goal, "consent": feedback.consented(body)}
        with st.lock:
            st.sessions[sess["id"]] = sess
        if t in ("video_call", "photo") and not goal["who"]:
            sess["pending"], sess["pending_say"], sess["unclear"] = "who", lines.WHO_Q, 0
        with sess["lock"]:
            s, secs = _step(st, sess, scr)
        _sweep(st, now)
        intro = lines.START.get(t, "")
        return 200, _share(st, sess, {"session": sess["id"], "task": t, "say": f"{intro} {s['say']}".strip(), "step": s, "seconds": secs})
    if method == "POST" and path == "/step":
        now = st.clock(); _sweep(st, now)
        sess = _get(st, (body or {}).get("session"), now)
        if not sess:
            return 404, {"error": "unknown session"}
        with sess["lock"]:  # one Step at a time per Task: the phone can send two screens close together
            s, secs = _step(st, sess, (body or {}).get("screen") or {}, tapped=(body or {}).get("tapped"))
        return 200, _share(st, sess, {"step": s, "say": s["say"], "seconds": secs})
    if method == "POST" and path.startswith("/family/"):
        return st.family.handle(path, body or {})
    if method == "POST" and path == "/feedback":
        return _done_answer(st, body or {})
    if method == "GET" and path == "/feedback.json":
        return 200, feedback.ranking(st.feedback.path)
    return 404, {"error": "not found"}

class Handler(BaseHTTPRequestHandler):
    st = None
    def _send(self, code, data, ctype="application/json"):
        raw = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("content-type", ctype)
        if self.path.startswith(("/family", "/feedback")):   # her screen and her asks are never cached
            self.send_header("cache-control", "no-store"); self.send_header("x-content-type-options", "nosniff")
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def do_GET(self):
        p = self.path.split("?")[0]
        if p in ("/", "/index.html"):
            return self._send(200, (HERE / "static" / "index.html").read_bytes(), "text/html; charset=utf-8")
        if p in ("/feedback", "/feedback.json"):
            if not may_see_feedback(self.client_address[0], self.path.partition("?")[2], headers=self.headers):
                return self._send(403, {"error": "this page opens only on the Brain's own computer, or with ?key="})
            if p == "/feedback":
                return self._send(200, (HERE / "static" / "feedback.html").read_bytes(), "text/html; charset=utf-8")
        if p == "/family":
            return self._send(200, (HERE / "static" / "family.html").read_bytes(), "text/html; charset=utf-8")
        if p == "/family/frame.jpg":
            import urllib.parse
            q = urllib.parse.parse_qs(self.path.partition("?")[2])
            jpg = self.st.family.frame((q.get("d") or [""])[0], (q.get("k") or [""])[0])
            return self._send(200, jpg, "image/jpeg") if jpg else self._send(404, {"error": "no picture"})
        if p == "/pretend":
            return self._send(200, (HERE / "static" / "pretend.html").read_bytes(), "text/html; charset=utf-8")
        if p == "/app.apk":
            if os.environ.get("BRAIN_KEY"):   # Codex round 1: a keyed Brain never serves the app that would carry its key
                return self._send(404, {"error": "this Brain gives its app to families privately"})
            apk = Path(os.environ.get("APK_PATH", HERE.parent / "app.apk"))
            if apk.exists():
                return self._send(200, apk.read_bytes(), "application/vnd.android.package-archive")
            return self._send(404, {"error": "app not built yet"})
        if p.startswith("/static/"):
            f = (HERE / "static" / p[len("/static/"):]).resolve()
            if f.is_file() and (HERE / "static").resolve() in f.parents:
                ctype = {"js": "text/javascript", "css": "text/css", "svg": "image/svg+xml", "png": "image/png", "json": "application/json"}.get(f.suffix[1:], "application/octet-stream")
                return self._send(200, f.read_bytes(), ctype)
        code, r = handle("GET", p, None, self.st)
        self._send(code, r)
    def do_POST(self):
        if self.path.split("?")[0] in GATED_POSTS and not brain_key_ok(self.headers):
            self.close_connection = True
            return self._send(401, {"error": "this Brain needs its key (BRAIN_KEY)"})
        try:
            n = int(self.headers.get("content-length") or 0)
        except ValueError:
            n = -1
        if not 0 <= n <= MAX_BODY:
            self.close_connection = True
            return self._send(413, {"error": "body too large"})
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad json"})
        if not isinstance(body, dict):
            return self._send(400, {"error": "body must be a JSON object"})
        if self.path.split("?")[0] == "/speak":
            code, raw, ctype = speak(self.st, body)
            return self._send(code, raw, ctype)
        code, r = handle("POST", self.path.split("?")[0], body, self.st)
        self._send(code, r)
    def log_message(self, *a):
        pass

def main():
    Handler.st = State()
    port = int(os.environ.get("PORT", "8787"))
    print(f"Brain on :{port}, thinker={Handler.st.thinker.name}, cap={Handler.st.cap.limit}/day, voice={Handler.st.voice.status()['voice']}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()

if __name__ == "__main__":
    main()
