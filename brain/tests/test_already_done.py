"""His test on the Pixel, 30 Nov: Wi-Fi was already on, and the Helper praised her for doing it
("next time you will do it yourself") though she pressed nothing. Done with no step taken says it was already so."""
import unittest
from brain import stepper, lines
from test_talk_fix import CONNECTED, with_device

class AlreadyDone(unittest.TestCase):
    def test_done_before_any_step_says_already(self):
        r = stepper.next_step("wifi", "wifi chalu karo", with_device(CONNECTED, internet=True), [], None, allow_thinker=False)
        self.assertTrue(r["done"])
        self.assertIn("पहले से", r["say"])
        self.assertNotIn("अगली बार", r["say"])
    def test_done_after_steps_keeps_the_praise(self):
        r = stepper.next_step("wifi", "wifi chalu karo", with_device(CONNECTED, internet=True), [{"kind": "tap"}], None, allow_thinker=False)
        self.assertEqual(r["say"], lines.wifi_done("maa"))

if __name__ == "__main__":
    unittest.main()
