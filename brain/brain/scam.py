"""Build 9: "यह मैसेज असली है?" (Mukund, 29 Nov). Helper reads the message on her screen and says, in Hindi, whether it
shows the signs of a scam. The verdict comes from fixed rules only: lottery or prize, KYC or account-block threats,
a request for her OTP, an unknown link, urgency, a disconnection threat. No model decides it, and nothing is tapped:
the guide points at the link (or the OTP request) while Helper speaks; there is no Circle to press."""
import re
from . import lines, screen

SIGNS = {
    "prize": ["lottery", "you won", "you have won", "winner", "prize", "jeet", "jeeta", "जीत", "इनाम", "लॉटरी", "kbc",
              "congratulations", "lucky draw"],
    "kyc": ["kyc", "pan card update", "aadhaar update", "will be blocked", "be blocked", "suspended", "deactivated",
            "खाता बंद", "ब्लॉक हो", "account band"],
    "threat": ["will be disconnected", "disconnect", "बिजली कट", "connection cut", "कनेक्शन कट"],
    "urgent": ["today", "immediately", "urgent", "within 24 hours", "24 hrs", "turant", "तुरंत", "आज ही", "last chance",
               "expire"],
}
OTP_WORDS = ["otp", "one time password", "ओटीपी"]
OTP_ASK = ["share", "send", "tell", "batao", "bataiye", "बताएं", "बताइए", "भेजें", "give", "reply with", "forward"]
OTP_SAFE = ["do not share", "don't share", "never share", "not share", "साझा न करें", "किसी को न बताएं", "किसी को ना बताएं"]
# Codex round 2: any written-out address is a link (https://, www.), and so is any word.word whose ending is a real
# web ending, including the new cheap ones scams use (.site, .app, .online) and Indian-script ones (.भारत). In a
# tappable (linked) label any ending counts. Cost in decision 94: "file.pdf" or "hoon.theek" in a tappable label counts.
_L = r"[a-z0-9ऀ-ॿ-]"
TLDS = ("com|net|org|info|biz|in|co|io|me|ly|to|cc|tk|ml|ga|cf|gq|ws|pw|su|ru|cn|uk|us|ai|gg|vc|tv|sbi|bank|gov|"
        "site|online|app|shop|store|xyz|top|club|live|link|click|website|tech|space|fun|icu|vip|win|bid|loan|work|"
        "today|support|help|services|digital|cloud|pro|life|world|money|cash|finance|bar|rest|cyou|sbs|lol|buzz|"
        "monster|quest|cfd|homes|ink|page|dev|xn--" + _L + "+|भारत")
URL = re.compile(r"(https?://\S+|www\.\S+|(?<![\w@.ऀ-ॿ])" + _L + r"+(?:\." + _L + r"+)*\.(?:" + TLDS + r")(?![\wऀ-ॿ])(?:/\S*)?)", re.I)
ANY_HOST = re.compile(r"(?<![\w@.ऀ-ॿ])" + _L + r"+(?:\." + _L + r"+)*\.[a-zऀ-ॿ][a-z0-9ऀ-ॿ-]+(?![\wऀ-ॿ])(?:/\S*)?", re.I)
# Official domains a bank or the government sends from. Anything else in a message counts as an unknown link.
KNOWN = ["onlinesbi.sbi", "sbi.co.in", "hdfcbank.com", "icicibank.com", "axisbank.com", "kotak.com", "bankofbaroda.in",
         "pnbindia.in", "gov.in", "nic.in", "npci.org.in", "google.com", "whatsapp.com", "amazon.in", "irctc.co.in",
         "phonepe.com", "paytm.com", "uidai.gov.in", "incometax.gov.in"]

def _text(n):
    return (screen.label(n) + " " + (n.get("desc") or "")).strip()

def _unknown_link(t, tappable=False):
    for m in list(URL.finditer(t)) + (list(ANY_HOST.finditer(t)) if tappable else []):
        host = re.sub(r"^(https?://)?(www\.)?", "", m.group(0).lower()).split("/")[0]
        if not any(host == k or host.endswith("." + k) for k in KNOWN):
            return True
    return False

def _otp_ask(t):
    return any(w in t for w in OTP_WORDS) and any(w in t for w in OTP_ASK) and not any(w in t for w in OTP_SAFE)

def signals(scr):
    """(kinds found, node to point at). The link first, then the OTP request, then the first node with any sign.
    Round 6b (decision 91, "the guide points at the link"): when the link is its own tappable node beside the message
    that quotes it (Pretend Messages), the point is that node, not the whole message; else the first node holding it."""
    found, link_n, tap_link_n, otp_n, any_n = [], None, None, None, None
    for n in screen.nodes(scr):
        t = _text(n).lower()
        if not t:
            continue
        kinds = [k for k, words in SIGNS.items() if any(w in t for w in words)]
        if _unknown_link(t, bool(n.get("click"))):
            kinds.append("link"); link_n = link_n or n
            if n.get("click"):
                tap_link_n = tap_link_n or n
        if _otp_ask(t):
            kinds.append("otp"); otp_n = otp_n or n
        if kinds:
            any_n = any_n or n
        found += [k for k in kinds if k not in found]
    return found, (tap_link_n or link_n or otp_n or any_n)

def hidden(scr):
    """Round 6 (decision 111): a screen whose words did not reach the Brain: a PIN pad ("pin": true, nothing else), a
    screen the app hides ("blind"), a screen sent as controls only ("truncated", DigiLocker's document view "doc"), or
    one with no words at all. The scam check cannot read it."""
    if scr.get("pin") or scr.get("blind") or scr.get("truncated") or scr.get("doc"):
        return True
    return not any(_text(n) for n in screen.nodes(scr))

STRONG = {"prize", "kyc", "otp", "threat"}

def check(scr):
    """(say, bounds to point at or None). Codex round 2: on a payment screen no verdict is spoken and nothing is pointed
    at, only the payment stop line (decision 93; replaces the last clause of decision 91)."""
    # Codex round 3: any UPI app screen too, as the phone counts it. Round 7 (decision 114): inside a message app only a
    # UPI app screen stops it; payment words there are the message she is asking about.
    if screen.stops_message_check(scr):
        return lines.PAYMENT, None
    if hidden(scr):
        return lines.SCAM_UNREADABLE, None   # round 6 (decision 111): what it cannot read is never "no common signs"
    kinds, n = signals(scr)
    scam = bool(set(kinds) & STRONG) or ("link" in kinds and "urgent" in kinds)
    if scam:
        why = " ".join(lines.SCAM_WHY[k] for k in ["prize", "kyc", "threat", "otp", "link", "urgent"] if k in kinds)
        say = f"{lines.SCAM_YES} {why} {lines.SCAM_DO}"
    elif "link" in kinds:
        say = lines.SCAM_LINK
    else:
        return lines.SCAM_NO_SIGNS, None
    return lines.mask_digits(say), (n or {}).get("bounds")
