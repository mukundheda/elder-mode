"""D13 level 1 (Mukund, 28 Nov): family screen share, see-and-point.

Her son opens a link (from the Helper app's setup screen) and asks to see her screen. Her phone asks her every time
("हाँ, मदद करो" / "नहीं"). Only after her yes does the phone send a screenshot about once a second; the son clicks on
it and the phone draws the Circle there; she taps. A banner shows on her phone while it is on, and one tap ends it.
The phone sends no picture of a payment or password screen, only "paused", and no Circle is drawn while paused.

Pictures live in memory only, one per phone, and are dropped when the share ends. The phone's own first poll
registers its id and key; every later call from either side must carry the same key (the son's link holds it).
"""
import base64, hmac, re, threading, time

ASK_TTL = 60        # her answer to a request, seconds
SILENT = 30         # no picture from the phone for this long: the share has ended
MAX_LIVE = 30 * 60  # a share lasts at most 30 minutes; the son asks again after that
ID = re.compile(r"^[a-f0-9]{12,32}$")
KEY = re.compile(r"^[A-Za-z0-9_-]{24,64}$")
MAX_PHONES = 5000
PAUSES = ("payment", "password", "locked")

def _name(n):
    n = re.sub(r"<[^>]*>", "", n if isinstance(n, str) else "")
    n = re.sub(r"[^\w\sऀ-ॿ.'-]", "", n).strip()
    return n[:30] or "परिवार"

class Family:
    def __init__(self, clock=time.time):
        self.clock, self.lock, self.phones = clock, threading.Lock(), {}

    def _expire(self, p, now):
        if p["state"] == "asking" and now - p["asked_at"] > ASK_TTL:
            p["state"] = "idle"
        if p["state"] == "live" and (now - p["seen"] > SILENT or now - p["since"] > MAX_LIVE):
            self._stop(p, "ended")

    @staticmethod
    def _stop(p, state):
        p.update(state=state, jpg=None, point=None, paused=None)

    def _phone(self, body, register):
        d, k = body.get("d"), body.get("k")
        if not (isinstance(d, str) and ID.match(d) and isinstance(k, str) and KEY.match(k)):
            return 400, None
        p = self.phones.get(d)
        if p is None:
            if not register:
                return 404, None
            if len(self.phones) >= MAX_PHONES:   # forget the longest-quiet phone that is not sharing (a flood never locks out)
                idle = [x for x, v in self.phones.items() if v["state"] != "live"]
                if not idle:
                    return 503, None
                del self.phones[min(idle, key=lambda x: self.phones[x]["seen"])]
            p = self.phones[d] = {"key": k, "state": "idle", "jpg": None, "point": None, "paused": None, "name": "",
                                  "seen": self.clock(), "since": 0, "asked_at": 0}
        if not hmac.compare_digest(p["key"].encode(), k.encode()):
            return 403, None
        self._expire(p, self.clock())
        return 200, p

    def frame(self, d, k):
        """The latest picture for the son's page, or None (not live, paused, or wrong key)."""
        with self.lock:
            code, p = self._phone({"d": d, "k": k}, False)
            return p["jpg"] if code == 200 and p["state"] == "live" and not p["paused"] else None

    def handle(self, path, body):
        body = body if isinstance(body, dict) else {}
        phone_side = path in ("/family/poll", "/family/frame") or (body.get("by") == "phone" and path == "/family/answer") or (
            path == "/family/end" and body.get("by") == "phone")
        with self.lock:
            code, p = self._phone(body, register=path == "/family/poll")
            if code != 200:
                return code, {"error": {400: "bad id or key", 403: "wrong key", 404: "this phone has not opened the Helper yet",
                                        503: "busy"}[code]}
            now = self.clock()
            if phone_side:
                p["seen"] = now
            if path == "/family/poll":
                if p["state"] in ("declined", "ended"):
                    p["state"] = "idle"
                return 200, {"state": p["state"], **({"name": p["name"]} if p["state"] == "asking" else {})}
            if path == "/family/request":
                if p["state"] == "live":
                    return 200, {"state": "live"}
                p.update(state="asking", name=_name(body.get("name")), asked_at=now)
                return 200, {"state": "asking"}
            if path == "/family/answer":
                if body.get("by") != "phone":   # the son's link holds the key too: only her phone answers
                    return 403, {"error": "only her phone answers"}
                if p["state"] != "asking":
                    return 409, {"error": "nothing to answer"}
                if body.get("yes") is True:
                    p.update(state="live", since=now, seen=now, jpg=None, point=None, paused=None)
                else:
                    self._stop(p, "declined")
                return 200, {"state": p["state"]}
            if path == "/family/frame":
                if p["state"] != "live":
                    return 409, {"state": p["state"]}
                if body.get("paused") in PAUSES:
                    p.update(paused=body["paused"], jpg=None, point=None)
                    return 200, {"state": "live"}
                try:
                    jpg = base64.b64decode(body.get("jpg") or "", validate=True)
                    w, h = int(body.get("w")), int(body.get("h"))
                except (ValueError, TypeError):
                    return 400, {"error": "bad picture"}
                if not jpg.startswith(b"\xff\xd8") or not (100 < w < 10000 and 100 < h < 10000):
                    return 400, {"error": "bad picture"}
                p.update(jpg=jpg, w=w, h=h, paused=None)
                out = {"state": "live"}
                if p["point"]:
                    out["point"] = [round(p["point"][0] * w), round(p["point"][1] * h)]
                    p["point"] = None
                return 200, out
            if path == "/family/point":
                x, y = body.get("x"), body.get("y")
                if not all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in (x, y)):
                    return 400, {"error": "point outside the screen"}
                if p["state"] != "live" or p["paused"]:
                    return 409, {"state": p["state"], "paused": p["paused"]}
                p["point"] = (x, y)
                return 200, {"ok": True}
            if path == "/family/status":
                return 200, {"state": p["state"], "paused": p["paused"], "name": p["name"],
                             "age": round(now - p["seen"], 1) if p["state"] == "live" else None,
                             "has_frame": p["jpg"] is not None}
            if path == "/family/end":
                self._stop(p, "ended")
                return 200, {"state": "ended"}
            return 404, {"error": "not found"}
