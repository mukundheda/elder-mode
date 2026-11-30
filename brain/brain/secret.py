"""Build 11 (Codex round 4 finding 3, decision 101): what she SAYS never carries an identity number, an OTP or a PIN.

The phone does this before /ask and /feedback (Secrets.kt, same rule, same words); the Brain does it again on arrival,
so nothing it keeps (the Task, the "काम हो गया?" entry, the feedback log) or sends (the model) ever holds the original.
  - any run of 7 or more digits goes, always (Aadhaar 12, VID 16, a mobile number 10, an account number);
  - every digit goes, however few, when she is in DigiLocker or its Task, or when she names a secret (OTP, PIN, Aadhaar,
    password, CVV) in the same sentence.
A money amount ("500", "1,000", "100000") is left alone otherwise: the money Task needs it.
Cases: tests/fixtures/speech-redact-cases.json (read by the phone's unit tests too).
"""
import re

MASK = "••••"
D = "0-9०-९"
LONG = re.compile(rf"[{D}](?:[ \-]?[{D}]){{6,}}")
ANY = re.compile(rf"[{D}](?:[ \-]?[{D}])*")
# Latin words match as whole words ("pin", not "shopping"); Devanagari ones anywhere in the sentence.
WORDS = ["otp", "pin", "mpin", "aadhaar", "aadhar", "adhaar", "password", "passcode", "cvv", "vid",
         "ओटीपी", "पिन", "आधार", "पासवर्ड"]
_LATIN = re.compile(r"\b(?:" + "|".join(w for w in WORDS if w.isascii()) + r")\b", re.I)
_HINDI = [w for w in WORDS if not w.isascii()]

def names_secret(text):
    t = text or ""
    return bool(_LATIN.search(t)) or any(w in t for w in _HINDI)

def redact(text, id_context=False):
    if not isinstance(text, str):
        return text
    if id_context or names_secret(text):
        return ANY.sub(MASK, text)
    return LONG.sub(MASK, text)
