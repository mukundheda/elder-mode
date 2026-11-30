"""Fixed lesson: the fallback when Live reading fails. Matches labels, never screen positions,
so the same lesson works on Pixel and Samsung (English or Hindi phone language)."""
from . import lines
from .screen import nodes, norm, label

WIFI_WORDS = ["wi-fi", "wifi", "वाई-फ़ाई", "वाई-फाई", "वाईफाई"]
CONTROL_WORDS = WIFI_WORDS + ["add network", "saved networks", "network preferences", "wi-fi preferences",
                              "more settings", "scan", "qr", "hotspot", "mobile data", "airplane", "calls & sms",
                              "internet", "advanced", "wi-fi direct", "नेटवर्क जोड़ें"]
NETWORK_MENU = ["network & internet", "network and internet", "connections", "नेटवर्क और इंटरनेट", "कनेक्शन"]
SETTINGS = ["settings", "open settings", "सेटिंग", "सेटिंग्स", "सेटिंग खोलें"]

def _tap(n, say):
    return {"kind": "tap", "node": n["id"], "say": say}

def _clickable(scr):
    return [n for n in nodes(scr) if n.get("click")]

def _is(n, words):
    return norm(label(n)).rstrip(".") in words

def _row_has(scr, sw, words):
    """Is there a label with one of `words` on the same row as `sw`?"""
    t, b = sw["bounds"][1], sw["bounds"][3]
    for n in nodes(scr):
        nb = n.get("bounds") or [0, 0, 0, 0]
        if n is not sw and nb[1] < b and nb[3] > t and any(w == norm(label(n)) for w in words):
            return True
    return False

def _networks(scr):
    ns = nodes(scr)
    out = []
    for i, n in enumerate(ns):
        lab = norm(label(n))
        if not n.get("click") or not lab or n.get("cls", "").endswith("Switch"):
            continue
        if any(w in lab for w in CONTROL_WORDS):
            continue
        nxt = norm(label(ns[i + 1])) if i + 1 < len(ns) else ""
        saved = "saved" in lab or "सेव" in lab or nxt.startswith("saved") or "सेव" in nxt
        out.append((not saved, i, n))
    return [n for _, _, n in sorted(out, key=lambda x: (x[0], x[1]))]

def wifi(scr, history):
    d = scr.get("device") or {}
    wifi_on = d.get("wifiOn")
    switches = [n for n in _clickable(scr) if (n.get("cls") or "").endswith("Switch")]
    for sw in switches:
        if not sw.get("checked") and _row_has(scr, sw, WIFI_WORDS) and not wifi_on:
            return _tap(sw, "Wi-Fi का button गोले में है। उसे दबाइए, button चालू हो जाएगा।")
    if wifi_on and any(_row_has(scr, sw, WIFI_WORDS) for sw in switches) or (wifi_on and _networks(scr) and any(norm(label(n)) in WIFI_WORDS + ["internet"] for n in nodes(scr))):
        nets = _networks(scr)
        if nets:
            return _tap(nets[0], f"बहुत बढ़िया! अब अपने घर के Wi-Fi \"{label(nets[0])}\" को दबाइए।")
    for n in _clickable(scr):
        if wifi_on and _is(n, WIFI_WORDS):
            return _tap(n, "Wi-Fi लिखे हुए पर दबाइए, network की सूची खुलेगी।")
    for n in _clickable(scr):
        if _is(n, ["internet", "इंटरनेट"]):
            return _tap(n, "अब Internet पर दबाइए।")
    for n in _clickable(scr):
        # Android 14 joins the row's second line into the label: "Network & internet Mobile, Wi-Fi, hotspot"
        if _is(n, NETWORK_MENU) or norm(label(n)).startswith(tuple(w + " " for w in NETWORK_MENU)):
            w = next((w for w in NETWORK_MENU if norm(label(n)).startswith(w)), "")
            return _tap(n, f"अब \"{label(n).strip()[:len(w)] or label(n)}\" पर दबाइए।")
    for n in _clickable(scr):
        if _is(n, SETTINGS):
            return _tap(n, "settings खोलते हैं। गोले वाले button को दबाइए।")
    return {"kind": "home", "node": None, "say": lines.GO_HOME}

AIRPLANE_WORDS = ["airplane mode", "aeroplane mode", "flight mode", "airplane", "हवाई जहाज़ मोड", "हवाई जहाज मोड", "फ़्लाइट मोड"]

def _switch_or_tile(scr, words, want_checked):
    """A switch in the row of `words` in the state `want_checked`, else a tile whose label starts with one of `words`."""
    switches = [n for n in _clickable(scr) if (n.get("cls") or "").endswith("Switch")]
    for sw in switches:
        if bool(sw.get("checked")) == want_checked and _row_has(scr, sw, words):
            return sw
    for n in _clickable(scr):
        if any(norm(label(n)).startswith(w) for w in words):
            return n
    return None

def wifi_off(scr, history):
    """D5 fix: turn Wi-Fi off (it comes back on with the Wi-Fi Task's own Steps)."""
    n = _switch_or_tile(scr, WIFI_WORDS + ["internet"], True)
    if n is None:
        on = [sw for sw in _clickable(scr) if (sw.get("cls") or "").endswith("Switch") and sw.get("checked")]
        titled = any(norm(label(x)) in WIFI_WORDS + ["internet", "इंटरनेट"] for x in nodes(scr))
        n = on[0] if titled and len(on) == 1 else None  # the Internet page: its one switch is Wi-Fi
    if n:
        return _tap(n, "गोले वाले button को दबाइए, Wi-Fi बंद हो जाएगा।")
    return {"kind": "swipe_down", "node": None, "say": "ऊपर से नीचे की ओर उँगली खींचिए।"}

def airplane_off(scr, history):
    n = _switch_or_tile(scr, AIRPLANE_WORDS, True)
    if n:
        return _tap(n, "गोले वाले button को दबाइए, हवाई जहाज़ वाला mode बंद हो जाएगा।")
    return {"kind": "swipe_down", "node": None, "say": "ऊपर से नीचे की ओर उँगली खींचिए।"}

def _first(scr, words, exact=False, desc=True):
    for n in _clickable(scr):
        t = norm(label(n)).rstrip(".")
        d = norm(n.get("desc") or "") if desc else ""
        if exact and (t in words or d in words):
            return n
        if not exact and any(w in t or (d and w in d) for w in words):
            return n
    return None

def _open_settings(scr):
    """From anywhere: the Settings icon if it shows, else pull down the quick panel (its gear opens Settings)."""
    n = _first(scr, SETTINGS + ["सेटिंग्स"], exact=True)
    if n:
        return _tap(n, "settings खोलते हैं। गोले वाले button को दबाइए।")
    return {"kind": "swipe_down", "node": None, "say": "ऊपर से नीचे की ओर उँगली खींचिए।"}

def _slider(scr, near_words):
    """A slider in the row under (or beside) one of `near_words`, else the first slider when only one shows."""
    sliders = [n for n in nodes(scr) if n.get("range")]
    for sl in sliders:
        t = norm(label(sl)) + " " + norm(sl.get("desc") or "")
        if any(w in t for w in near_words):
            return sl
    ns = nodes(scr)
    for w in near_words:  # in order: the first word is the slider wanted most
        for i, n in enumerate(ns):
            if w in norm(label(n)):
                for m in ns[i + 1:i + 3]:
                    if m.get("range"):
                        return m
    return sliders[0] if len(sliders) == 1 else None

def _slide(n, goal):
    return _tap(n, lines.SLIDE_DOWN if (goal or {}).get("dir") == "down" else lines.SLIDE_UP)

VOLUME_ROW = ["ring", "रिंग", "media", "मीडिया", "call volume", "कॉल"]
SOUND_MENU = ["sound & vibration", "sound and vibration", "sounds and vibration", "sound", "ध्वनि", "साउंड", "आवाज़"]

def volume(scr, history, goal=None):
    n = _slider(scr, VOLUME_ROW)
    if n:
        return _slide(n, goal)
    n = _first(scr, SOUND_MENU, exact=True)
    if n:
        return _tap(n, f"अब \"{label(n)}\" पर दबाइए।")
    return _open_settings(scr)

def brightness(scr, history, goal=None):
    n = _slider(scr, ["brightness", "ब्राइटनेस", "चमक", "रोशनी"])
    if n:
        return _slide(n, goal)
    n = _first(scr, ["brightness level", "brightness", "ब्राइटनेस का लेवल", "ब्राइटनेस"], exact=True)
    if n:
        return _tap(n, f"अब \"{label(n)}\" पर दबाइए।")
    n = _first(scr, ["display", "डिस्प्ले"], exact=True)
    if n:
        return _tap(n, f"अब \"{label(n)}\" पर दबाइए।")
    return {"kind": "swipe_down", "node": None, "say": "ऊपर से नीचे की ओर उँगली खींचिए, वहाँ रोशनी की पट्टी है।"}

KEEP_WORDS = ["photo", "video", "image", "picture", "screenshot", "whatsapp", "download", "document", "gallery", "camera",
              "large file", "duplicate", "backed up", "backed-up", "unused app", "app", "फ़ोटो", "फोटो", "वीडियो", "तस्वीर",
              "स्क्रीनशॉट", "डाउनलोड", "दस्तावेज़", "ऐप"]
JUNK_WORDS = ["junk", "cache", "temporary", "temp file", "जंक", "फ़ालतू", "कैश", "अस्थायी"]
SETTINGS_ROUTE = ["storage", "स्टोरेज", "मेमोरी", "free up space", "free up", "जगह खाली करें"]

def _context(scr, n):
    """The button's own words plus the nearest heading above it (a card title like "Delete large files")."""
    top, own = (n.get("bounds") or [0, 0, 0, 0])[1], norm(label(n)) + " " + norm(n.get("desc") or "")
    above = [m for m in nodes(scr) if m is not n and label(m) and (m.get("bounds") or [0, 0, 0, 0])[3] <= top + 10
             and top - (m.get("bounds") or [0, 0, 0, 0])[3] <= 450]
    head = max(above, key=lambda m: m["bounds"][3], default=None)
    return own + " | " + (norm(label(head)) if head else "")

def storage_ok(scr, n):
    """Clear storage leads only to junk (decision 24). In Settings only the route to the cleaner may be circled;
    in a cleaner app only a button whose own words or card title name junk or cache, and never one near her media."""
    if "settings" in (scr.get("package") or ""):
        # The route only ("Storage 35% used", "Free up space  Go to Files app"): it opens the cleaner, deletes nothing.
        return any(norm(label(n)).startswith(w) for w in SETTINGS_ROUTE)
    ctx = _context(scr, n)
    if any(w in ctx for w in KEEP_WORDS):
        return False
    return any(w in ctx for w in JUNK_WORDS)

def storage(scr, history, goal=None):
    for n in _clickable(scr):
        if storage_ok(scr, n) and any(w in norm(label(n)) for w in ["free up", "clean", "junk", "जगह खाली", "साफ़", "फ़ालतू", "जंक"]):
            return _tap(n, f"अब \"{label(n)}\" पर दबाइए।")
    n = next((x for x in _clickable(scr) if any(norm(label(x)).startswith(w) for w in ["storage", "स्टोरेज", "मेमोरी"])), None)
    if n:
        return _tap(n, f"अब \"{label(n)}\" पर दबाइए।")
    return _open_settings(scr)

def _whatsapp(scr, history, goal):
    """Into WhatsApp, then into the chat with the person she named. None once that chat is open."""
    if "whatsapp" not in (scr.get("package") or ""):
        n = _first(scr, ["whatsapp", "व्हाट्सएप"], exact=True)
        if n:
            return _tap(n, "WhatsApp खोलते हैं। गोले वाले button को दबाइए।")
        return {"kind": "home", "node": None, "say": lines.GO_HOME}
    if _first(scr, ["video call", "attach", "वीडियो कॉल", "अटैच"], exact=True):
        return None  # the chat is open
    name = norm((goal or {}).get("who") or "")
    for n in _clickable(scr):
        if name and norm(label(n)).startswith(name):
            return _tap(n, f"\"{label(n)}\" के नाम पर दबाइए।")
    return {"kind": "wait", "node": None, "say": lines.WAIT}

def video_call(scr, history, goal=None):
    s = _whatsapp(scr, history, goal)
    if s:
        return s
    n = _first(scr, ["video call", "वीडियो कॉल"], exact=True)
    return _tap(n, "ऊपर video कैमरे वाले button को दबाइए।") if n else {"kind": "wait", "node": None, "say": lines.WAIT}

def photo(scr, history, goal=None):
    n = _first(scr, ["send", "भेजें"], exact=True)
    if n and ("caption" in all_label(scr) or "कैप्शन" in all_label(scr)):
        return _tap(n, "अब भेजने वाले हरे button को दबाइए।")
    n = _first(scr, ["gallery", "गैलरी"], exact=True)
    if n:
        return _tap(n, "\"Gallery\" पर दबाइए, वहाँ आपकी photo हैं।")
    pics = [x for x in _clickable(scr) if "photo" in norm(x.get("desc") or "") or (x.get("cls") or "").endswith("ImageView")]
    if "whatsapp" in (scr.get("package") or "") and len(pics) >= 2:
        return {"kind": "pick", "node": pics[0]["id"], "say": "जो photo भेजनी है, उसे दबाइए।"}
    s = _whatsapp(scr, history, goal)
    if s:
        return s
    n = _first(scr, ["attach", "अटैच"], exact=True)
    return _tap(n, "नीचे PIN वाले button को दबाइए।") if n else {"kind": "wait", "node": None, "say": lines.WAIT}

def all_label(scr):
    return " | ".join(norm(label(n)) for n in nodes(scr))

LESSONS = {"wifi": wifi, "wifi_off": wifi_off, "airplane_off": airplane_off, "volume": volume, "brightness": brightness,
           "storage": storage, "video_call": video_call, "photo": photo}

def next_step(task_id, scr, history, goal=None):
    fn = LESSONS.get(task_id)
    if not fn:
        return {"kind": "wait", "node": None, "say": lines.WAIT}
    if fn in (wifi, wifi_off, airplane_off):
        return fn(scr, history)
    return fn(scr, history, goal or {})
