"""Decision 104 (review round 5): one boundary for what the model may see.

A screen is private when it is a money screen (screen.is_money: payment words, any UPI app screen, or the phone's
"moneyApp" mark) or an ID screen (DigiLocker's package, or the phone's "idApp" mark). The model never gets a private
screen, on any path: every thinker call passes through Guarded, which is the only place a screen is turned into the
text the model reads. Callers hand it the raw screen; they cannot forget the check, because they never build the text.
  - next_step on a private screen: refused (None), so the Step comes from the Fixed lesson (or a stop upstream).
  - answer on a private screen, or in the money or DigiLocker Task: asked blind (no screen) and points at nothing
    (decision 97: "questions there are answered blind").
  - any other call on the thinker: refused (AttributeError). Plain data (name, a test fake's counters) passes through.
"""
from . import digilocker, screen

BLIND_TASKS = {"upi", "digilocker"}   # Tasks of fixed Steps only: the model never sees a screen there

def is_id(scr):
    return isinstance(scr, dict) and (digilocker.is_app(scr) or scr.get("idApp") is True)

def is_money(scr):
    return isinstance(scr, dict) and screen.is_money(scr)

def is_private(scr):
    return is_money(scr) or is_id(scr)

class Guarded:
    """The only door to the model."""
    def __init__(self, inner):
        object.__setattr__(self, "_inner", inner)

    @property
    def name(self):
        return getattr(self._inner, "name", "?")

    @property
    def can_answer(self):
        return callable(getattr(self._inner, "answer", None))

    def next_step(self, task_id, ask, scr, history, listener="maa"):
        if task_id in BLIND_TASKS or not isinstance(scr, dict) or is_private(scr):
            return None
        fn = getattr(self._inner, "next_step", None)
        return fn(task_id, ask, screen.compact(scr), history, listener) if callable(fn) else None

    def answer(self, question, task_id, scr, listener="maa"):
        fn = getattr(self._inner, "answer", None)
        if not callable(fn):
            return None
        blind = task_id in BLIND_TASKS or not isinstance(scr, dict) or not scr or is_private(scr)
        a = fn(question, task_id, "" if blind else screen.compact(scr), listener)
        if blind and isinstance(a, dict):
            a = {**a, "node": None}   # it saw nothing, so it points at nothing
        return a

    def classify(self, ask):
        """Her words only (already redacted), never her screen. Returns a Task id from the fixed list or None."""
        fn = getattr(self._inner, "classify", None)
        return fn(ask) if callable(fn) else None

    def __getattr__(self, k):
        v = getattr(self._inner, k)
        if callable(v):
            raise AttributeError(f"thinker.{k}: every model call goes through next_step or answer (decision 104)")
        return v

    def __setattr__(self, k, v):
        setattr(self._inner, k, v)

def guard(thinker):
    return thinker if thinker is None or isinstance(thinker, Guarded) else Guarded(thinker)
