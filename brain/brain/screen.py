"""The screen dump the phone sends, and the compact text the thinker reads.

Dump contract (the app's ScreenReader builds it):
  {"package": str, "nodes": [{"id", "text", "desc", "cls", "viewId", "click", "checked"?, "bounds": [l,t,r,b]}],
   "device": {"wifiOn", "wifiConnected", "internet", "airplane", "brand",
              "volume": {"ring"|"music"|"call": [now, max]}, "brightness": [now, max], "freeMb"}}
A slider carries "range": [min, max, now].
A clickable node's text already includes the text of its children.
"""
import re

PAYMENT_MARKS = ["upi pin", "enter upi", "pay ₹", "pay rs", "payment", "भुगतान", "पेमेंट", "net banking", "card number", "cvv"]

def norm(s):
    return re.sub(r"\s+", " ", (s or "").lower().replace("‑", "-").replace("‐", "-")).strip()

def label(n):
    return (n.get("text") or n.get("desc") or "").strip()

def nodes(scr):
    return scr.get("nodes") or []

def find(scr, node_id):
    for n in nodes(scr):
        if n.get("id") == node_id:
            return n
    return None

def all_text(scr):
    return " | ".join(norm(label(n)) for n in nodes(scr))

# A tappable menu entry that only names payments (WhatsApp's attach sheet has "Payment" next to "Gallery") is not a
# payment screen. The Helper never circles it either (stepper.leads_to_payment), so it never leads her in.
MENU_ENTRY = {"payment", "payments", "भुगतान", "पेमेंट"}

def has_payment_words(n):
    t = norm(label(n)) + " " + norm(n.get("desc") or "")
    return any(m in t for m in PAYMENT_MARKS)

def is_payment(scr):
    for n in nodes(scr):
        if n.get("click") and norm(label(n)).rstrip(".") in MENU_ENTRY:
            continue
        if has_payment_words(n):
            return True
    return False

# Codex round 3: the same apps as upi.APPS (a test holds them equal). Every screen of a UPI app is a money screen, as on
# the phone (ScreenReader.isPayment), whether or not it shows payment words ("Pay" alone is not one of the marks).
UPI_PACKAGES = {"com.google.android.apps.nbu.paisa.user", "com.phonepe.app", "net.one97.paytm", "in.org.npci.upiapp",
                "app.eldermode.pretendpay"}

def is_money(scr):
    """One shared test for "nothing but the payment stop here": payment words, any screen of a UPI app, or the phone's
    "moneyApp" mark (decision 104/105: a UPI app in ANY window, split screen too, not only the top package)."""
    return scr.get("moneyApp") is True or (scr.get("package") or "") in UPI_PACKAGES or is_payment(scr)

# Round 7 (decision 114): the phone's message apps (ScreenReader.MESSAGE_APPS; both suites hold them equal to
# fixtures/shared-lists.json "message_apps").
MESSAGE_APPS = {"com.google.android.apps.messaging", "com.whatsapp", "com.samsung.android.messaging", "com.android.mms",
                "com.truecaller", "com.whatsapp.w4b"}

def is_message_app(scr):
    """A message app on top, or (the phone's "msgApp" mark) in any window she can see."""
    return scr.get("msgApp") is True or (scr.get("package") or "") in MESSAGE_APPS

def stops_message_check(scr):
    """Decision 114: the scam check stops on a money screen, except that inside a message app the payment words are a
    message's text: there only a UPI app screen (its package or the "moneyApp" mark) stops it. Replaces 93(c) there."""
    if is_message_app(scr):
        return scr.get("moneyApp") is True or (scr.get("package") or "") in UPI_PACKAGES
    return is_money(scr)

def compact(scr):
    d = scr.get("device") or {}
    wifi = "connected" if d.get("wifiConnected") else ("on" if d.get("wifiOn") else "off")
    lines = [f"app: {scr.get('package','?')}", f"wifi: {wifi}"]
    tappable = {norm(label(n)) for n in nodes(scr) if n.get("click") and label(n)}
    for n in nodes(scr):
        if not n.get("click") and label(n) and norm(label(n)) in tappable:
            continue  # the same words are already listed on the button that holds them
        cls = (n.get("cls") or "").split(".")[-1]
        parts = [f"[{n.get('id')}]"]
        if cls in ("Switch", "CheckBox", "ToggleButton", "RadioButton"):
            parts.append(f"{cls} {'on' if n.get('checked') else 'off'}")
        rng = n.get("range")
        if rng and len(rng) == 3:  # a slider she drags: [min, max, now]
            parts.append(f"Slider {rng[2]:g}/{rng[1]:g}")
        lab = label(n)
        if lab:
            parts.append(f'"{lab[:80]}"')
        if n.get("click") or n.get("range"):
            parts.append("tappable")
        b = n.get("bounds") or [0, 0, 0, 0]
        parts.append(f"y={b[1]}")
        lines.append(" ".join(parts))
    return "\n".join(lines)
