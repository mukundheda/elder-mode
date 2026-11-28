"""Ask -> Task. Keyword match first (fast, no AI call); unknown Asks return None.
Also reads two details from the Ask, never guessed by the thinker: which way (louder or softer, brighter or dimmer)
and who (the name in her phone) for WhatsApp."""
import re

# Checked in this order: the first Task whose words appear wins. WhatsApp Tasks first, because "video" and "photo"
# are the clearest words; Wi-Fi last, because "नेट" sits inside many words.
TASKS = {
    "video_call": ["video call", "videocall", "video kol", "वीडियो कॉल", "वीडियो कोल", "विडियो कॉल", "वीडियो पर बात", "video pe baat"],
    "photo": ["photo", "foto", "फ़ोटो", "फोटो", "तस्वीर", "tasveer", "picture", "pic "],
    "storage": ["storage", "memory", "मेमोरी", "स्टोरेज", "space", "जगह", "jagah", "bhar gay", "भर गय", "phone full", "फ़ोन फुल", "फोन फुल"],
    "volume": ["volume", "वॉल्यूम", "awaaz", "awaz", "aawaz", "आवाज़", "आवाज", "sunai", "सुनाई", "ringtone", "रिंगटोन"],
    "brightness": ["brightness", "ब्राइटनेस", "roshni", "रोशनी", "chamak", "चमक", "dikhai", "दिखाई", "andhera", "अंधेरा", "screen dim"],
    "wifi": ["wi-fi", "wifi", "wi fi", "वाईफाई", "वाई-फाई", "वाई-फ़ाई", "वायफाय", "इंटरनेट", "internet", "net nahi", "नेट"],
}

def _norm(s):
    return re.sub(r"\s+", " ", (s or "").lower().replace("‑", "-")) + " "

# "What is Wi-Fi?" names a Task's word but asks what it means: that is a question for talk, not a Task.
# It counts as a question only when nothing in it asks to do, fix or complain ("kaise", "chalu", "nahi chal").
WHAT_IS = ["kya hota", "kya hoti", "kya hote", "क्या होता", "क्या होती", "क्या होते",
           "kya karta", "kya karti", "kya karte", "क्या करता", "क्या करती", "क्या करते", "kya hai", "क्या है", "kya hain", "क्या हैं", "kya cheez", "क्या चीज़", "क्या चीज",
           "matlab", "मतलब", "kise kehte", "किसे कहते", "what is", "what's", "meaning"]
DOING_WORDS = ["kaise", "कैसे", "chalu", "चालू", "kar", "कर", "on", "off", "band", "बंद", "jod", "जोड़", "connect",
               "theek", "thik", "ठीक", "nahi", "नहीं", "nahin", "bhej", "भेज", "badh", "बढ़", "ghat", "घट", "laga", "लगा",
               "khol", "खोल", "sikha", "सिखा", "chahiye", "चाहिए", "bhar", "भर", "sunai", "सुनाई", "dikhai", "दिखाई"]

WHOLE_WORDS = {"on", "off"}   # "online" and "office" are not asks to switch anything
# "I do not understand" / "I do not know" carry nahi but ask nothing to be fixed.
NOT_KNOWING = re.compile(r"(samajh|samaj|pata|समझ|पता)( mein| में| me)? (nahi|nahin|नहीं)")

def _starts_word(a, w):
    end = r"(?=$|[^\wऀ-ॿ])" if w in WHOLE_WORDS else r"(?!t[aie]|त[ाीे])"   # karta / करता: what it does, not do it
    return re.search(rf"(^|[^\wऀ-ॿ]){re.escape(w)}{end}", a) is not None

def is_what_is(ask):
    a = NOT_KNOWING.sub(" ", _norm(ask))
    return any(q in a for q in WHAT_IS) and not any(_starts_word(a, w) for w in DOING_WORDS)

def task_from_ask(ask):
    a = _norm(ask)
    if is_what_is(ask):
        return None
    for task_id, words in TASKS.items():
        if any(w in a for w in words):
            return task_id
    return None

# Which way. Verbs that carry a direction always win ("badhao", "ghatao"). Adjectives flip with the sentence:
# "awaaz kam karo" (a doing verb) means softer, "awaaz kam hai" (a complaint) means louder.
RAISE_VERB = ["badh", "बढ़", "बढा", "increase", "louder", "brighter", "full kar", "पूरी कर"]
LOWER_VERB = ["ghat", "घट", "decrease", "lower", "dim kar", "softer"]
RAISE_ADJ = ["tez", "तेज़", "तेज", "zyada", "ज़्यादा", "ज्यादा", "loud hai", "bright hai", "too loud", "too bright", "chamak", "चमक", "oonch", "ऊँच", "ऊंच"]
LOWER_ADJ = ["kam", "कम", "dheem", "धीम", "halk", "हल्क", "low", "dim", "andher", "अंधेर"]
DOING = [" kar", "कर", " do ", " दो ", "dijiye", "दीजिए", "karo", "करो", "karni", "करनी", "karna", "करना"]

def direction(ask):
    a = _norm(ask)
    if any(w in a for w in LOWER_VERB):
        return "down"
    if any(w in a for w in RAISE_VERB):
        return "up"
    doing = any(w in a for w in DOING)
    low = any(re.search(rf"(^|[^\wऀ-ॿ]){re.escape(w)}", a) for w in LOWER_ADJ)
    high = any(w in a for w in RAISE_ADJ)
    if doing and low and not high:
        return "down"
    if doing and high and not low:
        return "up"
    if high and not low:
        return "down"   # a complaint: "bahut tez hai", "chamak rahi hai"
    return "up"         # "kam sunai deta", "dikhai nahi deta", or nothing said: louder / brighter

# Who. The words before "ko"/"को" are a name only when they are not a relation: "beta" is not what her phone
# calls him, so the Helper asks for the name instead.
RELATIONS = {"beta", "bete", "beti", "बेटा", "बेटे", "बेटी", "son", "daughter", "bhai", "भाई", "didi", "दीदी",
             "bahu", "बहू", "damad", "दामाद", "pota", "पोता", "poti", "पोती", "nati", "नाती", "natin", "नातिन", "mere", "मेरे",
             "meri", "मेरी", "mera", "मेरा", "apne", "अपने", "apni", "अपनी"}

def who(ask):
    m = re.search(r"^(.*?)\s+(?:ko|को)\s", (ask or "").strip() + " ", re.I)
    if not m:
        return None
    words = [w for w in re.findall(r"[\wऀ-ॿ]+", m.group(1)) if w.lower() not in RELATIONS]
    if not words or len(words) > 3:
        return None
    return " ".join(words)

def clean_name(text):
    """Her spoken answer to "what is the name": drop filler around the name."""
    drop = {"naam", "नाम", "hai", "है", "uska", "उसका", "unka", "उनका", "ji", "जी", "se", "से", "save", "सेव", "phone", "फ़ोन",
            "फोन", "mein", "में", "me", "को", "ko", "wala", "वाला", "likha", "लिखा"}
    words = [w for w in re.findall(r"[\wऀ-ॿ]+", text or "") if w.lower() not in drop]
    return " ".join(words[:3]) or None
