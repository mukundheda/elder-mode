package app.eldermode

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Review round 5 (decisions 105 and 107). Every check runs the phone's own seal() on the JVM, on the dump the
 *  accessibility walk collects ("_win": the window a line came from; "_big": that window is taller than a fifth of
 *  the screen), so the marks and the masking are tested on what dump() hands over. */
class Round5Test {
    private val DL = "com.digilocker.android"
    private val GPAY = "com.google.android.apps.nbu.paisa.user"
    private val CHROME = "com.android.chrome"
    private val SYSUI = "com.android.systemui"
    private val SETTINGS = "com.android.settings"
    private val GMS = "com.google.android.gms"
    private val SMS = "com.google.android.apps.messaging"
    private val WA = "com.whatsapp"
    private val WAB = "com.whatsapp.w4b"
    private val TC = "com.truecaller"
    private val BANK = "com.sbi.lotusintouch"
    private val DIALER = "com.google.android.dialer"

    private fun node(id: Int, text: String, win: String, click: Boolean = false, cls: String = "TextView", desc: String = "",
                     big: Boolean = true) =
        JSONObject().put("id", id).put("text", text).put("desc", desc).put("cls", cls).put("viewId", "")
            .put("click", click).put("bounds", JSONArray(listOf(0, id * 100, 500, id * 100 + 90))).put("_win", win)
            .apply { if (big) put("_big", true) }

    private fun seal(pkg: String, vararg n: JSONObject, visible: Set<String> = setOf(pkg), truncated: Boolean = false) =
        ScreenReader.seal(pkg, visible, JSONArray(n.toList()), truncated)

    private fun texts(o: JSONObject): List<String> {
        val ns = o.getJSONArray("nodes")
        return (0 until ns.length()).map { ns.getJSONObject(it).getString("text") }
    }
    private fun allText(o: JSONObject): String {
        val ns = o.getJSONArray("nodes")
        return (0 until ns.length()).joinToString(" | ") { ns.getJSONObject(it).let { n -> n.optString("text") + " " + n.optString("desc") } }
    }
    private val fourPlus = Regex("[0-9०-९](?:[ \\-]?[0-9०-९]){3,}")
    private val anyDigit = Regex("[0-9०-९]")

    // ------------------------------------------------------------- F2: every privacy gate follows every window

    @Test fun a_upi_app_in_any_window_marks_the_dump_money() {
        assertTrue(seal(CHROME, node(1, "Search", CHROME), node(2, "Pay", GPAY, big = false), visible = setOf(CHROME, GPAY)).optBoolean("moneyApp"))
        assertTrue(seal(GPAY, node(1, "Pay", GPAY)).optBoolean("moneyApp"))
        // the blind case: Google Pay hides its screen, so only the package names it
        assertTrue(seal(GPAY, visible = setOf(GPAY)).optBoolean("moneyApp"))
        assertFalse(seal(SETTINGS, node(1, "Wi-Fi", SETTINGS)).has("moneyApp"))
        assertFalse(seal(DL, node(1, "Home", DL)).has("moneyApp"))
    }

    @Test fun a_upi_app_under_chrome_is_payment_and_private() {
        val out = seal(CHROME, node(1, "Search", CHROME), node(2, "Ramesh Kumar", GPAY), visible = setOf(CHROME, GPAY))
        assertEquals(CHROME, out.getString("package"))
        assertTrue(ScreenReader.isUpiApp(out)); assertTrue(ScreenReader.isPayment(out)); assertTrue(ScreenReader.isPrivate(out))
    }

    @Test fun digilocker_under_chrome_is_private_so_no_picture_of_the_aadhaar_goes() {
        // The reviewer's case: Chrome on top, DigiLocker's open Aadhaar below, Family live.
        val out = seal(CHROME, node(1, "Search", CHROME), node(2, "Asha Devi", DL), node(3, "Address:", DL),
            node(4, "", DL, desc = "QR Code"), visible = setOf(CHROME, DL))
        assertEquals(CHROME, out.getString("package"))
        assertTrue(ScreenReader.isIdApp(out)); assertTrue(ScreenReader.isPrivate(out))
    }

    @Test fun the_gates_read_the_marks_as_well_as_the_package() {
        val chrome = { JSONObject().put("package", CHROME).put("nodes", JSONArray()) }
        assertTrue(ScreenReader.isIdApp(chrome().put("idApp", true)))
        assertTrue(ScreenReader.isUpiApp(chrome().put("moneyApp", true)))
        assertTrue(ScreenReader.isPrivate(chrome().put("idApp", true)))
        assertTrue(ScreenReader.isPrivate(chrome().put("moneyApp", true)))
        assertFalse(ScreenReader.isIdApp(chrome())); assertFalse(ScreenReader.isUpiApp(chrome())); assertFalse(ScreenReader.isPrivate(chrome()))
        // and the package alone still counts
        assertTrue(ScreenReader.isIdApp(JSONObject().put("package", DL)))
        assertTrue(ScreenReader.isUpiApp(JSONObject().put("package", GPAY)))
    }

    @Test fun what_leaves_a_pin_pad_keeps_the_app_marks() {
        // A PIN pad over DigiLocker in split screen: the Brain's boundary (decision 104) reads idApp/moneyApp, so the
        // pin-only screen must not lose them (it carries no text, no nodes, only the marks).
        val keys = (0..9).map { node(it + 2, "$it", DL, click = true, cls = "Button") }
        val out = seal(CHROME, node(1, "Search", CHROME), *keys.toTypedArray(), visible = setOf(CHROME, DL))
        val p = ScreenReader.pinOnly(out)
        assertTrue(p.optBoolean("pin")); assertTrue(p.optBoolean("idApp")); assertEquals(0, p.getJSONArray("nodes").length())
        val g = ScreenReader.pinOnly(seal(CHROME, node(1, "x", CHROME), node(2, "Enter UPI PIN", GPAY), visible = setOf(CHROME, GPAY)))
        assertTrue(g.optBoolean("moneyApp")); assertFalse(g.has("idApp"))
        assertFalse(ScreenReader.pinOnly(seal(SETTINGS, node(1, "Enter PIN", SETTINGS))).has("moneyApp"))
    }

    // ------------------------------------------------------------- F3: a screen that names a secret, any app

    @Test fun a_screen_that_names_a_secret_masks_every_four_plus_run_in_any_app() {
        val cases = listOf(
            Triple(BANK, listOf("Enter OTP", "482917"), listOf("Enter OTP", "••••")),
            Triple(CHROME, listOf("One-time password sent to your phone", "4829 17"), listOf("One-time password sent to your phone", "••••")),
            Triple(GMS, listOf("Use code 482917 to verify", "Cancel"), listOf("Use code •••• to verify", "Cancel")),
            Triple(CHROME, listOf("Your verification code", "48291734"), listOf("Your verification code", "••••")),
            Triple(BANK, listOf("Enter MPIN", "123456"), listOf("Enter MPIN", "••••")),
            Triple(CHROME, listOf("Passcode", "9921"), listOf("Passcode", "••••")),
            Triple(CHROME, listOf("CVV", "Card 4111 1111 1111 1111"), listOf("CVV", "Card ••••")),
            Triple(CHROME, listOf("आपका ओटीपी", "४८२९१७"), listOf("आपका ओटीपी", "••••")),
            Triple(BANK, listOf("पिन डालें", "1234"), listOf("पिन डालें", "••••")),
            Triple(DIALER, listOf("Your PIN", "Call 9876543210"), listOf("Your PIN", "Call ••••")),
        )
        for ((app, lines, want) in cases) {
            val out = seal(app, *lines.mapIndexed { i, t -> node(i + 1, t, app) }.toTypedArray())
            assertEquals("$app $lines", want, texts(out))
        }
    }

    @Test fun the_secret_word_counts_from_a_desc_or_another_window() {
        // The word in one node's desc, the number in another node of another app.
        val out = seal(CHROME, node(1, "", CHROME, desc = "OTP box", click = true, cls = "EditText"), node(2, "482917", SETTINGS),
            visible = setOf(CHROME, SETTINGS))
        assertFalse(allText(out), fourPlus.containsMatchIn(allText(out)))
    }

    @Test fun a_secret_word_past_the_cut_still_counts() {
        // The words are read before anything is cut: the word sits past the 120th character of its line.
        val long = "Dear customer, ".repeat(10) + "your OTP follows"
        assertTrue(long.length > 140)
        val out = seal(CHROME, node(1, long, CHROME), node(2, "482917", CHROME))
        assertEquals("••••", texts(out)[1])
        assertTrue(ScreenReader.isPrivate(out))
    }

    @Test fun short_numbers_stay_on_a_secret_screen_and_no_secret_leaves_numbers_alone() {
        // the 4+ rule, not every digit: "Step 2 of 3" and a 3-digit amount stay
        val out = seal(BANK, node(1, "Enter OTP", BANK), node(2, "Step 2 of 3", BANK), node(3, "₹500", BANK))
        assertEquals(listOf("Enter OTP", "Step 2 of 3", "₹500"), texts(out))
        // no secret word: other apps as they were ("pincode" and "Pinterest" are not the word PIN)
        val plain = seal(CHROME, node(1, "Pinterest 2024", CHROME), node(2, "Pincode 302001", CHROME))
        assertEquals(listOf("Pinterest 2024", "Pincode 302001"), texts(plain))
        assertFalse(ScreenReader.isPrivate(plain))
    }

    @Test fun truecaller_and_whatsapp_business_are_message_apps() {
        assertTrue(TC in ScreenReader.MESSAGE_APPS); assertTrue(WAB in ScreenReader.MESSAGE_APPS)
        for (app in listOf(TC, WAB)) {
            val out = seal(app, node(1, "Ramesh", app), node(2, "+91 98765 43210", app))
            assertEquals(app, listOf("Ramesh", "+••••"), texts(out))
            val split = seal(CHROME, node(1, "Search 2024", CHROME, big = false), node(2, "98765 43210", app), visible = setOf(CHROME, app))
            assertFalse(app, fourPlus.containsMatchIn(allText(split)))
        }
    }

    // ------------------------------------------------------------- F3 pictures: SMS apps, the shade, a secret screen

    @Test fun sms_apps_are_private_whatsapp_is_not() {
        for (app in listOf(SMS, TC, "com.samsung.android.messaging", "com.android.mms")) {
            assertTrue(app, ScreenReader.isPrivate(seal(app, node(1, "Ramesh", app))))
            // in any window she can see
            assertTrue(app, ScreenReader.isPrivate(seal(CHROME, node(1, "Search", CHROME), node(2, "Ramesh", app), visible = setOf(CHROME, app))))
        }
        for (app in listOf(WA, WAB)) assertFalse(app, ScreenReader.isPrivate(seal(app, node(1, "Ramesh", app))))
    }

    @Test fun the_open_shade_or_lock_screen_is_private_and_the_status_bar_is_not() {
        val shade = seal(SYSUI, node(1, "Messages", SYSUI, big = true), node(2, "Wi-Fi", SETTINGS), visible = setOf(SYSUI, SETTINGS))
        assertTrue(shade.optBoolean("shade")); assertTrue(ScreenReader.isPrivate(shade))
        val bar = seal(SETTINGS, node(1, "12:45", SYSUI, big = false), node(2, "Wi-Fi", SETTINGS), visible = setOf(SYSUI, SETTINGS))
        assertFalse(bar.has("shade")); assertFalse(ScreenReader.isPrivate(bar))
        // a tall window of another app is not the shade
        assertFalse(seal(SETTINGS, node(1, "Wi-Fi", SETTINGS, big = true)).has("shade"))
    }

    @Test fun a_screen_that_names_a_secret_is_private() {
        assertTrue(ScreenReader.isPrivate(seal(CHROME, node(1, "Enter OTP", CHROME))))
        assertTrue(ScreenReader.isPrivate(seal(SETTINGS, node(1, "Password", SETTINGS))))
        assertTrue(ScreenReader.isPrivate(seal(GMS, node(1, "", GMS, desc = "Verification code"))))
        assertFalse(ScreenReader.isPrivate(seal(CHROME, node(1, "Search", CHROME))))
    }

    @Test fun the_window_tags_never_leave_the_phone() {
        val out = seal(SYSUI, node(1, "Messages", SYSUI), node(2, "x", SETTINGS, big = false), visible = setOf(SYSUI, SETTINGS))
        assertFalse(out.toString(), out.toString().contains("_win")); assertFalse(out.toString(), out.toString().contains("_big"))
    }

    // ------------------------------------------------------------- F7: mask the whole line, then cut it

    @Test fun masking_runs_on_the_whole_line_before_it_is_cut() {
        val head = "x".repeat(116) + " "                       // 117 characters, then an OTP
        val out = seal(GPAY, node(1, head + "482917 is your OTP", GPAY, desc = "y".repeat(76) + " 48291734"))
        val n = out.getJSONArray("nodes").getJSONObject(0)
        assertFalse(n.getString("text"), anyDigit.containsMatchIn(n.getString("text")))
        assertFalse(n.getString("desc"), anyDigit.containsMatchIn(n.getString("desc")))
        assertTrue(n.getString("text").length <= 120); assertTrue(n.getString("desc").length <= 80)
        assertEquals(head + "•••", n.getString("text"))
    }

    @Test fun every_line_is_cut_to_length_in_every_app() {
        val out = seal(SETTINGS, node(1, "a".repeat(300), SETTINGS, desc = "b".repeat(300)))
        val n = out.getJSONArray("nodes").getJSONObject(0)
        assertEquals("a".repeat(120), n.getString("text")); assertEquals("b".repeat(80), n.getString("desc"))
    }

    @Test fun the_first_cut_never_leaves_the_head_of_a_number() {
        // dump() keeps up to 400 characters before seal(): a number cut there must not leave its head, which the
        // 4+ rule could miss once the long run before it is masked down to four dots.
        val raw = "9".repeat(395) + " is 4829173"   // a plain take(400) leaves "... is 4"
        val c = ScreenReader.clip(raw)
        assertTrue(raw.length > 400); assertTrue(c.length <= 400)
        val out = seal(GPAY, node(1, c, GPAY))
        assertFalse(texts(out)[0], anyDigit.containsMatchIn(texts(out)[0]))
        assertEquals("short line 2024", ScreenReader.clip("short line 2024"))
        assertEquals("a".repeat(400), ScreenReader.clip("a".repeat(500)))
    }

    // ------------------------------------------------------------- F5: a tap on a PIN pad

    @Test fun a_tap_on_a_pin_pad_is_never_kept_even_when_the_pad_closes_on_it() {
        val t = PinTaps()
        t.saw(false)                         // the amount screen
        assertTrue(t.keep(false))            // her tap on Pay
        assertFalse(t.keep(true))            // digit 1: the pad is there after the tap
        assertFalse(t.keep(true))
        assertFalse(t.keep(false))           // the last digit: the pad closed on it
        assertTrue(t.keep(false))            // the next screen's tap is hers to keep again
    }

    @Test fun a_step_that_read_a_pin_pad_drops_the_next_tap() {
        val t = PinTaps()
        t.saw(true)                          // step() read the pad
        assertFalse(t.keep(false))           // she typed the only digit left and the pad closed
        t.saw(false)
        assertTrue(t.keep(false))
    }
}
