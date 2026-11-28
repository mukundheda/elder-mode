"""Daily usage cap on thinker calls, kept on disk so a restart does not reset it."""
import datetime, json, threading
from pathlib import Path

class DailyCap:
    def __init__(self, limit, path):
        self.limit, self.path, self.lock = int(limit), Path(path), threading.Lock()

    def _today(self):
        return datetime.date.today().isoformat()

    def take(self):
        with self.lock:
            try:
                d = json.loads(self.path.read_text())
            except (OSError, ValueError):
                d = {}
            day = self._today()
            used = d.get(day, 0)
            if used >= self.limit:
                return False
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({day: used + 1}))
            return True

    def used(self):
        try:
            return json.loads(self.path.read_text()).get(self._today(), 0)
        except (OSError, ValueError):
            return 0
