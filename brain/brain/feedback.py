"""D3b and D12: what the Helper could not do, kept as text so a lesson can be added later.

Only with her consent (asked once at setup; the phone sends `consent: true`). Text only: what she asked (numbers and
email addresses taken out), the app she was in, and for a Task where it stopped. Never a screen dump, never a
screenshot, never a name she said for the person to call.
"""
import json, re, threading, time
from pathlib import Path

DIGITS = re.compile(r"[0-9०-९][0-9०-९ \-]{2,}[0-9०-९]")   # phone numbers, OTPs, amounts, account numbers
EMAIL = re.compile(r"\S+@\S+")

def redact(text, names=()):
    t = EMAIL.sub("<email>", text or "")
    t = DIGITS.sub("<number>", t)
    for n in names:
        if n:
            t = re.sub(re.escape(n), "<name>", t, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", t).strip()[:200]

def consented(body):
    return isinstance(body, dict) and body.get("consent") is True

MAX_BYTES = 5 * 1024 * 1024   # the Brain's port has no sign-in: past this the log stops growing

class Log:
    def __init__(self, path):
        self.path, self.lock = Path(path), threading.Lock()

    def add(self, kind, ask, app, **extra):
        row = {"t": round(time.time()), "kind": kind, "ask": redact(ask, extra.pop("names", ())), "app": app or ""}
        row.update({k: v for k, v in extra.items() if v is not None})
        try:
            with self.lock:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                if self.path.exists() and self.path.stat().st_size > MAX_BYTES:
                    return
                with self.path.open("a") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError:
            pass

def _key(ask):
    return re.sub(r"\s+", " ", re.sub(r"[?.,!।'\"]", " ", (ask or "").lower())).strip()

def ranking(path):
    """The page for us (D12 item 4): the can't-do Asks, most asked first; then nahi and failed Tasks by count."""
    rows = []
    try:
        for line in Path(path).read_text().splitlines():
            try:
                r = json.loads(line)
                if isinstance(r, dict):
                    rows.append(r)
            except ValueError:
                pass
    except OSError:
        pass
    def rank(items):
        out = {}
        for k, extra in items:
            e = out.setdefault(k, {**extra, "count": 0}); e["count"] += 1
        return sorted(out.values(), key=lambda e: -e["count"])
    cant = {}
    for r in rows:
        if r.get("kind") == "cantdo" and _key(r.get("ask")):
            e = cant.setdefault(_key(r.get("ask")), {"ask": _key(r.get("ask")), "count": 0, "last": 0, "apps": []})
            e["count"] += 1; e["last"] = max(e["last"], r.get("t") or 0)
            if r.get("app") and r["app"] not in e["apps"]:
                e["apps"].append(r["app"])
    cantdo = [{"ask": e["ask"], "count": e["count"], "apps": e["apps"]}
              for e in sorted(cant.values(), key=lambda e: (-e["count"], -e["last"]))]   # ties: the newest first
    return {"cantdo": cantdo,
            "nahi": rank(((r.get("task"), {"task": r.get("task")}) for r in rows if r.get("kind") == "nahi")),
            "failed": rank((((r.get("task"), r.get("where")), {"task": r.get("task"), "where": r.get("where")})
                            for r in rows if r.get("kind") == "failed"))}
