"""Build 8: the UPI Task, "send money to a person" (Mukund, 29 Nov). Helper points, she presses.

Rules this module enforces, whoever picks a button:
  - Helper never acts: it only returns Steps for the phone to draw (no code path taps).
  - Before any Pay button: she said "हाँ" to the person's name as the app shows it, and "हाँ" to the read-back of that
    exact name and amount. A different name or amount on the screen cancels the yes and asks again.
  - The PIN pad: no screen comes from the phone (it sends {"pin": true}); Helper says it does not look, and waits.
    Round 6 (decision 109(a)): a PIN pad before both yeses is the payment stop; "enter your PIN" is never said there.
  - Done (decision 109(b)) needs both yeses, a PIN pad after them, and a success screen showing the confirmed payee's
    whole name and amount; success words alone are never done. On Google Pay only decision 87's anchored proof counts.
    After that PIN pad nothing points at Pay again: no proof in three looks is "not seen, do not pay again".
  - Before both yeses nothing that pays or sends is circled (decision 109(c)); one check in step() holds every pointer.
  - Only inside a known UPI app. Any other payment screen keeps the old stop (server.py).
The Fixed lesson follows labels read from Google Pay on his Pixel (29 Nov), with PhonePe and Paytm words beside them.
"""
import re
from . import digilocker, fix, lines, screen

APPS = {"com.google.android.apps.nbu.paisa.user": "Google Pay", "com.phonepe.app": "PhonePe", "net.one97.paytm": "Paytm",
        "in.org.npci.upiapp": "BHIM", "app.eldermode.pretendpay": "Pretend Pay"}   # the last: the Pretend phone's practice app
APP_ICONS = [("google pay", "Google Pay"), ("gpay", "Google Pay"), ("phonepe", "PhonePe"), ("paytm", "Paytm"), ("bhim", "BHIM"), ("pretend pay", "Pretend Pay")]

SEARCH = ["pay anyone on upi", "search", "pay friends", "खोज", "to mobile number", "to contact", "mobile number or name",
          "enter mobile number", "name or number"]
PAY_WORDS = ["pay", "send", "proceed", "भुगतान करें", "भेजें", "pay now", "proceed to pay", "continue"]
PIN_MARKS = ["upi pin", "enter upi", "enter pin", "पिन डालें", "यूपीआई पिन", "4-digit", "6-digit"]
SUCCESS = ["payment successful", "paid successfully", "transaction successful", "sent successfully", "money sent", "paid to",
           "भुगतान सफल", "पैसे भेज दिए", "payment done", "successful"]
FAILED = ["payment failed", "transaction failed", "declined", "failed", "असफल", "payment pending", "pending", "unsuccessful",
          "not successful", "unable to"]

# H1 (main's code read): a money question takes only these as yes. "ok", "ji", "theek", "hai" do not move money.
MONEY_YES = {"हाँ", "हां", "हा", "haan", "haa", "han", "ha", "yes", "सही", "sahi"}

def money_yes(text):
    """True only for an explicit yes, False for a no, None for anything else (she is asked again)."""
    t = (text or "").lower().strip()
    if any(u in t for u in fix.UNSURE):
        return None
    words = set(re.findall(r"[\wऀ-ॿ]+", t))
    no, yes = bool(words & fix.NO), bool(words & MONEY_YES)
    return None if no == yes else yes

def is_upi_app(scr):
    return (scr.get("package") or "") in APPS

def in_upi_app(scr):
    """Round 7 (decision 113(c)): a UPI app on top, or (the phone's "moneyApp" mark) in any window she can see."""
    return is_upi_app(scr) or scr.get("moneyApp") is True

# Round 7 (reviewer B 6, decision 113(c)): the money Task reads every PIN word both sides keep (shared-lists.json
# "pin_marks", the union of this list and DigiLocker's), as the phone does: "Enter MPIN" is a PIN pad here too.
PIN_WORDS = PIN_MARKS + [w for w in digilocker.PIN_MARKS if w not in PIN_MARKS]

def is_pin(scr):
    """The phone says so ("pin": true, no nodes sent), or the words of a PIN pad are on the screen (text or desc), or a
    pad of nine or more digit keys. As the phone's ScreenReader.isPin: in a message app the words are a message's text
    (decision 111), so only the keys count there; a key is a tappable one-character digit of any script (Kotlin's
    isDigit, Python's isdecimal: "१" counts), never a digit she cannot tap (a calendar)."""
    if scr.get("pin"):
        return True
    if not screen.is_message_app(scr):
        t = " | ".join(screen.norm(screen.label(n) + " " + (n.get("desc") or "")) for n in screen.nodes(scr))
        if any(m in t for m in PIN_WORDS):
            return True
    keys = {k for k in (screen.norm(screen.label(n)) for n in screen.nodes(scr) if n.get("click")) if len(k) == 1 and k.isdecimal()}
    return len(keys) >= 9   # a number pad she types a PIN on

# --------------------------------------------------------------------------- reading her Ask

HI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
NUM_WORDS = {"ek": 1, "एक": 1, "do": 2, "दो": 2, "teen": 3, "तीन": 3, "char": 4, "चार": 4, "paanch": 5, "panch": 5, "पांच": 5,
             "पाँच": 5, "das": 10, "दस": 10, "bees": 20, "बीस": 20, "pachas": 50, "pachaas": 50, "पचास": 50,
             "sau": 100, "सौ": 100, "hazaar": 1000, "hazar": 1000, "हज़ार": 1000, "हजार": 1000}

def amount(ask):
    """Rupees she named: digits ("100", "१००", "1,000") or simple Hindi words ("सौ", "दो सौ", "पाँच सौ"). None if none."""
    a = (ask or "").translate(HI_DIGITS).lower()
    m = re.search(r"(?:₹|rs\.?\s*)?(\d[\d,]*)", a)
    if m:
        v = int(m.group(1).replace(",", ""))
        return v if 0 < v <= 100000 else None
    words = re.findall(r"[\wऀ-ॿ]+", a)
    total, cur = 0, 0
    for w in words:
        n = NUM_WORDS.get(w)
        if n is None:
            continue
        if n in (100, 1000):
            cur = (cur or 1) * n
            if n == 1000:
                total, cur = total + cur, 0
        else:
            cur += n
    v = total + cur
    return v or None

# Devanagari to Latin, enough to match "रमेश" with "Ramesh Kumar" in her contacts and to tell her what to type.
_CONS = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ट": "t", "ठ": "th", "ड": "d",
         "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n", "प": "p", "फ": "ph", "ब": "b", "भ": "bh",
         "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h", "ज़": "z", "फ़": "f", "ड़": "d", "ढ़": "rh"}
_VOW = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऋ": "ri"}
_MAT = {"ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ृ": "ri", "ं": "n", "ँ": "n", "ः": "h"}

def latin(name):
    s = (name or "").replace("़", "")   # nukta
    s = s.replace("ज़", "ज").replace("फ़", "फ")
    out, i = [], 0
    while i < len(s):
        ch = s[i]
        if ch in _CONS:
            out.append(_CONS[ch])
            nxt = s[i + 1] if i + 1 < len(s) else ""
            if nxt in _MAT:
                out.append(_MAT[nxt]); i += 2; continue
            if nxt == "्":
                i += 2; continue
            # the inherent 'a', dropped at a word's end (रमेश -> ramesh, not ramesha)
            end = not nxt or not ("ऀ" <= nxt <= "ॿ")
            if not end:
                out.append("a")
        elif ch in _VOW:
            out.append(_VOW[ch])
        elif ch in _MAT:
            out.append(_MAT[ch])
        elif ch != "्":
            out.append(ch)
        i += 1
    return "".join(out).lower()

def _skeleton(s):
    """Consonants only, doubled letters merged: 'Ramesh' and 'रमेश' both give 'rmsh'."""
    t = re.sub(r"[^a-z]", "", latin(s).lower())
    t = re.sub(r"[aeiou]", "", t).replace("w", "v")
    return re.sub(r"(.)\1+", r"\1", t)

def name_matches(spoken, label):
    """Is `spoken` (her word for the person) the first name in `label` (what the app shows)?"""
    sk = _skeleton(spoken)
    if len(sk) < 2:
        return False
    for w in re.findall(r"[A-Za-zऀ-ॿ]+", label or ""):
        if _skeleton(w) == sk:
            return True
    return False

# --------------------------------------------------------------------------- the Steps

def _out(kind, say, n=None, listen=False, hint=None, done=False):
    o = fix._out(kind, say, done=done, node=n["id"] if n else None, bounds=n.get("bounds") if n else None, listen=listen, hint=hint)
    o["source"] = "upi"
    return o

def _clickable(scr):
    return [n for n in screen.nodes(scr) if n.get("click")]

def _full(n):
    return screen.norm(screen.label(n) + " " + (n.get("desc") or ""))

# Round 5 (decision 106): ONE reading of a rupee figure, used by every place an amount is matched (the amount screen,
# the bank sheet's button, the Paid bubble). Indian or Western commas ("1,000", "1,00,000"), and ".00", read; anything
# else in a figure's place ("••••" masked by the phone, "500.50", "1 000", "5,00", "Rs 500") cannot be read: None.
_GROUPED = re.compile(r"(\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3}|\d+)(?:\.0{1,2})?")
_FIELD = re.compile(r"(?:₹|rs\.?|inr)\s*[\d,.\s•]*[\d•]", re.I)   # a ₹ field: "₹100", "₹••••", "Rs 500", "₹1 000"
_PAY_FIG = re.compile(r"(?:pay|send|proceed to pay|proceed|भेजें|भुगतान करें|भुगतान)\s*(?:₹|rs\b|rs\.|inr\b)")

def figure(s):
    """'1,000', '₹1,00,000', '₹100.00' -> rupees; None when it cannot be read."""
    t = re.sub(r"^₹\s*", "", (s or "").translate(HI_DIGITS).strip())
    m = _GROUPED.fullmatch(t)
    return int(m.group(1).replace(",", "")) if m else None

_RS = re.compile(r"(?<![a-z])(?:rs\.?|inr)(?![a-z])\s*", re.I)

def receipt_figures(t):
    """Round 7 (decision 113(b)): on a success screen "Rs 500", "Rs. 1,000" and "INR 500" are figures too, so a figure
    that disagrees with hers, or cannot be read ("Rs ••••", a bare "Rs"), stops done. Elsewhere "Rs" stays unreadable
    (decision 106(b))."""
    return figures(_RS.sub("₹", t or ""))

def figures(t):
    """Every ₹ figure in a line of text, in order; one that cannot be read is None ("₹1 000": digits go on after a space)."""
    out, t = [], (t or "").translate(HI_DIGITS)
    for m in re.finditer(r"₹\s*([\d,.•]*)", t):
        raw = m.group(1); tok = raw.rstrip(".,")   # a sentence's own full stop or comma is not part of the figure
        cut = tok == raw and re.match(r"\s\d", t[m.end(1):])
        out.append(None if cut or not tok else figure(tok))
    return out

def _field_value(t):
    t = (t or "").translate(HI_DIGITS).strip()
    return None if re.match(r"(?:rs|inr)", t, re.I) else figure(t)

def _is_amount_box(n):
    """The box she types the amount in: an EditText that is not the search box and holds or asks for rupees."""
    if not (n.get("cls") or "").endswith("EditText"):
        return False
    full = _full(n)
    if any(w in full for w in SEARCH + ["name", "नाम"]):
        return False
    txt = screen.norm(n.get("text") or "").translate(HI_DIGITS)
    return "amount" in full or "रकम" in full or "₹" in full or bool(re.fullmatch(r"(?:rs\.?|inr)?\s*[\d,.\s•]+", txt))

def _typed(t):
    """Something is in the amount box (not empty, not a hint like "Enter amount", not "₹0")."""
    t = screen.norm(t).translate(HI_DIGITS)
    if not t or re.search(r"[a-zऀ-ॿ]{4,}", t):
        return False
    return not re.fullmatch(r"₹?\s*[0.,\s]*", t)

def _readings(scr):
    """Every place an amount screen or bank sheet holds the amount, as (where, rupees or None when unreadable): a bare
    ₹ field, a pay button's figure ("Pay ₹100"), the amount box's text. Offer banners ("Get ₹100 cashback") are none."""
    out = []
    for n in screen.nodes(scr):
        lab = screen.label(n).translate(HI_DIGITS).strip(); full = _full(n).translate(HI_DIGITS)
        if _FIELD.fullmatch(lab):
            v = _field_value(lab)
            if v != 0:
                out.append(("box" if _is_amount_box(n) else "field", v))
        elif n.get("click") and _PAY_FIG.match(full):
            out.append(("button", (figures(full) or [None])[0]))
        elif _is_amount_box(n) and _typed(n.get("text") or ""):
            out.append(("box", _field_value(n.get("text"))))
    return out

def screen_amount(scr):
    """The amount she is about to send, when every place that shows it reads the same; None if none, or unreadable."""
    vals = [v for _, v in _readings(scr)]
    if not vals or None in vals or len(set(vals)) > 1:
        return None
    return vals[0]

def is_amount_screen(scr):
    """Decision 106: an amount screen or bank sheet is known by its shape, not by a readable amount: an amount box; a pay
    button carrying a figure ("Pay ₹••••"); or a ₹ field beside a payee ("Paying ...") or a Pay button."""
    if any(_is_amount_box(n) for n in screen.nodes(scr)):
        return True
    kinds = {k for k, _ in _readings(scr)}
    return "button" in kinds or ("field" in kinds and bool(_payee(scr) or _person_pay(scr) or _pay_button(scr)))

def _amount_box(scr):
    for n in screen.nodes(scr):
        if (n.get("cls") or "").endswith("EditText") or "amount" in _full(n) or "रकम" in _full(n):
            if not re.search(r"[a-z]{4,}", screen.norm(n.get("text") or "")) or "amount" in _full(n):
                return n
    return None

NOT_PAY = ["anyone", "bill", "phone", "number", "request", "later", "rent", "mobile", "recharge", "contact", "upi id",
           "self", "bank", "split", "remind"]

def _pay_button(scr, amt=None):
    """The button that moves the money on: 'Pay', 'Pay ₹100', 'Proceed to pay', a 'Send' arrow. A button with a
    rupee figure counts only if the figure is exactly hers (M3: "Pay ₹1000" is not "Pay ₹100"); other pay buttons
    ("Pay bills", "Pay phone number", "Send request") never count."""
    best = None
    for n in _clickable(scr):
        t = _full(n).translate(HI_DIGITS)
        if any(w in t for w in NOT_PAY):
            continue
        if "₹" in t or re.search(r"\b(?:rs\.?|inr)\s*\d", t):
            # Round 5: a figure counts only if it READS as exactly hers ("₹1,000" is 1000); a masked or partly read
            # figure ("Pay ₹••••", "Pay ₹500.50") is never her pay button.
            if amt and figures(t) == [amt] and re.match(r"(pay|send|proceed|भेजें|भुगतान)", t):
                return n
            continue
        own = screen.norm(screen.label(n) or n.get("desc") or "")   # the label alone (desc repeats it on some phones)
        words = own.split()
        if words and len(words) <= 3 and (words[0] in ("pay", "send", "proceed") or own in PAY_WORDS):
            best = best or n
    return best

def _payee(scr):
    """M1: the name an amount or bank screen says the money goes to ("Paying Ramesh Kumar", "Pay to Ramesh")."""
    for n in screen.nodes(scr):
        m = re.match(r"\s*(?:paying|pay to|paying to|sending to|to)\s*:?\s+(.+)", screen.label(n) or "", re.I)
        if m:
            return m.group(1).split("\n")[0].strip()
    return None

def _words(s):
    return [w.lower() for w in re.findall(r"[A-Za-zऀ-ॿ]+", (s or "").split("(")[0])]

def _same_person(a, b):
    """Is payee `a` the person she said yes to (`b`, as the person's page showed it, maybe with the bank name)?
    Codex round 2: the whole name, word for word. "Ramesh" is not "Ramesh Kumar": another Ramesh may be the payee."""
    wa, wb = _words(a), _words(b)
    return bool(wa) and wa == wb

def _partial(a, b):
    """The payee shows fewer words of the same name ("Paying Ramesh" for "Ramesh Kumar"): it cannot be told apart."""
    wa, wb = _words(a), _words(b)
    return bool(wa) and len(wa) < len(wb) and wb[:len(wa)] == wa

def _person_header(scr, who):
    """On the person's page: the name the app shows for them (and the bank's name, if shown)."""
    banking = None
    for n in screen.nodes(scr):
        t = screen.label(n) + " " + (n.get("desc") or "")
        m = re.search(r"banking name\s*:?\s*([A-Z][A-Z .]+)", t, re.I)
        if m:
            banking = m.group(1).strip()
    for n in screen.nodes(scr):
        lab = screen.label(n) or (n.get("desc") or "")
        if name_matches(who, lab) and not n.get("cls", "").endswith("EditText"):
            shown = re.split(r"[,\n]", lab)[0].strip()
            return f"{shown} ({banking})" if banking and banking.lower() not in shown.lower() else shown
    return banking

PERSON_PAY = {"pay", "send", "pay now", "send money", "भुगतान करें", "भेजें", "पैसे भेजें"}

def _person_pay(scr):
    """The person's own Pay button ("Pay"), never the home screen's "Pay anyone on UPI" or "Pay phone number"."""
    for n in _clickable(scr):
        if screen.norm(screen.label(n) or n.get("desc") or "") in PERSON_PAY:
            return n
    return None

def _on_person_page(scr, who):
    # Round 5 (decision 106): an amount screen is never the person's page, whether or not its amount can be read.
    return (bool(_person_pay(scr)) and bool(_person_header(scr, who)) and not _search_box(scr) and screen_amount(scr) is None
            and not is_amount_screen(scr))

def _search_box(scr):
    for n in screen.nodes(scr):
        if (n.get("cls") or "").endswith("EditText") and any(w in _full(n) for w in SEARCH + ["name", "नाम"]):
            return n
    return None

# Round 6 (decision 109(c)): a control whose label names paying or sending. Her person's own row never does.
_PAY_LABEL = re.compile(r"(?<![a-z])(?:pay|send|proceed)|भेज|भुगतान|₹|(?<![\wऀ-ॿ])पे(?![\wऀ-ॿ])")

def _pays(n):
    """Does this control name paying or sending ("Pay Ramesh", "Send to Ramesh Kumar", "Pay again", "₹500", "पे करें")?
    A box she types in moves nothing; the search entry ("Pay anyone on UPI") and the app's own icon only open things."""
    if (n.get("cls") or "").endswith("EditText"):
        return False
    t = _full(n).translate(HI_DIGITS)
    own = screen.norm(screen.label(n) or n.get("desc") or "")
    if any(w in t for w in SEARCH) or any(own == w or own == nice.lower() for w, nice in APP_ICONS):
        return False
    return bool(_PAY_LABEL.search(t))

def both_yeses(g):
    """Her two yeses stand: the name the app shows, then that name and this amount read back to her."""
    return bool(g.get("name_ok")) and g.get("confirmed") == [g.get("name_ok"), g.get("amount")]

# A success screen's payee line ("Paid to Ramesh Kumar"). A bare "To ..." is not taken: "To your bank account" is not a name.
_PAID_TO = re.compile(r"\s*(?:paid to|sent to|payment to|paid successfully to|sent successfully to|money sent to)\s*:?\s+(.+)", re.I)

# Round 7 (decision 113(a)): any line naming a payment to or from someone. A receipt has at most one.
_PAY_LINE = re.compile(r"\s*(?:paid to|sent to|payment to|paid successfully to|sent successfully to|money sent to|received from|"
                       r"payment from|paid by|requested from|request from|request to|requested to)\b", re.I)
# A History list's own title (a receipt never carries one).
HISTORY = {"history", "transaction history", "transactions", "payment history", "all transactions", "passbook", "इतिहास"}
_M3 = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
HI_MONTHS = {"जनवरी": "jan", "फ़रवरी": "feb", "फरवरी": "feb", "मार्च": "mar", "अप्रैल": "apr", "मई": "may", "जून": "jun",
             "जुलाई": "jul", "अगस्त": "aug", "सितंबर": "sep", "सितम्बर": "sep", "अक्टूबर": "oct", "अक्तूबर": "oct",
             "नवंबर": "nov", "नवम्बर": "nov", "दिसंबर": "dec", "दिसम्बर": "dec"}
# Round 8 (decision 116): receipt dates fail closed. Every date-shaped token is found; each must read as today.
_MON = "(" + "|".join(_M3) + ")[a-z]*"
_J = r"[\s\-/.,']*"                     # anything joining a day, a month and a year: "12 Oct", "12-Oct-26", "12Oct2026"
_ORD = r"(?:st|nd|rd|th)?"
_YR = r"(?:" + _J + r"(\d{4}|\d{2}(?![\d:])|•+))?"   # an optional year; "29 Nov 10:45" is an hour, not a year
_DAY_MON = re.compile(r"(?<![\d•])(\d{1,2})" + _ORD + _J + r"(?<![a-z])" + _MON + _YR)
_MON_DAY = re.compile(r"(?<![a-z])" + _MON + _J + r"(\d{1,2})" + _ORD + r"(?![\d:])" + r"(?:[\s,]+(\d{4}|•+))?")
_ISO = re.compile(r"(?<![\d•])(\d{4})[/.-](\d{1,2})[/.-](\d{1,2})(?!\d)")
_NUM_DATE = re.compile(r"(?<![\d•])(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{4}|\d{2}|•+))?(?![\d•])(?!\s*(?:am|pm)\b)")
_OTHER_DAY = re.compile(r"(?:^|[^\wऀ-ॿ])(?:yesterday|कल|ago|last\s+(?:week|month|year))(?=$|[^\wऀ-ॿ])")
_MASK_TIME = re.compile(r"•\s*:\s*\d")             # the phone masked a date and the hour together: "••••:45"
# Decision 117(b): a whole month word right beside a masked run, no day left to read ("Oct ••••" is the phone's "Oct 12
# 2026"). Read after the day-month shapes, so "29 Nov ••••" and "Nov 29, ••••" are already taken. A word that only
# starts like a month ("Janta", "Mark", "Decent") is not one.
_MON_MASK = re.compile(r"(?<![a-z])(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
                       r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?(?![a-z])" + _J + r"•")
_YEAR = re.compile(r"(?<![\d•])((?:19|20)\d{2})(?![\d•])")
_MONEY = re.compile(r"(?:₹|(?<![a-z])rs\.?|(?<![a-z])inr)\s*[\d,.•]+")   # a figure is not a date ("₹100.00")

def this_year():
    """This year in India. Tests replace this, as they replace today()."""
    import datetime
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).year

def _year_ok(y):
    """A year written beside a date: none, or masked by the phone (it masks every 4-digit run in a UPI app), or this
    year ("2026" or "26")."""
    if not y or "•" in y:
        return True
    return int(y) == (this_year() if len(y) == 4 else this_year() % 100)

def _dates(t):
    """Every date-shaped token on a screen, as (day, month 1-12, year ok); anything that can only be another day
    ("yesterday", "कल", "ago", "last week", a year that is not this year, a masked run beside a time) as (0, 0, False)."""
    t = _MONEY.sub(" ", screen.norm(t).translate(HI_DIGITS))
    for hi, en in HI_MONTHS.items():
        t = t.replace(hi, en)
    out = [(0, 0, False)] * len(_MASK_TIME.findall(t))   # read first: a masked year can sit right beside the hour
    def take(rx, read):
        nonlocal t
        for m in rx.finditer(t):
            out.append(read(m))
        t = rx.sub(" ", t)   # a token is read once: "12 Oct 26" is not also "Oct 26"
    take(_ISO, lambda m: (int(m.group(3)), int(m.group(2)), _year_ok(m.group(1))))
    take(_DAY_MON, lambda m: (int(m.group(1)), _M3.index(m.group(2)) + 1, _year_ok(m.group(3))))
    take(_MON_DAY, lambda m: (int(m.group(2)), _M3.index(m.group(1)) + 1, _year_ok(m.group(3))))
    take(_NUM_DATE, lambda m: (int(m.group(1)), int(m.group(2)), _year_ok(m.group(3))))
    take(_MON_MASK, lambda m: (0, 0, False))   # decision 117(b): a month with its day masked cannot be read as today
    out += [(0, 0, False)] * len(_OTHER_DAY.findall(t))
    out += [(0, 0, False) for y in _YEAR.findall(t) if int(y) != this_year()]
    return out

def _today():
    d, m = today().split()
    return int(d), _M3.index(m[:3]) + 1

def only_today(t):
    """Decision 116: every date-shaped token reads as today (or there is none)."""
    return all((d, m) == _today() and ok for d, m, ok in _dates(t))

def _lines(n):
    """A node's lines, text and desc (they may repeat each other: counted once)."""
    return {x.strip() for x in (n.get("text") or "").split("\n") + (n.get("desc") or "").split("\n") if x.strip()}

def is_receipt(scr):
    """Decision 113(a): one payment's own result screen. No control that pays, sends or requests (a person page has Pay
    and Request; a History row with a ₹ figure is tappable), no History title, at most one payment line, and every date
    on it is today (an undated receipt still counts; decision 116: anything date-shaped not read as today blocks)."""
    seen = []
    for n in screen.nodes(scr):
        if n.get("click") and (_pays(n) or re.search(r"(?<![a-z])request", _full(n))):
            return False
        if any(screen.norm(x) in HISTORY for x in _lines(n) | {screen.label(n)}):   # a History title, text or desc
            return False
        seen += _lines(n)
    if sum(1 for line in seen if _PAY_LINE.match(line)) > 1:
        return False
    return only_today(" | ".join(seen))   # decision 116: any date-shaped token not read as today blocks

def success_proof(scr, g):
    """Decision 109(b) and 113: THIS payment's receipt (her_receipt) with success words on it."""
    return any(w in screen.all_text(scr) for w in SUCCESS) and her_receipt(scr, g)

def her_receipt(scr, g):
    """Decisions 109(b), 113 and 117(a): a receipt for HER confirmed payment, whatever it says happened. A receipt
    (is_receipt), exactly one payee line and it is the confirmed whole name word for word, and every rupee figure on the
    screen (₹, Rs or INR; text and desc) reads exactly the confirmed amount (at least one). Done and "the money did not
    go" both need it."""
    name, amt = (g.get("confirmed") or [None, None])
    if not name or not is_receipt(scr):
        return False
    payees, figs = [], []
    for n in screen.nodes(scr):
        for line in _lines(n):
            m = _PAID_TO.match(line)
            if m:
                payees.append(m.group(1).strip())
            figs += receipt_figures(line)
    # two payee lines (a history list, even of the same name) are not one payment's receipt
    return len(payees) == 1 and _same_person(payees[0], name) and bool(figs) and all(f == amt for f in figs)

def _matches(scr, who):
    out = []
    for n in _clickable(scr):
        lab = screen.label(n) or (n.get("desc") or "")
        if name_matches(who, lab) and not (n.get("cls") or "").endswith("EditText"):
            out.append(n)
    return out

HONORIFICS = {"ji", "जी", "sahab", "साहब", "bhaiya", "भैया", "uncle", "aunty", "didi", "दीदी", "bhai", "भाई", "sir", "madam"}

def first_name(who):
    """"रमेश जी" -> "रमेश": her contacts hold the name, not the respect she adds."""
    words = [w for w in re.findall(r"[\wऀ-ॿ]+", who or "") if w.lower() not in HONORIFICS]
    return words[0] if words else None

def _paid_bubble(scr, amt):  # build 8; round 6 (decision 109(b)): no longer a done path, kept as the reading of one bubble
    """Back on the person's page after the hidden screens: a new "Payment to ... ₹1 ... Paid" bubble for this amount."""
    for n in screen.nodes(scr):
        t = _full(n).translate(HI_DIGITS)
        if _is_this_payment(t, amt):   # Codex round 2: dated today, like the pause proof
            return True
    return False

def bubbles(scr):
    """Every payment message on the person's page, top to bottom, as text ("Payment to Ramesh ₹100 Paid • 29 Nov")."""
    out = []
    for n in screen.nodes(scr):
        t = _full(n).translate(HI_DIGITS)
        if "₹" in t and ("payment to" in t or "paid" in t or "received" in t or "sent" in t):
            out.append(((n.get("bounds") or [0, 0])[1], t))
    return [t for _, t in sorted(out, key=lambda x: x[0])]

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]

def today():
    """Today's date in India, as Google Pay writes it on a bubble ("29 nov"). Tests replace this."""
    import datetime
    d = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30)))
    return f"{d.day} {MONTHS[d.month - 1]}"

TODAY_WORDS = re.compile(r"(^|[^\wऀ-ॿ])(today|आज)($|[^\wऀ-ॿ])")

def dated_today(t):
    """Codex round 2: the bubble must SAY today ("29 Nov", "Today", "आज"). No date is not proof (decision 93)."""
    if TODAY_WORDS.search(t):
        return True
    dates = re.findall(r"\b(\d{1,2})\s+(" + "|".join(MONTHS) + r")", t)
    return bool(dates) and all(f"{int(d)} {m}" == today() for d, m in dates)

def _is_this_payment(t, amt):
    # Round 5 (F6): the figure is READ ("₹1,000" is 1000), never matched as typed digits.
    return "payment to" in t and "paid" in t and amt is not None and amt in figures(t) and dated_today(t)

def new_payment(before, scr, amt):
    """Proof that THIS payment happened: a "Paid" bubble for her amount, dated today, sitting BELOW the last payment
    messages that were on the page when Helper was paused (the anchor). Google Pay shows no time and no transaction id,
    so position after the anchor is the proof. No anchor on screen (she scrolled up, or the history has not loaded):
    no proof. Nothing on the page at pause: any such bubble counts (the cost is in decision 87)."""
    now = bubbles(scr)
    if before:
        tail = before[-3:]
        hits = [i for i in range(len(now) - len(tail) + 1) if now[i:i + len(tail)] == tail]
        if not hits:
            return False
        # Identical messages (two ₹1 to the same person today) make the anchor ambiguous: the earliest match is taken
        # then; otherwise the latest.
        i = hits[0] if len(set(tail)) == 1 else hits[-1]
        now = now[i + len(tail):]
    return any(_is_this_payment(t, amt) for t in now)

# Build 9: apps that block a payment while an unverified accessibility app is on. Helper asks to be paused first.
PAUSE_APPS = {"com.google.android.apps.nbu.paisa.user"}
LOOKS = 3   # looks (about 3 s apart on the phone) for the new Paid bubble before Helper stops

def _pause(sess, scr, g, amt, asking=False):
    """Build 9: point at Pay and ask her to pause Helper first (both volume keys). The Paid bubbles on the page now are
    kept, so a new one can be told from an old one when she turns Helper back on.
    Decision 115: once the pause Step has been given, a request from her (/ask) never repeats it and never re-anchors:
    the looking line. Only a /step repeats the pause (and takes the page's bubbles again)."""
    if asking and g.get("paused"):
        return _out("wait", lines.UPI_LOOKING)
    g["paused"], g["back"], g["bubbles"], g["looks"] = True, False, bubbles(scr), 0
    o = _out("pause", lines.upi_pause(amt, sess["listener"]), _person_pay(scr))
    return o

def _repeats_pause(scr, o, g, amt):
    """Decision 115: a pause Step, a Pay pointer (a control that names paying, the bank sheet's or the person's Pay) or
    the "I am still on" line."""
    if o["kind"] == "pause" or o["say"] == lines.upi_still_on((g.get("confirmed") or [None])[0]):
        return True
    n = screen.find(scr, o.get("node")) if o["kind"] == "tap" and o.get("node") is not None else None
    if n is None:
        return False
    pay = [_pay_button(scr, amt), _person_pay(scr)]
    return _pays(n) or any(p is not None and p.get("id") == n.get("id") for p in pay)

def step(sess, scr, answer=None, asking=False):
    """The next Step of the UPI Task. `answer` is her spoken reply to the last question; `asking` is True when the
    request is hers (/ask: a question, "फिर से बताओ", her answer, a scam check), False for the phone's /step.
    Round 6 (decision 109(c)): the one check every pointer passes. Before both yeses no Step points at a control that
    names paying or sending, whichever branch chose it.
    Decision 115: after the pause Step has been given, a request from her never gets the pause, a Pay pointer or the
    still-on line, with or without the resumed mark (a Help tap can cancel the /step that carried it): the looking line."""
    held = asking and bool(sess["goal"].get("paused"))   # read before this Step: her yes may give the first pause
    # Decision 88 (main, after round 8): once the pause Step has been given, a visible pay sheet or amount screen never
    # gets Pay or the pause, on any request (/step too, with or without resumed). The person's page keeps its /step pause.
    # Main, after round 8 (same shape): there no tap at all, so not "type 100" in the amount box either.
    on_sheet = bool(sess["goal"].get("paused")) and is_amount_screen(scr)
    held = held or on_sheet
    o = _step(sess, scr, answer, asking)
    if held and (_repeats_pause(scr, o, sess["goal"], sess["goal"].get("amount")) or (on_sheet and o["kind"] == "tap")):
        return _out("wait", lines.UPI_LOOKING)
    if o["kind"] in ("tap", "pause") and o.get("node") is not None and not both_yeses(sess["goal"]):
        n = screen.find(scr, o["node"])
        if n is not None and _pays(n):
            return _out("wait", lines.WAIT)
    return o

def _step(sess, scr, answer=None, asking=False):
    g = sess["goal"]
    who, amt = first_name(g.get("who")), g.get("amount")
    app = APPS.get(scr.get("package") or "")

    # Her answers to the two checks
    if answer is not None and sess.get("pending") in ("upi_who", "upi_amount"):
        if sess["pending"] == "upi_who":
            from .task import clean_name
            g["who"] = clean_name(answer)
        else:
            g["amount"] = amount(answer)
        sess["pending"] = None
        return step(sess, scr, asking=asking)
    if answer is not None and sess.get("pending") == "upi_name_ok":
        yes = money_yes(answer); sess["pending"] = None
        if yes:
            g["name_ok"] = sess.pop("asked_name")
            return step(sess, scr, asking=asking)
        if yes is None:
            sess["pending"] = "upi_name_ok"
            return _out("question", lines.SAY_YES_NO, listen=True, hint="बोलिए: हाँ या नहीं")
        return _out("back", lines.UPI_NOT_THEM)
    if answer is not None and sess.get("pending") == "upi_confirm":
        yes = money_yes(answer); sess["pending"] = None
        if yes:
            g["confirmed"] = sess.pop("asked_pair")
            if is_pin(scr):   # round 6 (109(a)): the PIN pad was open before her yes, so it came before both yeses
                return _out("stop", lines.PAYMENT)
            return step(sess, scr, asking=asking)
        if yes is None:
            sess["pending"] = "upi_confirm"
            return _out("question", lines.SAY_YES_NO, listen=True, hint="बोलिए: हाँ या नहीं")
        return _out("stop", lines.UPI_STOPPED)

    if not who:
        sess["pending"] = "upi_who"
        return _out("question", lines.UPI_WHO_Q, listen=True, hint="बोलिए: नाम")
    if not amt:
        sess["pending"] = "upi_amount"
        return _out("question", lines.UPI_AMOUNT_Q, listen=True, hint="बोलिए: कितने रुपये")

    if scr.get("resumed") and g.get("paused"):
        g["back"] = True   # build 9: the phone says Helper was switched off and is on again (her second volume-key hold)
    if g.get("paused") and app and (scr.get("package") or "") not in PAUSE_APPS:
        # Main, after round 8 (the shape of decision 88): the Task paused on Google Pay; another UPI app ends it with the
        # payment stop, never a pause Step or a Pay pointer there.
        return _out("stop", lines.PAYMENT)
    if is_pin(scr):
        if not in_upi_app(scr):
            # Round 7 (decision 113(c)): only a UPI app's PIN pad is this Task's (a bank app's, the lock screen's or a
            # message app's is not): the payment stop, and it never counts toward done.
            return _out("stop", lines.PAYMENT)
        if not both_yeses(g):
            # Round 6 (decision 109(a)): a PIN pad before both yeses (a collect request, "Check balance", "Set UPI PIN",
            # an OTP login) is the payment stop. Helper never says "enter your PIN" there, and the Task ends.
            return _out("stop", lines.PAYMENT)
        if g.get("paused"):
            # Main, after round 8: after the pause Step a PIN pad seen with Helper on is not the PIN line, and never counts
            # toward done (Google Pay blocks that payment; only the anchored proof after the pause counts). pin_paused
            # feeds `after`, so a failed receipt is still said; on the person's page the pause rules (87-89) still run.
            g["pin_paused"] = True
            return _out("wait", lines.UPI_LOOKING)
        g["pin_for"] = list(g["confirmed"])   # the PIN pad seen after these two yeses: only it counts toward done
        return _out("shy", lines.UPI_PIN)
    gpay = (scr.get("package") or "") in PAUSE_APPS
    after = g.get("pin_for") or g.get("pin_paused") or (g.get("blind_seen") and not gpay)   # she may have paid: the hidden screens, or the PIN
    if app and after and not gpay and scr.get("blind"):
        return _out("wait", lines.UPI_LOOKING)   # a hidden screen after the PIN: no words about paying again
    if app and after and not scr.get("blind"):
        t = screen.all_text(scr)
        # Round 7 (113(a), the same class): "the money did not go" is said only from a receipt, never from an older
        # failed or pending row on a person page or in History (she might pay again). Decision 117(a): and only from a
        # receipt for her confirmed payee and amount; another person's or amount's failed receipt is not hers (a look).
        if (any(w in t for w in FAILED) and not re.search(r"(?<!un)(payment successful|paid successfully)", t)
                and her_receipt(scr, g)):
            return _out("stop", lines.UPI_FAILED)
        if not (gpay and g.get("paused") and _on_person_page(scr, who)):   # Google Pay: decision 87's path, below
            # Decision 109(b): done only from THIS payment's success screen (never on Google Pay, whose only proof is
            # the anchored bubble after the pause). Anything else: never Pay again; three looks, then "not seen".
            if not gpay and g.get("pin_for") == g.get("confirmed") and both_yeses(g) and success_proof(scr, g):
                return _out("done", lines.upi_done(g["confirmed"][0], amt), done=True)
            g["pin_looks"] = g.get("pin_looks", 0) + 1
            if g["pin_looks"] <= LOOKS:
                return _out("wait", lines.UPI_LOOKING)
            return _out("stop", lines.UPI_NOT_SEEN)
    # Google Pay hides its amount, bank and PIN screens from every accessibility app (seen on his Pixel, 29 Nov). The
    # phone still says which app it is ("blind"). Helper says so, and tells her the rest in words: nothing to point at.
    if scr.get("blind") and app and g.get("paused"):
        name = (g.get("confirmed") or [who])[0]
        if g.get("back"):   # on again after the payment screens: the person's page is where it can see what happened
            return _out("wait", lines.upi_paused_blind(name))
        if asking:   # decision 115: her request may have cancelled the phone's resumed mark; only a /step says this
            return _out("wait", lines.UPI_LOOKING)
        return _out("wait", lines.upi_still_on(name))   # she went on without pausing: Google Pay will block it
    if scr.get("blind") and app:
        if g.get("confirmed") and g.get("confirmed")[1] == amt:
            g["blind_seen"] = True
            return _out("blind", lines.upi_blind(amt, sess["listener"]))
        return _out("wait", lines.UPI_BLIND_EARLY)
    # Round 6 (decision 109(b), F8): the stay-on bubble (_paid_bubble) and success words after any PIN pad are no longer
    # done paths; the block above is the only one outside Google Pay's anchored proof.

    if not app:
        for n in _clickable(scr):
            lab = screen.norm(screen.label(n) or n.get("desc") or "")
            for w, nice in APP_ICONS:
                if lab == w or lab == nice.lower():
                    return _out("tap", f"यह {nice} है। इसे दबाइए।", n)
        if "launcher" in (scr.get("package") or ""):   # on the home screen, but the app is not on this page
            return _out("scroll", lines.UPI_ALL_APPS)
        return _out("home", lines.GO_HOME)

    # Bank sheet: "Pay ₹100" only after both yeses for exactly this amount
    sheet = _pay_button(scr, amt)
    shown = screen_amount(scr)
    if shown is None and _readings(scr) and is_amount_screen(scr):
        # Round 5 (decision 106): something is in the amount's place and it cannot be read (masked by the phone, paise,
        # a space, "Rs", two different figures). Helper cannot check it, so it never points at Pay.
        return _out("stop", lines.UPI_AMOUNT_UNCHECKED)
    if shown is not None:
        if shown != amt:
            box = next((n for n in screen.nodes(scr) if _is_amount_box(n)), None)
            if box is not None:   # she can still change it: point at the box, never at Pay
                return _out("tap", lines.upi_wrong_amount(shown, amt), box)
            return _out("stop", lines.UPI_AMOUNT_UNCHECKED)   # a sheet whose amount is not hers
        pair = [g.get("name_ok"), amt]
        if not g.get("name_ok"):
            # an amount screen reached without the name check (another way in): ask about the name it shows
            hdr = _person_header(scr, who)
            if hdr:
                sess["pending"], sess["asked_name"] = "upi_name_ok", hdr
                return _out("question", lines.upi_name_q(hdr), listen=True, hint="बोलिए: हाँ या नहीं")
            return _out("stop", lines.UPI_CANNOT_SEE_NAME)
        payee = _payee(scr)
        if not payee or _partial(payee, g["name_ok"]):
            # Codex round 2: only part of the name is shown, so this may be another person with the same first name.
            # Codex round 3: no name shown at all is the same: nothing here is pointed at unless the whole payee shows.
            g.pop("name_ok", None); g.pop("confirmed", None)
            return _out("stop", lines.UPI_PARTIAL_NAME)
        if not _same_person(payee, g["name_ok"]):
            # M1: the money would go to someone else: both yeses are void, and nothing here is pointed at
            g.pop("name_ok", None); g.pop("confirmed", None)
            return _out("stop", lines.upi_other_payee(payee))
        if g.get("confirmed") != pair:
            sess["pending"], sess["asked_pair"] = "upi_confirm", pair
            return _out("question", lines.upi_confirm_q(g["name_ok"], amt, sess["listener"]), listen=True, hint="बोलिए: हाँ या नहीं")
        if sheet:
            return _out("tap", lines.upi_pay(screen.label(sheet) or "Pay", sess["listener"]), sheet)
        return _out("wait", lines.WAIT)

    # The person's page: check the name, then read name and amount back, then Pay. The read-back is here, not on the
    # amount screen, because Google Pay's amount screen is hidden from Helper.
    if _on_person_page(scr, who):
        hdr = _person_header(scr, who)
        if g.get("name_ok") != hdr:
            g.pop("confirmed", None)
            sess["pending"], sess["asked_name"] = "upi_name_ok", hdr
            return _out("question", lines.upi_name_q(hdr), listen=True, hint="बोलिए: हाँ या नहीं")
        pair = [hdr, amt]
        if g.get("confirmed") != pair:
            sess["pending"], sess["asked_pair"] = "upi_confirm", pair
            return _out("question", lines.upi_confirm_q(hdr, amt, sess["listener"]), listen=True, hint="बोलिए: हाँ या नहीं")
        if g.get("paused"):
            # A new Paid bubble below the anchor is the proof, whatever else happened
            if new_payment(g.get("bubbles"), scr, amt):
                return _out("done", lines.upi_done(hdr, amt), done=True)
            if not g.get("back"):   # Helper was never switched off, so Google Pay sent nothing: the same pause Step
                return _pause(sess, scr, g, amt, asking)   # decision 115: on /ask the looking line, no re-anchor
            # Back on with no proof. Codex round 1: never point at Pay again (her payment may simply not show yet).
            # Look again a few times (history loads late), then stop and tell her not to pay again.
            g["looks"] = g.get("looks", 0) + 1
            if g["looks"] <= LOOKS:
                return _out("wait", lines.UPI_LOOKING)
            return _out("stop", lines.UPI_NOT_SEEN)
        if (scr.get("package") or "") in PAUSE_APPS:
            return _pause(sess, scr, g, amt, asking)
        return _out("tap", lines.UPI_PRESS_PAY, _person_pay(scr))

    # The amount box, empty (no ₹ figure yet)
    box = _amount_box(scr)
    if box is not None and not _search_box(scr) and g.get("name_ok"):
        return _out("tap", lines.upi_type_amount(amt), box)

    # A list with her person in it
    found = _matches(scr, who)
    m = [n for n in found if not _pays(n)]   # decision 109(c): her person's own row or name, never "Pay Ramesh"
    if found and not m:
        return _out("wait", lines.UPI_CANNOT_FIND)
    if len(m) == 1:
        return _out("tap", f"\"{(screen.label(m[0]) or m[0].get('desc') or '').split(',')[0].strip()}\" को दबाइए।", m[0])
    if len(m) > 1:
        o = _out("tap", lines.UPI_TWO_NAMES, m[0]); o["pick"] = True
        return o
    sb = _search_box(scr)
    if sb is not None:
        return _out("tap", lines.upi_type_name(latin(who)), sb)
    for n in _clickable(scr):
        if any(w in _full(n) for w in SEARCH):
            return _out("tap", lines.UPI_SEARCH, n)
    return _out("wait", lines.WAIT)
