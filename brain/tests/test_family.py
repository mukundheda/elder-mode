"""D13 level 1 (Mukund, 28 Nov): see-and-point. Her son sees her screen live on a web page and clicks to draw the
Circle; she taps. Her yes every time, a banner while connected, one tap ends it, never on payment screens."""
import base64, unittest
from brain import family

D, K = "abc123456789", "k" * 32
JPG = base64.b64encode(b"\xff\xd8fakejpeg").decode()

class Relay(unittest.TestCase):
    def setUp(self):
        self.t = 1000.0
        self.f = family.Family(clock=lambda: self.t)
    def call(self, path, **b):
        return self.f.handle(path, {"d": D, "k": K, **b})
    def live(self):
        self.call("/family/poll"); self.call("/family/request", name="Rahul"); self.call("/family/answer", yes=True, by="phone")
    def test_nothing_happens_without_her_yes(self):
        self.assertEqual(self.call("/family/poll")[1]["state"], "idle")
        self.call("/family/request", name="Rahul")
        self.assertEqual(self.call("/family/poll")[1], {"state": "asking", "name": "Rahul"})
        code, r = self.call("/family/frame", jpg=JPG, w=1080, h=2400)
        self.assertEqual(code, 409)                       # no frame is taken before she says yes
        self.assertIsNone(self.f.frame(D, K))
    def test_her_no_ends_the_request(self):
        self.call("/family/poll"); self.call("/family/request", name="Rahul")
        self.call("/family/answer", yes=False, by="phone")
        self.assertEqual(self.call("/family/status")[1]["state"], "declined")
        self.assertEqual(self.call("/family/poll")[1]["state"], "idle")
    def test_yes_then_frames_reach_the_son_and_his_point_reaches_her(self):
        self.live()
        self.assertEqual(self.call("/family/frame", jpg=JPG, w=1080, h=2400)[0], 200)
        self.assertEqual(self.f.frame(D, K), base64.b64decode(JPG))
        self.call("/family/point", x=0.5, y=0.25)
        r = self.call("/family/frame", jpg=JPG, w=1080, h=2400)[1]
        self.assertEqual(r["point"], [540, 600])
        self.assertNotIn("point", self.call("/family/frame", jpg=JPG, w=1080, h=2400)[1])   # one point is drawn once
    def test_payment_pause_drops_the_frame_and_tells_the_son(self):
        self.live(); self.call("/family/frame", jpg=JPG, w=1080, h=2400)
        self.call("/family/frame", paused="payment")
        self.assertIsNone(self.f.frame(D, K))
        self.assertEqual(self.call("/family/status")[1]["paused"], "payment")
        self.call("/family/point", x=0.5, y=0.5)
        self.assertNotIn("point", self.call("/family/frame", paused="payment")[1])   # no Circle on a paused screen
    def test_either_side_ends_it_and_the_frame_is_forgotten(self):
        for who in ("phone", "son"):
            self.live(); self.call("/family/frame", jpg=JPG, w=1080, h=2400)
            self.call("/family/end", by=who)
            self.assertIsNone(self.f.frame(D, K))
            self.assertEqual(self.call("/family/poll")[1]["state"], "idle")
            self.assertEqual(self.call("/family/frame", jpg=JPG, w=1080, h=2400)[0], 409)
    def test_the_sons_link_cannot_say_yes_for_her(self):
        """Review round 1: the link carries the key, so a yes without by=phone is refused and she is still asked."""
        self.call("/family/poll"); self.call("/family/request", name="Rahul")
        self.assertEqual(self.call("/family/answer", yes=True)[0], 403)
        self.assertEqual(self.call("/family/answer", yes=True, by="son")[0], 403)
        self.assertEqual(self.call("/family/poll")[1], {"state": "asking", "name": "Rahul"})
    def test_locked_screen_is_a_pause(self):
        self.live(); self.call("/family/frame", jpg=JPG, w=1080, h=2400)
        self.call("/family/frame", paused="locked")
        self.assertIsNone(self.f.frame(D, K)); self.assertEqual(self.call("/family/status")[1]["paused"], "locked")
    def test_a_flood_of_new_ids_never_locks_out_a_real_phone_or_drops_a_live_share(self):
        family.MAX_PHONES, old = 50, family.MAX_PHONES
        try:
            self.live()
            for i in range(200):
                self.t += 1; self.f.handle("/family/poll", {"d": f"{i:012x}", "k": K})
                self.call("/family/frame", jpg=JPG, w=1080, h=2400)   # the sharing phone keeps sending
            self.assertEqual(self.f.handle("/family/poll", {"d": "fff123456789", "k": K})[0], 200)
            self.assertEqual(self.call("/family/status")[1]["state"], "live")   # the sharing phone is kept
        finally:
            family.MAX_PHONES = old
    def test_answer_when_nothing_was_asked_is_refused(self):
        self.call("/family/poll")
        self.assertEqual(self.call("/family/answer", yes=True, by="phone")[0], 409)
    def test_wrong_key_is_refused_after_first_use(self):
        self.call("/family/poll")
        self.assertEqual(self.f.handle("/family/request", {"d": D, "k": "x" * 32, "name": "Evil"})[0], 403)
        self.assertEqual(self.f.handle("/family/poll", {"d": D, "k": "x" * 32})[0], 403)
    def test_a_son_cannot_register_a_phone(self):
        """Only the phone's own poll registers its key, so a guessed id cannot be claimed from the web page."""
        self.assertEqual(self.call("/family/request", name="Rahul")[0], 404)
    def test_short_or_odd_ids_and_keys_are_refused(self):
        self.assertEqual(self.f.handle("/family/poll", {"d": "a", "k": K})[0], 400)
        self.assertEqual(self.f.handle("/family/poll", {"d": D, "k": "short"})[0], 400)
    def test_an_unanswered_request_expires(self):
        self.call("/family/poll"); self.call("/family/request", name="Rahul")
        self.t += family.ASK_TTL + 1
        self.assertEqual(self.call("/family/poll")[1]["state"], "idle")
    def test_a_silent_phone_ends_the_share(self):
        self.live(); self.call("/family/frame", jpg=JPG, w=1080, h=2400)
        self.t += family.SILENT + 1
        self.assertEqual(self.call("/family/status")[1]["state"], "ended")
        self.assertIsNone(self.f.frame(D, K))
    def test_share_has_a_time_limit(self):
        self.live()
        for _ in range(int(family.MAX_LIVE / 10) + 2):
            self.t += 10; self.call("/family/frame", jpg=JPG, w=1080, h=2400)
        self.assertEqual(self.call("/family/status")[1]["state"], "ended")
    def test_name_is_cleaned(self):
        self.call("/family/poll"); self.call("/family/request", name="<b>Rahul</b> " + "x" * 80)
        n = self.call("/family/poll")[1]["name"]
        self.assertNotIn("<", n); self.assertLessEqual(len(n), 30)
    def test_point_outside_the_screen_is_refused(self):
        self.live()
        self.assertEqual(self.call("/family/point", x=1.5, y=0.2)[0], 400)

if __name__ == "__main__":
    unittest.main()

class Http(unittest.TestCase):
    def test_family_routes_go_through_the_server(self):
        import tempfile
        from pathlib import Path
        from brain import server
        st = server.State(thinker=type("T", (), {"name": "fake"})(), cap_path=Path(tempfile.mkdtemp()) / "c.json")
        self.assertEqual(server.handle("POST", "/family/poll", {"d": D, "k": K}, st), (200, {"state": "idle"}))
        self.assertEqual(server.handle("POST", "/family/nope", {"d": D, "k": K}, st)[0], 404)
