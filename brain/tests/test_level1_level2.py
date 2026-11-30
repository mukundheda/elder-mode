"""EM-02 (Level 1: clear storage, volume, brightness, wrong-tap recovery) and EM-03 (Level 2: WhatsApp video call,
send a photo). Screens here are HAND-MADE from the known Pixel and WhatsApp layouts, not captured from a phone:
the real-phone sitting saves real dumps (DUMP_DIR) to replace them."""
import tempfile, unittest
from pathlib import Path
from brain import lesson, lines, screen, server, stepper, task, thinkers

def N(i, text="", click=False, y=100, cls="TextView", desc="", rng=None, h=120):
    n = {"id": i, "text": text, "desc": desc, "cls": cls, "viewId": "", "click": click, "bounds": [40, y, 1040, y + h]}
    if rng is not None:
        n["range"] = list(rng)
    return n

def S(pkg, nodes, **dev):
    d = {"wifiOn": True, "wifiConnected": True, "internet": True, "brand": "google",
         "volume": {"ring": [5, 7], "music": [8, 25], "call": [4, 7]}, "brightness": [100, 255], "freeMb": 1000}
    d.update(dev)
    return {"package": pkg, "nodes": nodes, "device": d}

HOME = S("com.google.android.apps.nexuslauncher", [N(1, "Settings", True, 1700), N(2, "WhatsApp", True, 1900)])
SETTINGS = S("com.android.settings", [N(1, "Network & internet", True, 300), N(2, "Sound & vibration", True, 500),
                                      N(3, "Display", True, 700), N(4, "Storage", True, 900)])
SOUND = S("com.android.settings", [N(1, "Media volume", y=300), N(2, "", True, 420, "SeekBar", rng=(0, 25, 8)),
                                   N(3, "Ring & notification volume", y=600), N(4, "", True, 720, "SeekBar", rng=(0, 7, 5))])
QS = S("com.android.systemui", [N(1, "Internet", True, 400), N(2, "", True, 200, "SeekBar", desc="Display brightness", rng=(0, 255, 100))])
STORAGE = S("com.android.settings", [N(1, "Storage", y=200), N(2, "Free up space", True, 400),
                                     N(3, "Photos & videos", True, 600), N(4, "Apps", True, 800)])
WA_LIST = S("com.whatsapp", [N(1, "Rahul", True, 400), N(2, "Sharma Family", True, 600), N(3, "", True, 100, desc="Search")])
WA_CHAT = S("com.whatsapp", [N(1, "Rahul", True, 100), N(2, "", True, 100, desc="Video call"), N(3, "", True, 100, desc="Call"),
                             N(4, "", True, 2100, desc="Attach"), N(5, "Message", True, 2100, cls="EditText")])
WA_ATTACH = S("com.whatsapp", [N(1, "Document", True, 1500), N(2, "Gallery", True, 1500), N(3, "Payment", True, 1700),
                               N(4, "Contact", True, 1700)])
WA_GALLERY = S("com.whatsapp", [N(1, "Recents", y=200), N(2, "", True, 400, "ImageView", desc="Photo"),
                                N(3, "", True, 700, "ImageView", desc="Photo")])
WA_PREVIEW = S("com.whatsapp", [N(1, "Add a caption…", True, 2000, "EditText"), N(2, "", True, 2100, desc="Send")])
WA_CALL = S("com.whatsapp", [N(1, "Rahul", y=300), N(2, "Ringing", y=400), N(3, "", True, 2000, desc="End call"),
                             N(4, "", True, 2000, desc="Turn camera off")])
UPI = S("com.whatsapp", [N(1, "Enter UPI PIN", y=300), N(2, "Pay ₹500", True, 800)])

class Thinker:
    name = "fake"
    def __init__(self, reply=None):
        self.reply, self.prompts = reply, []
    def next_step(self, task_id, ask, compact, history, listener="maa"):
        self.prompts.append((task_id, ask, compact, list(history)))
        r = self.reply(task_id, compact) if callable(self.reply) else self.reply
        return dict(r) if r else r
    def answer(self, *a, **k):
        return {"kind": "unclear", "say": ""}

class Base(unittest.TestCase):
    def setUp(self):
        self.th = Thinker()
        self.st = server.State(thinker=self.th, cap_path=Path(tempfile.mkdtemp()) / "cap.json")
    def ask(self, text, scr, session=None):
        body = {"ask": text, "screen": scr, "listener": "maa"}
        if session: body["session"] = session
        return server.handle("POST", "/ask", body, self.st)[1]
    def step(self, sid, scr, tapped=None):
        body = {"session": sid, "screen": scr}
        if tapped is not None: body["tapped"] = tapped
        return server.handle("POST", "/step", body, self.st)[1]

class Asks(unittest.TestCase):
    def test_each_new_task_is_found(self):
        cases = {"phone ki memory bhar gayi hai": "storage", "फ़ोन में जगह नहीं है": "storage", "storage khali karna hai": "storage",
                 "awaaz badhani hai": "volume", "आवाज़ कम सुनाई देती है": "volume", "volume kam karo": "volume",
                 "screen ki roshni badhao": "brightness", "स्क्रीन बहुत चमक रही है": "brightness", "brightness kam karni hai": "brightness",
                 "beta ko video call karna hai": "video_call", "बेटे को वीडियो कॉल करनी है": "video_call",
                 "beta ko photo bhejni hai": "photo", "राहुल को फ़ोटो भेजनी है": "photo",
                 "Wi-Fi kaise chalu karu?": "wifi"}
        for ask, want in cases.items():
            self.assertEqual(task.task_from_ask(ask), want, ask)

    def test_direction_from_the_ask(self):
        up = ["awaaz badhani hai", "आवाज़ कम सुनाई देती है", "awaaz dheemi hai", "screen ki roshni badhao", "kuch dikhai nahi deta",
              "volume tez karo", "आवाज़ बढ़ाओ"]
        down = ["volume kam karo", "आवाज़ बहुत तेज़ है", "स्क्रीन बहुत चमक रही है", "brightness kam karni hai", "awaaz ghatao",
                "आवाज़ धीमी कर दो"]
        for a in up: self.assertEqual(task.direction(a), "up", a)
        for a in down: self.assertEqual(task.direction(a), "down", a)

    def test_who_from_the_ask(self):
        self.assertEqual(task.who("Rahul ko video call karna hai"), "Rahul")
        self.assertEqual(task.who("राहुल को फ़ोटो भेजनी है"), "राहुल")
        self.assertIsNone(task.who("beta ko video call karna hai"))   # a relation, not the name in her phone
        self.assertIsNone(task.who("बेटी को फ़ोटो भेजनी है"))
        self.assertIsNone(task.who("video call karna hai"))

class Level1Done(Base):
    """Done comes from the phone's own numbers, measured against where they were at her Ask."""
    def test_volume_up_done_when_a_stream_rises_two_steps(self):
        r = self.ask("awaaz badhani hai", SOUND)
        self.assertFalse(r["step"]["done"])
        self.assertFalse(self.step(r["session"], S("com.android.settings", SOUND["nodes"], volume={"ring": [6, 7], "music": [8, 25], "call": [4, 7]}))["step"]["done"])
        d = self.step(r["session"], S("com.android.settings", SOUND["nodes"], volume={"ring": [7, 7], "music": [8, 25], "call": [4, 7]}))
        self.assertTrue(d["step"]["done"]); self.assertEqual(d["step"]["source"], "phone")

    def test_volume_down_is_not_done_by_going_up(self):
        r = self.ask("volume kam karo", SOUND)
        self.assertFalse(self.step(r["session"], S("x", [], volume={"ring": [7, 7], "music": [8, 25], "call": [4, 7]}))["step"]["done"])
        self.assertTrue(self.step(r["session"], S("x", [], volume={"ring": [7, 7], "music": [5, 25], "call": [4, 7]}))["step"]["done"])

    def test_brightness_done_on_a_tenth_of_the_range(self):
        r = self.ask("roshni badhao", QS)
        self.assertFalse(self.step(r["session"], S("x", [], brightness=[110, 255]))["step"]["done"])
        self.assertTrue(self.step(r["session"], S("x", [], brightness=[130, 255]))["step"]["done"])

    def test_brightness_down(self):
        r = self.ask("स्क्रीन बहुत चमक रही है", QS)
        self.assertTrue(self.step(r["session"], S("x", [], brightness=[60, 255]))["step"]["done"])

    def test_storage_done_when_space_frees(self):
        r = self.ask("phone ki memory bhar gayi hai", STORAGE)
        self.assertFalse(self.step(r["session"], S("x", [], freeMb=1010))["step"]["done"])
        self.assertTrue(self.step(r["session"], S("x", [], freeMb=1100))["step"]["done"])

    def test_thinker_done_is_not_trusted_for_volume(self):
        self.th.reply = {"kind": "done", "say": "हो गया"}
        r = self.ask("awaaz badhani hai", SOUND)
        self.assertFalse(r["step"]["done"])

    def test_a_phone_without_the_numbers_never_finishes_falsely(self):
        r = self.ask("awaaz badhani hai", {"package": "x", "nodes": [], "device": {}})
        self.assertFalse(self.step(r["session"], {"package": "x", "nodes": [], "device": {}})["step"]["done"])

class Sliders(Base):
    def test_slider_shows_in_compact_with_value(self):
        c = screen.compact(SOUND)
        self.assertIn("[4] Slider 5/7", c)

    def test_live_step_can_circle_a_slider(self):
        self.th.reply = {"kind": "tap", "node": 4, "say": "गोले वाली पट्टी को दाईं ओर खिसकाइए।"}
        r = self.ask("awaaz badhani hai", SOUND)
        self.assertEqual((r["step"]["kind"], r["step"]["node"], r["step"]["source"]), ("tap", 4, "live"))

    def test_fixed_lesson_circles_the_ring_slider_then_the_brightness_slider(self):
        self.assertEqual(lesson.next_step("volume", SOUND, [], {"dir": "up"})["node"], 4)
        self.assertIn("दाईं", lesson.next_step("volume", SOUND, [], {"dir": "up"})["say"])
        self.assertIn("बाईं", lesson.next_step("volume", SOUND, [], {"dir": "down"})["say"])
        self.assertEqual(lesson.next_step("brightness", QS, [], {"dir": "up"})["node"], 2)

    def test_fixed_lessons_route_from_home_and_settings(self):
        self.assertEqual(lesson.next_step("volume", HOME, [], {})["node"], 1)
        self.assertEqual(lesson.next_step("volume", SETTINGS, [], {})["node"], 2)
        self.assertEqual(lesson.next_step("storage", SETTINGS, [], {})["node"], 4)
        self.assertEqual(lesson.next_step("storage", STORAGE, [], {})["node"], 2)
        self.assertEqual(lesson.next_step("brightness", HOME, [], {})["kind"], "swipe_down")

class StorageSafety(Base):
    def test_never_circles_photos_or_videos_even_if_the_thinker_says_so(self):
        self.th.reply = {"kind": "tap", "node": 3, "say": "Photos दबाइए"}
        r = self.ask("storage khali karna hai", STORAGE)
        self.assertNotEqual(r["step"]["node"], 3)
        self.assertEqual(r["step"]["source"], "fixed_lesson")

    def test_nothing_to_remove_ends_honestly(self):
        # Seen on the emulator: Settings' cleaner says "Nothing to remove" and offers only recent photos and videos.
        empty = S("com.google.android.storagemanager", [N(1, "Nothing to remove", y=150),
                  N(2, "There aren't any older files to remove. To make space, remove recent photos, videos, and apps.", y=1300),
                  N(3, "REVIEW RECENT ITEMS", True, 1580)])
        self.th.reply = {"kind": "tap", "node": 3, "say": "REVIEW RECENT ITEMS दबाइए"}
        r = self.ask("storage khali karna hai", empty)
        self.assertEqual((r["step"]["kind"], r["step"]["source"]), ("stop", "phone"))
        self.assertIn(lines.STORAGE_NOTHING, r["say"])

    def test_prompt_says_only_junk(self):
        p = thinkers.build_prompt("storage", "x", "x", [])
        self.assertIn("never photos", p.lower())

class WrongTap(Base):
    """Spec item 4: a gentle line if she taps the wrong thing, then the Circle again."""
    def setUp(self):
        super().setUp()
        self.th.reply = {"kind": "tap", "node": 2, "say": "\"Sound & vibration\" दबाइए।"}
        self.r = self.ask("awaaz badhani hai", SETTINGS)
        self.right = SETTINGS["nodes"][1]["bounds"]
        self.wrong = SETTINGS["nodes"][2]["bounds"]

    def test_tap_outside_the_circle_gets_the_gentle_line_and_the_circle_again(self):
        s = self.step(self.r["session"], SETTINGS, tapped=self.wrong)
        self.assertTrue(s["say"].startswith(lines.WRONG_TAP), s["say"])
        self.assertEqual((s["step"]["kind"], s["step"]["node"]), ("tap", 2))

    def test_tap_on_the_circle_is_not_wrong(self):
        s = self.step(self.r["session"], SOUND, tapped=self.right)
        self.assertNotIn(lines.WRONG_TAP, s["say"])

    def test_tap_on_a_child_inside_the_circle_is_not_wrong(self):
        b = self.right
        s = self.step(self.r["session"], SOUND, tapped=[b[2] - 200, b[1] + 20, b[2] - 40, b[3] - 20])
        self.assertNotIn(lines.WRONG_TAP, s["say"])

    def test_wrong_tap_reaches_the_thinker_history(self):
        self.step(self.r["session"], SETTINGS, tapped=self.wrong)
        self.assertTrue(any("wrong" in h for h in self.th.prompts[-1][3]))

    def test_no_line_when_there_was_no_circle(self):
        self.th.reply = {"kind": "swipe_down", "say": "ऊपर से नीचे खींचिए"}
        r = self.ask("roshni badhao", HOME)
        s = self.step(r["session"], HOME, tapped=[0, 0, 10, 10])
        self.assertNotIn(lines.WRONG_TAP, s["say"])

    def test_a_pick_step_accepts_any_choice(self):
        self.th.reply = {"kind": "pick", "node": 2, "say": "जो फ़ोटो भेजनी है, उसे दबाइए।"}
        r = self.ask("Rahul ko photo bhejni hai", WA_GALLERY)
        self.assertEqual((r["step"]["kind"], r["step"].get("pick")), ("tap", True))
        s = self.step(r["session"], WA_PREVIEW, tapped=WA_GALLERY["nodes"][2]["bounds"])   # she chose another photo
        self.assertNotIn(lines.WRONG_TAP, s["say"])

    def test_tap_on_the_row_holding_a_small_circled_switch_is_not_wrong(self):
        sw = S("com.android.settings", [N(1, "Wi-Fi", y=300), N(2, "", True, 300, "Switch")])
        sw["nodes"][1]["bounds"] = [900, 320, 1000, 400]
        self.th.reply = {"kind": "tap", "node": 2, "say": "बटन दबाइए।"}
        r = self.ask("awaaz badhani hai", sw)
        s = self.step(r["session"], sw, tapped=[0, 280, 1080, 440])   # the whole row: her tap's centre is off the switch
        self.assertNotIn(lines.WRONG_TAP, s["say"])

class SameStepSaidOnce(Base):
    """Seen in build 2's recording: a quiet re-check re-spoke the same Step in new words every 6 s."""
    def test_same_step_keeps_its_first_words(self):
        said = iter(["ऊपर से नीचे खींचिए।", "ऊपर से धीरे से नीचे खींचिए।", "ऊपर से नीचे की ओर खींचिए, वहाँ बटन दिखेगा।"])
        self.th.reply = lambda t, c: {"kind": "swipe_down", "say": next(said)}
        r = self.ask("roshni badhao", HOME)
        a = self.step(r["session"], HOME)["say"]
        b = self.step(r["session"], HOME)["say"]
        self.assertEqual(a, b)

    def test_a_new_step_gets_new_words(self):
        self.th.reply = lambda t, c: {"kind": "tap", "node": 1, "say": "Settings दबाइए।"} if "Settings" in c else {"kind": "tap", "node": 2, "say": "Sound दबाइए।"}
        r = self.ask("awaaz badhani hai", HOME)
        self.assertIn("Sound", self.step(r["session"], SETTINGS)["say"])

class WhatsApp(Base):
    def test_relation_only_ask_asks_her_for_the_name(self):
        r = self.ask("beta ko video call karna hai", HOME)
        self.assertEqual(r["step"]["kind"], "question")
        self.assertTrue(r["step"]["listen"])
        self.assertEqual(r["say"].count(lines.WHO_Q), 1)
        self.th.reply = {"kind": "tap", "node": 2, "say": "WhatsApp दबाइए।"}
        a = self.ask("राहुल", HOME, session=r["session"])
        self.assertEqual(a["step"]["node"], 2)
        self.assertIn("राहुल", self.th.prompts[-1][1])   # the name reaches Live reading

    def test_named_ask_goes_straight_on(self):
        self.th.reply = {"kind": "tap", "node": 2, "say": "WhatsApp दबाइए।"}
        r = self.ask("Rahul ko video call karna hai", HOME)
        self.assertEqual(r["step"]["node"], 2)
        self.assertIn("Rahul", self.th.prompts[-1][1])

    def test_ringing_video_call_is_done(self):
        self.th.reply = {"kind": "tap", "node": 2, "say": "वीडियो कॉल वाले बटन को दबाइए।"}
        r = self.ask("Rahul ko video call karna hai", WA_CHAT)
        self.assertEqual(r["step"]["say"], "वीडियो कॉल वाले बटन को दबाइए।")  # "कॉल" is allowed in the call Task
        d = self.step(r["session"], WA_CALL, tapped=WA_CHAT["nodes"][1]["bounds"])
        self.assertTrue(d["step"]["done"]); self.assertEqual(d["step"]["source"], "phone")

    def test_photo_done_only_after_she_taps_send(self):
        self.th.reply = {"kind": "tap", "node": 2, "say": "भेजने वाले बटन को दबाइए।"}
        r = self.ask("Rahul ko photo bhejni hai", WA_PREVIEW)
        back = self.step(r["session"], WA_CHAT)                       # she went back without sending
        self.assertFalse(back["step"]["done"])
        r = self.ask("Rahul ko photo bhejni hai", WA_PREVIEW)
        sent = self.step(r["session"], WA_CHAT, tapped=WA_PREVIEW["nodes"][1]["bounds"])
        self.assertTrue(sent["step"]["done"])

    def test_tapping_another_circled_button_is_not_sending(self):
        self.th.reply = {"kind": "tap", "node": 4, "say": "पिन वाले बटन को दबाइए।"}
        r = self.ask("Rahul ko photo bhejni hai", WA_CHAT)
        s = self.step(r["session"], WA_ATTACH, tapped=WA_CHAT["nodes"][3]["bounds"])
        self.assertFalse(s["step"]["done"])

    def test_whatsapp_attach_sheet_is_not_a_payment_screen_but_payment_is_never_circled(self):
        self.assertFalse(screen.is_payment(WA_ATTACH))
        self.assertTrue(screen.is_payment(UPI))
        self.th.reply = {"kind": "tap", "node": 3, "say": "Payment दबाइए"}
        r = self.ask("Rahul ko photo bhejni hai", WA_ATTACH)
        self.assertNotEqual(r["step"]["node"], 3)

    def test_payment_words_in_a_heading_still_stop(self):
        heading = S("com.whatsapp", [N(1, "Payment", y=100), N(2, "Continue", True, 900)])
        self.assertTrue(screen.is_payment(heading))

    def test_fixed_lesson_for_the_call(self):
        g = {"who": "Rahul"}
        self.assertEqual(lesson.next_step("video_call", HOME, [], g)["node"], 2)
        self.assertEqual(lesson.next_step("video_call", WA_LIST, [], g)["node"], 1)
        self.assertEqual(lesson.next_step("video_call", WA_CHAT, [], g)["node"], 2)
        self.assertEqual(lesson.next_step("photo", WA_CHAT, [], g)["node"], 4)
        self.assertEqual(lesson.next_step("photo", WA_ATTACH, [], g)["node"], 2)
        self.assertEqual(lesson.next_step("photo", WA_PREVIEW, [], g)["node"], 2)

    def test_promise_to_call_is_still_refused_outside_the_call_task(self):
        self.assertFalse(lines.safe("मैं बेटे को कॉल कर देती हूँ।"))
        self.assertFalse(lines.safe("मैं राहुल को कॉल कर देती हूँ।", "video_call"))
        self.assertTrue(lines.safe("वीडियो कॉल वाले बटन को दबाइए।", "video_call"))

class Round4(Base):
    """Codex round 4 findings, each a defect against the written rules."""
    def test_another_task_named_mid_task_starts_that_task(self):   # decision 5, changed in build 8 (decision 82)
        self.th.reply = {"kind": "tap", "node": 2, "say": "Sound दबाइए।"}
        r = self.ask("awaaz badhani hai", SETTINGS)
        q = self.ask("roshni kaise badhate hain?", SETTINGS, session=r["session"])
        self.assertEqual(q["task"], "brightness")
        self.assertNotEqual(q["session"], r["session"])
        self.assertNotIn(r["session"], self.st.sessions)

    def test_storage_never_circles_a_clean_button_on_a_large_files_card(self):
        files = S("com.google.android.apps.nbu.files", [N(1, "Delete large files", y=300), N(2, "Clean", True, 420),
                  N(3, "Junk files", y=800), N(4, "Clean", True, 920)])
        self.th.reply = {"kind": "tap", "node": 2, "say": "Clean दबाइए"}
        r = self.ask("storage khali karna hai", files)
        self.assertEqual(r["step"]["node"], 4)
        self.assertEqual(lesson.next_step("storage", files, [], {})["node"], 4)

    def test_storage_in_a_cleaner_needs_a_junk_word_near_the_button(self):
        files = S("com.google.android.apps.nbu.files", [N(1, "Free up 2 GB", y=300), N(2, "Select files", True, 420)])
        self.th.reply = {"kind": "tap", "node": 2, "say": "दबाइए"}
        self.assertNotEqual(self.ask("storage khali karna hai", files)["step"]["kind"], "tap")

    def test_junk_card_that_also_names_media_is_refused(self):
        files = S("com.google.android.apps.nbu.files", [N(1, "Junk files and old screenshots", y=300), N(2, "Clean", True, 420)])
        self.assertFalse(lesson.storage_ok(files, files["nodes"][1]))

    def test_real_settings_rows_are_the_route(self):
        # Labels as the emulator's Settings really reads them (dumps3, 28 Nov).
        main = S("com.android.settings", [N(1, "Battery 100%", True, 1700), N(2, "Storage 36% used - 5.11 GB free", True, 1900),
                                          N(3, "Apps Assistant, recent apps, default apps", True, 1300)])
        page = S("com.android.settings", [N(1, "Free up space Go to Files app to manage and free up space", True, 400),
                                          N(2, "Apps 1.2 GB", True, 900), N(3, "Images 300 MB", True, 1100)])
        self.assertEqual(lesson.next_step("storage", main, [], {})["node"], 2)
        self.assertEqual(lesson.next_step("storage", page, [], {})["node"], 1)
        self.assertFalse(lesson.storage_ok(page, page["nodes"][1]))
        self.assertFalse(lesson.storage_ok(page, page["nodes"][2]))

    def test_same_node_id_on_a_new_screen_gets_new_words(self):
        self.th.reply = lambda t, c: {"kind": "tap", "node": 2, "say": "Sound दबाइए।" if "Sound" in c else "Battery दबाइए।"}
        r = self.ask("awaaz badhani hai", SETTINGS)
        other = S("com.android.settings", [N(1, "x", y=100), N(2, "Battery", True, 900)])
        self.assertIn("Battery", self.step(r["session"], other)["say"])

    def test_unsure_answer_is_not_a_name(self):
        r = self.ask("beta ko video call karna hai", HOME)
        a = self.ask("pata nahi", HOME, session=r["session"])
        self.assertEqual(a["step"]["kind"], "question")
        b = self.ask("मालूम नहीं", HOME, session=r["session"])
        self.assertEqual(b["step"]["kind"], "stop")
        self.assertEqual(self.th.prompts, [])

class CanTeach(unittest.TestCase):
    def test_cannot_line_and_prompt_name_every_task(self):
        for w in ["Wi-Fi", "आवाज़", "रोशनी", "जगह", "video call", "photo"]:
            self.assertIn(w, lines.CANNOT)
        p = thinkers.build_answer_prompt("x", None, "x")
        for w in ["volume", "brightness", "storage", "video call", "photo"]:
            self.assertIn(w, p)

if __name__ == "__main__":
    unittest.main()
