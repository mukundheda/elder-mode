"""D5: the Helper checks the Wi-Fi result itself, from the phone, and walks a short fix list when it is bad.

Done means connected AND the internet working (Android's own check, `device.internet`). A phone app that does not
send `internet` is treated as before: connected is done. The fix list, one thing at a time:
  airplane (only if it is on) -> Wi-Fi off -> Wi-Fi on again -> restart the router (a question) -> wait -> honest end.
A wrong password asks one question, then goes back to the network; a second wrong password ends honestly.
Every Circle still comes from Live reading (the thinker), with a Fixed lesson as fallback.
"""
import re
from . import lines, screen

GRACE = 12          # seconds Android takes to check that a new Wi-Fi network reaches the internet
ROUTER_WAIT = 90    # seconds a home router takes to come back after a restart
PASSWORD_MARKS = ["incorrect password", "wrong password", "check password", "authentication problem",
                  "authentication error", "गलत पासवर्ड", "पासवर्ड जांचें", "पासवर्ड जाँचें"]

YES = {"हाँ", "हां", "हा", "haan", "haa", "han", "ha", "ji", "जी", "yes", "ok", "okay", "theek", "ठीक", "done",
       "गया", "gaya", "diya", "दिया", "hai"}
NO = {"नहीं", "नही", "nahi", "nahin", "nai", "no", "na", "ना"}
UNSURE = ["pata nahi", "पता नहीं", "maloom nahi", "मालूम नहीं", "samajh nahi", "समझ नहीं", "nahi pata", "नहीं पता", "yaad nahi", "याद नहीं"]

def yes_no(text):
    t = (text or "").lower().strip()
    if any(u in t for u in UNSURE):
        return None
    words = set(re.findall(r"[\wऀ-ॿ]+", t))
    no, yes = bool(words & NO), bool(words & YES)
    return None if no == yes else yes

def _out(kind, say, done=False, node=None, bounds=None, listen=False, hint=None):
    o = {"kind": kind, "node": node, "bounds": bounds, "say": say, "done": done, "source": "check", "listen": listen}
    if hint:
        o["hint"] = hint   # what the phone shows while the mic is open
    return o

def _password_error(scr):
    t = screen.all_text(scr)
    return any(m in t for m in PASSWORD_MARKS)

def _complete(item, sess, d, conn, now):
    if item == "airplane":
        return not d.get("airplane")
    if item == "wifi_off":
        return not d.get("wifiOn")
    if item == "wifi_on":
        return conn and now - sess["connected_since"] >= GRACE
    return False  # router is completed by her answer; router_wait and end never complete

def wifi(sess, scr, now, run):
    """The next Step for the Wi-Fi Task. `run(task_id)` is the Live reading stepper for that (sub-)Task."""
    d = scr.get("device") or {}
    conn = bool(d.get("wifiConnected"))
    net = d.get("internet", True) is not False
    if conn and net:
        return _out("done", lines.wifi_done(sess["listener"]), done=True)
    sess["connected_since"] = sess.get("connected_since") or now if conn else None

    if sess.get("pending"):  # the Helper asked her something and waits for her spoken answer
        return _out("question", sess["pending_say"], listen=sess["pending"] == "password")

    if _password_error(scr):
        if sess.get("pw_armed", True):
            sess["pw_armed"] = False
            sess["pw_fail"] = sess.get("pw_fail", 0) + 1
            if sess["pw_fail"] >= 2:
                return _out("stop", lines.PASSWORD_GAVE_UP)
            return ask(sess, "password", lines.FIX_PASSWORD_Q)
    elif sess.get("pw_fail"):
        sess["pw_armed"] = True  # the error went away; seeing it again means she tried again

    if sess.get("fix") is None:
        if not conn:
            return run("wifi")
        if now - sess["connected_since"] < GRACE:
            return _out("wait", lines.CHECKING_INTERNET)
        sess["fix"] = (["airplane"] if d.get("airplane") else []) + ["wifi_off", "wifi_on", "router", "router_wait", "end"]
        sess["fix_at"] = 0

    while _complete(sess["fix"][sess["fix_at"]], sess, d, conn, now):
        sess["fix_at"] += 1
    item = sess["fix"][sess["fix_at"]]
    intro = "" if sess.get("intro_for") == sess["fix_at"] else {
        "airplane": lines.FIX_AIRPLANE, "wifi_off": lines.FIX_WIFI_OFF_ON}.get(item, "")
    sess["intro_for"] = sess["fix_at"]
    if item in ("airplane", "wifi_off"):
        s = run("airplane_off" if item == "airplane" else "wifi_off")
        return {**s, "say": f"{intro} {s['say']}".strip()}
    if item == "wifi_on":
        return run("wifi") if not conn else _out("wait", lines.CHECKING_INTERNET)
    if item == "router":
        return ask(sess, "router", lines.FIX_ROUTER)
    if item == "router_wait" and now - sess["router_at"] <= ROUTER_WAIT:
        return _out("wait", lines.FIX_ROUTER_WAIT)
    return _out("stop", lines.FIX_GAVE_UP)

def ask(sess, what, say):
    sess["pending"], sess["pending_say"], sess["unclear"] = what, say, 0
    return _out("question", say, listen=what == "password")

def answer(sess, text, now, run):
    """Her spoken answer to the Helper's question. Never goes to the thinker."""
    what, yn = sess["pending"], yes_no(text)
    if yn is None and sess.get("unclear", 0) == 0:
        sess["unclear"] = 1
        return _out("question", lines.SAY_YES_NO, listen=what == "password")
    if yn is None:
        yn = False  # unclear twice means no: never assume she did something (decision 10)
    if what == "router":
        if yn is False:
            return _out("question", lines.FIX_ROUTER_LATER)
        sess["pending"], sess["router_at"] = None, now
        sess["fix_at"] = sess["fix"].index("router_wait")
        sess["intro_for"] = sess["fix_at"]
        return _out("wait", lines.FIX_ROUTER_WAIT)
    # password: yes, she has it; no or unclear twice, tell her where it is written
    sess["pending"] = None
    first = lines.FIX_PASSWORD_YES if yn else lines.FIX_PASSWORD_WHERE
    s = run("wifi")
    return {**s, "say": f"{first} {s['say']}".strip()}
