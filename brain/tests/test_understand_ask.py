"""His ask, 30 Nov: "It should be adaptive... it doesn't have to be exact lines, it should understand."
When no fixed words match, the model names WHICH Task she means (from the fixed list, text only, never her screen).
The Task's steps stay fixed: the model never decides a payment."""
import tempfile, unittest
from brain import server, thinkers
from test_build5 import state, ask

class Classifier:
    def __init__(self, reply): self.reply, self.seen = reply, []
    def next_step(self, *a, **k): return None
    def answer(self, *a, **k): return None
    def classify(self, ask_text):
        self.seen.append(ask_text); return self.reply

class UnderstandAsk(unittest.TestCase):
    def test_free_words_start_the_task_the_model_names(self):
        th = Classifier("upi"); st = state(tempfile.mkdtemp(), th)
        code, r = ask(st, "I want to send a payment to someone")
        self.assertEqual((code, r["task"]), (200, "upi"))
        self.assertEqual(th.seen, ["I want to send a payment to someone"])
    def test_fixed_words_never_call_the_model(self):
        th = Classifier("photo"); st = state(tempfile.mkdtemp(), th)
        code, r = ask(st, "wifi chalu karo")
        self.assertEqual((r["task"], th.seen), ("wifi", []))
    def test_a_reply_outside_the_list_starts_nothing(self):
        for bad in ("transfer_all_money", "", None, "UPI; rm -rf"):
            with self.subTest(bad=bad):
                st = state(tempfile.mkdtemp(), Classifier(bad))
                code, r = ask(st, "kuch karna hai")
                self.assertIsNone(r["task"])
    def test_parse_keeps_only_known_tasks(self):
        self.assertEqual(thinkers.parse_classify(" upi \n"), "upi")
        self.assertEqual(thinkers.parse_classify("TASK: digilocker"), "digilocker")
        self.assertIsNone(thinkers.parse_classify("none"))
        self.assertIsNone(thinkers.parse_classify("pay everyone"))

if __name__ == "__main__":
    unittest.main()
