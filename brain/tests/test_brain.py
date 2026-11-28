import json, os, tempfile, unittest
from pathlib import Path
from brain import task, screen, stepper, lesson, thinkers, cap, server

FX = Path(__file__).parent / "fixtures"
def load(name): return json.loads((FX / f"{name}.json").read_text())

class FakeThinker:
    """Stands in for Claude: returns a fixed reply and records what it was shown."""
    def __init__(self, reply): self.reply, self.seen = reply, None
    def next_step(self, task_id, ask, compact, history, listener="maa"):
        self.seen, self.listener = compact, listener
        return self.reply

class TaskFromAsk(unittest.TestCase):
    def test_hindi_and_english_wifi_asks(self):
        for ask in ["Wi-Fi kaise chalu karu?", "वाईफाई कैसे चालू करूं", "wifi on karna hai", "turn on wifi", "वाई-फाई नहीं चल रहा"]:
            self.assertEqual(task.task_from_ask(ask), "wifi", ask)
    def test_unknown_ask_is_none(self):
        self.assertIsNone(task.task_from_ask("aaj mausam kaisa hai"))

class Screen(unittest.TestCase):
    def test_compact_lists_every_node_with_id_and_label(self):
        text = screen.compact(load("pixel-internet-off"))
        self.assertIn("[3] Switch off", text)
        self.assertIn("[2] \"Wi‑Fi\"", text)
        self.assertIn("app: com.android.settings", text)
        self.assertIn("wifi: off", text)
    def test_compact_drops_plain_text_that_repeats_a_tappable_label(self):
        text = screen.compact(load("pixel-quickpanel-page3"))
        self.assertIn('[13] "Open settings." tappable', text)
        self.assertNotIn("[14]", text)
    def test_payment_screen_is_detected(self):
        self.assertTrue(screen.is_payment(load("phonepe-pay")))
        for f in ["pixel-home", "pixel-internet-on", "samsung-connections"]:
            self.assertFalse(screen.is_payment(load(f)), f)

class NextStep(unittest.TestCase):
    def test_live_step_uses_bounds_from_the_screen_not_from_the_thinker(self):
        t = FakeThinker({"kind": "tap", "node": 3, "say": "इस बटन को दबाइए", "bounds": [1, 2, 3, 4]})
        s = stepper.next_step("wifi", "wifi chalu karo", load("pixel-internet-off"), [], t)
        self.assertEqual(s, {"kind": "tap", "node": 3, "bounds": [900, 400, 1040, 500],
                             "say": "इस बटन को दबाइए", "done": False, "source": "live"})
        self.assertIn("[3] Switch off", t.seen)

    def test_made_up_node_falls_back_to_fixed_lesson_and_says_so(self):
        t = FakeThinker({"kind": "tap", "node": 99, "say": "x"})
        s = stepper.next_step("wifi", "", load("pixel-internet-off"), [], t)
        self.assertEqual((s["kind"], s["node"], s["source"]), ("tap", 3, "fixed_lesson"))
        self.assertEqual(s["bounds"], [900, 400, 1040, 500])

    def test_thinker_failure_falls_back_to_fixed_lesson(self):
        class Broken:
            def next_step(self, *a): raise RuntimeError("claude timed out")
        s = stepper.next_step("wifi", "", load("samsung-connections"), [], Broken())
        self.assertEqual((s["kind"], s["node"], s["source"]), ("tap", 3, "fixed_lesson"))

    def test_payment_screen_never_gets_a_circle_even_if_thinker_says_tap(self):
        t = FakeThinker({"kind": "tap", "node": 1, "say": "Pay dabaiye"})
        s = stepper.next_step("wifi", "", load("phonepe-pay"), [], t)
        self.assertEqual(s["kind"], "stop")
        self.assertIsNone(s["node"]); self.assertIsNone(s["bounds"])
        self.assertIsNone(t.seen, "payment screens are not even sent to the thinker")

    def test_wifi_done_comes_from_the_phone_not_the_thinker(self):
        t = FakeThinker({"kind": "tap", "node": 4, "say": "x"})
        s = stepper.next_step("wifi", "", load("pixel-internet-connected"), [], t)
        self.assertEqual((s["kind"], s["done"]), ("done", True))
        self.assertIsNone(s["bounds"])

    def test_thinker_saying_done_before_wifi_connects_is_not_trusted(self):
        t = FakeThinker({"kind": "done", "node": None, "say": "हो गया"})
        s = stepper.next_step("wifi", "", load("pixel-internet-on"), [], t)
        self.assertFalse(s["done"])
        self.assertEqual(s["kind"], "tap")

    def test_non_tappable_node_is_moved_to_nothing_tappable_falls_back(self):
        # node 2 "Wi-Fi" label on Pixel is not clickable: thinker chose wrong, lesson takes over
        t = FakeThinker({"kind": "tap", "node": 2, "say": "x"})
        s = stepper.next_step("wifi", "", load("pixel-internet-off"), [], t)
        self.assertEqual((s["node"], s["source"]), (3, "fixed_lesson"))

class NodeIdTypes(unittest.TestCase):
    def test_node_id_given_as_string_is_accepted(self):
        s = stepper.next_step("wifi", "", load("pixel-internet-off"), [], FakeThinker({"kind": "tap", "node": "3", "say": "x"}))
        self.assertEqual((s["node"], s["source"]), (3, "live"))

class TaskGoal(unittest.TestCase):
    def test_wifi_prompt_carries_the_written_goal(self):
        p = thinkers.build_prompt("wifi", "wifi", "app: x", [])
        self.assertIn("not Wi-Fi", p)  # operator names are mobile data

class FixedLesson(unittest.TestCase):
    """Label-based fallback: no screen positions, works on Pixel and Samsung."""
    cases = [("pixel-home", 2), ("pixel-settings", 3), ("pixel-network", 2), ("pixel-internet-off", 3),
             ("pixel-internet-on", 4), ("samsung-settings", 2), ("samsung-connections", 3)]
    def test_each_wifi_screen(self):
        for f, want in self.cases:
            s = lesson.next_step("wifi", load(f), [])
            self.assertEqual((s["kind"], s["node"]), ("tap", want), f)
            self.assertTrue(s["say"])
    def test_quick_panel_on_another_page_goes_to_open_settings(self):
        s = lesson.next_step("wifi", load("pixel-quickpanel-page3"), [])
        self.assertEqual((s["kind"], s["node"]), ("tap", 13))
    def test_home_network_preferred_when_saved(self):
        s = lesson.next_step("wifi", load("pixel-internet-on"), [])
        self.assertEqual(s["node"], 4)  # "Sharma Home" is Saved; JioFiber-5G is not

class ParseReply(unittest.TestCase):
    def test_reads_json_inside_code_fence(self):
        r = thinkers.parse_reply('```json\n{"kind":"tap","node":3,"say":"दबाइए"}\n```')
        self.assertEqual(r, {"kind": "tap", "node": 3, "say": "दबाइए"})
    def test_garbage_raises(self):
        with self.assertRaises(ValueError): thinkers.parse_reply("sorry I can't")

class DailyCap(unittest.TestCase):
    def test_cap_stops_after_limit_and_survives_restart(self):
        p = Path(tempfile.mkdtemp()) / "cap.json"
        c = cap.DailyCap(2, p)
        self.assertEqual([c.take(), c.take(), c.take()], [True, True, False])
        self.assertFalse(cap.DailyCap(2, p).take())

class Server(unittest.TestCase):
    def test_ask_then_step_round_trip(self):
        st = server.State(thinker=FakeThinker({"kind": "tap", "node": 2, "say": "Settings दबाइए"}))
        code, r = server.handle("POST", "/ask", {"ask": "Wi-Fi kaise chalu karu?", "screen": load("pixel-home")}, st)
        self.assertEqual(code, 200)
        self.assertEqual(r["task"], "wifi")
        self.assertEqual(r["step"]["node"], 2)
        self.assertIn("seconds", r)
        code, r2 = server.handle("POST", "/step", {"session": r["session"], "screen": load("pixel-internet-connected")}, st)
        self.assertEqual((code, r2["step"]["done"]), (200, True))
    def test_unknown_ask_gets_a_gentle_hindi_question_back(self):
        st = server.State(thinker=FakeThinker({}))
        code, r = server.handle("POST", "/ask", {"ask": "kuch bhi", "screen": load("pixel-home")}, st)
        self.assertEqual((code, r["task"]), (200, None))
        self.assertTrue(r["say"])
    def test_bad_session_is_404(self):
        code, _ = server.handle("POST", "/step", {"session": "nope", "screen": {}}, server.State(thinker=FakeThinker({})))
        self.assertEqual(code, 404)
    def test_health_names_the_thinker(self):
        code, r = server.handle("GET", "/health", None, server.State(thinker=FakeThinker({})))
        self.assertEqual(code, 200); self.assertIn("thinker", r)

class Listener(unittest.TestCase):
    """The Helper speaks to a mother or a father, set once at setup and sent with every Ask (spec, 28 Nov)."""
    def _done_say(self, listener):
        st = server.State(thinker=FakeThinker(None), cap_path=Path(tempfile.mkdtemp()) / "cap.json")
        body = {"ask": "Wi-Fi kaise chalu karu?", "screen": load("pixel-home")}
        if listener is not None: body["listener"] = listener
        _, r = server.handle("POST", "/ask", body, st)
        _, r2 = server.handle("POST", "/step", {"session": r["session"], "screen": load("pixel-internet-connected")}, st)
        self.assertTrue(r2["step"]["done"])
        return r2["say"]
    def test_same_done_step_in_both_forms(self):
        maa, papa = self._done_say("maa"), self._done_say("papa")
        self.assertIn("कर लेंगी", maa); self.assertNotIn("कर लेंगे", maa)
        self.assertIn("कर लेंगे", papa); self.assertNotIn("कर लेंगी", papa)
        self.assertEqual(maa.replace("कर लेंगी", "X"), papa.replace("कर लेंगे", "X"))  # only the form differs
    def test_unknown_ask_in_both_forms(self):
        st = server.State(thinker=FakeThinker({}), cap_path=Path(tempfile.mkdtemp()) / "cap.json")
        _, m = server.handle("POST", "/ask", {"ask": "kuch bhi", "listener": "maa", "screen": {}}, st)
        _, p = server.handle("POST", "/ask", {"ask": "kuch bhi", "listener": "papa", "screen": {}}, st)
        self.assertIn("चाहती हैं", m["say"]); self.assertIn("चाहते हैं", p["say"])
    def test_missing_or_odd_listener_uses_maa(self):
        self.assertIn("कर लेंगी", self._done_say(None))
        self.assertIn("कर लेंगी", self._done_say("PAPA!!"))
    def test_listener_reaches_the_thinker_prompt(self):
        st = server.State(thinker=FakeThinker({"kind": "tap", "node": 2, "say": "Settings दबाइए"}), cap_path=Path(tempfile.mkdtemp()) / "cap.json")
        server.handle("POST", "/ask", {"ask": "wifi", "listener": "papa", "screen": load("pixel-home")}, st)
        self.assertEqual(st.thinker.listener, "papa")
        p = thinkers.build_prompt("wifi", "wifi", "x", [], "papa")
        self.assertIn("father", p); self.assertIn("masculine", p); self.assertNotIn("woman", p)
        m = thinkers.build_prompt("wifi", "wifi", "x", [], "maa")
        self.assertIn("mother", m); self.assertIn("feminine", m)
    def test_lesson_and_guard_lines_have_no_listener_form(self):
        # Lines that do not agree with the listener must read the same for both, so nothing is half-converted.
        for f, _ in FixedLesson.cases:
            say = lesson.next_step("wifi", load(f), [])["say"]
            for w in ["चाहती", "चाहते", "लेंगी", "लेंगे", "करेंगी", "करेंगे"]:
                self.assertNotIn(w, say, f)

if __name__ == "__main__": unittest.main()
