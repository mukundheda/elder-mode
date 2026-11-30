"""Build 10: the DigiLocker Task, "download my Aadhaar" (Mukund, 29 Nov). Helper points, she presses. Same shape as UPI.

Rules this module enforces, whoever picks a button:
  - Helper never acts: it only returns Steps for the phone to draw (no code path taps).
  - Helper never reads, speaks, stores or sends an OTP, an Aadhaar number, a PIN or what the document says. The phone
    masks every digit run in DigiLocker before the screen leaves it; the Brain never repeats screen text in what it says
    (every line is fixed), never asks the model, never saves a DigiLocker screen.
  - The OTP box, the mobile or Aadhaar box and the PIN are hers: Helper points at the box and says "type it yourself".
  - Done only from proof: the Aadhaar document itself is open (its own screen, not the list it sits in).
  - Fixed Steps only: no thinker. A screen it does not know gets "wait", then the way back.
Signed-in screens read on his Pixel (30 Nov): Home shows the Aadhaar card under "Issued Documents" (a tappable card
whose text includes "Aadhaar Card"); the bottom bar has Home, Search, Issued, Menu (named by desc). Sign-in, OTP and
PIN screens were not seen (he was signed in): those labels are still from public help pages (decision 100).
"""
import re
from . import fix, lines, screen

APPS = {"com.digilocker.android": "DigiLocker", "app.eldermode.pretendlocker": "Pretend Locker"}
APP_ICONS = [("digilocker", "DigiLocker"), ("डिजीलॉकर", "DigiLocker"), ("pretend locker", "Pretend Locker")]

def is_app(scr):
    return (scr.get("package") or "") in APPS

def _full(n):
    return screen.norm(screen.label(n) + " " + (n.get("desc") or ""))

def _clickable(scr):
    return [n for n in screen.nodes(scr) if n.get("click")]

def _edits(scr):
    return [n for n in screen.nodes(scr) if (n.get("cls") or "").endswith("EditText")]

def _has(scr, words):
    t = screen.all_text(scr) + " | " + " | ".join(screen.norm(n.get("desc") or "") for n in screen.nodes(scr))
    return any(w in t for w in words)

def _button(scr, words, exact=False):
    """The first tappable node whose own label is one of `words` (exact) or starts with one of them."""
    for n in _clickable(scr):
        own = screen.norm(screen.label(n) or n.get("desc") or "")
        if (own in words) if exact else any(own == w or own.startswith(w + " ") for w in words):
            return n
    return None

# --------------------------------------------------------------------------- what each screen is

PIN_MARKS = ["security pin", "6 digit pin", "6-digit pin", "enter pin", "set pin", "create pin", "confirm pin", "पिन डालें",
             "सुरक्षा पिन", "mpin"]
OTP_MARKS = ["otp", "one time password", "ओटीपी", "verification code"]
SIGN_IN = ["sign in", "log in", "login", "get started", "साइन इन", "लॉग इन"]
ID_BOX = ["mobile", "aadhaar", "username", "मोबाइल", "आधार", "enter your", "phone number"]
NEXT = ["next", "continue", "submit", "verify", "sign in", "log in", "proceed", "आगे", "जमा करें", "सत्यापित करें"]
ISSUED = ["issued documents", "issued", "जारी किए गए दस्तावेज़", "जारी दस्तावेज़", "documents"]
AADHAAR = ["aadhaar card", "aadhaar", "आधार कार्ड", "आधार"]
GET_DOC = ["get document", "fetch document", "get", "दस्तावेज़ प्राप्त करें"]
SEARCH = ["search", "search documents", "खोजें", "खोज"]

def is_pin(scr):
    """The phone sends {"pin": true} from a PIN pad; or the screen asks for DigiLocker's own PIN."""
    if scr.get("pin"):
        return True
    return _has(scr, PIN_MARKS)

def is_otp(scr):
    return _has(scr, OTP_MARKS) and bool(_edits(scr))

def _filled(n):
    """A box she has typed into (the phone sends digits masked as "••••")."""
    t = (n.get("text") or "").strip()
    hint = screen.norm(n.get("desc") or "")
    return bool(t) and screen.norm(t) != hint and not any(w in screen.norm(t) for w in OTP_MARKS + ID_BOX + ["enter"])

def _aadhaar_entry(scr):
    """In a list: the tappable entry for her Aadhaar card."""
    for n in _clickable(scr):
        if any(w in _full(n) for w in AADHAAR) and "update" not in _full(n) and "link" not in _full(n):
            return n
    return None

def is_document(scr):
    """Proof: her Aadhaar itself is open. Read on his Pixel (30 Nov): the open document has no title and no Download
    button; it shows the person's details, a "QR Code" image and Share. The phone sends none of the details, only the
    controls and "doc": "aadhaar" (the masked Aadhaar number pattern was on it) or "other" (another document).
    The Pretend Locker sends the same shape. Never proof with a box to type in or a "Get Document" button.
    Build 11 (round 4): never proof from a screen the phone cut off at its node limit ("truncated"): what it left out
    may be the box to type in or the "Get Document" button."""
    if scr.get("truncated") or not is_app(scr) or is_pin(scr) or is_otp(scr) or _edits(scr) or _button(scr, GET_DOC, exact=True) is not None:
        return False
    return scr.get("doc") == "aadhaar"

# --------------------------------------------------------------------------- the Steps

def _out(kind, say, n=None, done=False):
    o = fix._out(kind, say, done=done, node=n["id"] if n else None, bounds=n.get("bounds") if n else None)
    o["source"] = "digilocker"
    return o

LOOKS = 3   # an unknown screen inside DigiLocker: wait this many looks, then the way back

def step(sess, scr):
    g = sess["goal"]
    app = APPS.get(scr.get("package") or "")
    if app and is_pin(scr):
        # Round 6 (the class of decision 109(a)): "enter your PIN" is said only on DigiLocker's own PIN pad. Another
        # app's PIN pad during this Task falls to the rule for any other app below: Home, no PIN line.
        g["pin_seen"] = True
        return _out("shy", lines.DL_PIN)
    if app and is_document(scr):
        return _out("done", lines.dl_done(sess.get("listener")), done=True)
    if app and scr.get("doc") == "other":   # another document is open: back to the list
        return _out("back", lines.DL_OTHER_DOC)

    if not app:
        for n in _clickable(scr):
            lab = screen.norm(screen.label(n) or n.get("desc") or "")
            for w, nice in APP_ICONS:
                if lab == w or lab == nice.lower():
                    return _out("tap", lines.dl_open(nice), n)
        if "launcher" in (scr.get("package") or ""):
            return _out("scroll", lines.DL_ALL_APPS)
        return _out("home", lines.GO_HOME)

    g["unknown"] = 0 if g.get("unknown") is None else g["unknown"]
    # The OTP: point at the box, she types it. Typed: point at the button that sends it.
    if is_otp(scr):
        box = _edits(scr)[0]
        if not _filled(box):
            return _out("tap", lines.DL_OTP, box)
        b = _button(scr, NEXT)
        return _out("tap", lines.DL_OTP_SEND, b) if b else _out("wait", lines.WAIT)
    # Signing in: her mobile or Aadhaar number goes in the box; she types it.
    box = next((e for e in _edits(scr) if any(w in _full(e) for w in ID_BOX)), None)
    if box is not None:
        if not _filled(box):
            return _out("tap", lines.DL_ID_BOX, box)
        b = _button(scr, NEXT)
        return _out("tap", lines.DL_ID_SEND, b) if b else _out("wait", lines.WAIT)
    b = _button(scr, SIGN_IN)
    if b is not None and not _aadhaar_entry(scr):
        return _out("tap", lines.DL_SIGN_IN, b)
    # Signed in: her Aadhaar entry, wherever it shows (home or the Issued list)
    a = _aadhaar_entry(scr)
    if a is not None:
        return _out("tap", lines.DL_AADHAAR, a)
    b = _button(scr, ISSUED)
    if b is not None:
        return _out("tap", lines.DL_ISSUED, b)
    # Not issued yet: the Aadhaar search result's "Get document"
    b = _button(scr, GET_DOC, exact=True)
    if b is not None:
        return _out("tap", lines.DL_GET, b)
    g["unknown"] += 1
    if g["unknown"] <= LOOKS:
        return _out("wait", lines.WAIT)
    g["unknown"] = 0
    return _out("back", lines.DL_BACK)
