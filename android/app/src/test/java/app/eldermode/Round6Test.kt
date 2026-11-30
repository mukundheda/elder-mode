package app.eldermode

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Review round 6 (decisions 110 and 111, phone half). Every check runs the phone's own seal() on the dump the
 *  accessibility walk hands over ("_win": the window a line came from), and pins the WHOLE output first, then the
 *  property. dump() records no editable flag: a box she types in is known by its class ("EditText"). */
class Round6Test {
    private val DL = "com.digilocker.android"
    private val GPAY = "com.google.android.apps.nbu.paisa.user"
    private val PHONEPE = "com.phonepe.app"
    private val CHROME = "com.android.chrome"
    private val SYSUI = "com.android.systemui"
    private val SETTINGS = "com.android.settings"
    private val SMS = "com.google.android.apps.messaging"
    private val WA = "com.whatsapp"
    private val TC = "com.truecaller"
    private val CONTACTS = "com.google.android.contacts"
    private val BANK = "com.sbi.lotusintouch"
    private val PHOTOS = "com.google.android.apps.photos"
    private val GMAIL = "com.google.android.gm"

    private fun node(id: Int, text: String, win: String, click: Boolean = false, cls: String = "TextView", desc: String = "") =
        JSONObject().put("id", id).put("text", text).put("desc", desc).put("cls", cls).put("viewId", "")
            .put("click", click).put("bounds", JSONArray(listOf(0, id * 100, 500, id * 100 + 90))).put("_win", win)

    /** What leaves the phone for that node: the same fields, the window tag gone, text/desc as given. */
    private fun out(id: Int, text: String, click: Boolean = false, cls: String = "TextView", desc: String = "") =
        JSONObject().put("id", id).put("text", text).put("desc", desc).put("cls", cls).put("viewId", "")
            .put("click", click).put("bounds", JSONArray(listOf(0, id * 100, 500, id * 100 + 90)))

    private fun box(id: Int, text: String, win: String, desc: String = "", cls: String = "EditText") =
        node(id, text, win, click = true, cls = cls, desc = desc)
    private fun boxOut(id: Int, text: String, desc: String = "", cls: String = "EditText") = out(id, text, true, cls, desc)

    private fun seal(pkg: String, vararg n: JSONObject, visible: Set<String> = setOf(pkg)) =
        ScreenReader.seal(pkg, visible, JSONArray(n.toList()), false)

    private fun canon(v: Any?): String = when (v) {
        is JSONObject -> v.keySet().sorted().joinToString(",", "{", "}") { "\"$it\":" + canon(v.get(it)) }
        is JSONArray -> (0 until v.length()).joinToString(",", "[", "]") { canon(v.get(it)) }
        is String -> "\"$v\""
        is Number -> v.toLong().toString()
        else -> v.toString()
    }
    private fun assertJson(msg: String, want: JSONObject, got: JSONObject) = assertEquals(msg, canon(want), canon(got))
    private fun sealed(pkg: String, vararg n: JSONObject) = JSONObject().put("package", pkg).put("nodes", JSONArray(n.toList()))
    private fun texts(o: JSONObject): List<String> {
        val ns = o.getJSONArray("nodes")
        return (0 until ns.length()).map { ns.getJSONObject(it).getString("text") }
    }
    private val anyDigit = Regex("[0-9०-९]")

    // ------------------------------------------------------------- F4, decision 110(a): every digit inside a box

    @Test fun an_otp_typed_one_digit_per_box_on_a_secret_screen_never_leaves() {
        // The reviewer's probe: Chrome, "Enter the OTP sent to your mobile", six one-digit boxes 4 7 0 3 6 9.
        val digits = listOf("4", "7", "0", "3", "6", "9")
        val got = seal(CHROME, node(1, "Enter the OTP sent to your mobile", CHROME),
            *digits.mapIndexed { i, d -> box(2 + i, d, CHROME) }.toTypedArray(), node(8, "Verify", CHROME, click = true, cls = "Button"))
        val want = sealed(CHROME, out(1, "Enter the OTP sent to your mobile"),
            *digits.indices.map { boxOut(2 + it, "••••") }.toTypedArray(), out(8, "Verify", true, "Button")).put("secret", true)
        assertJson("boxes", want, got)
    }

    @Test fun an_otp_typed_one_digit_at_a_time_never_leaves() {
        for (typed in listOf("4", "48", "482", "4829", "४८२")) {
            val got = seal(CHROME, node(1, "Enter OTP", CHROME), box(2, typed, CHROME))
            assertJson(typed, sealed(CHROME, out(1, "Enter OTP"), boxOut(2, "••••")).put("secret", true), got)
        }
    }

    @Test fun a_box_is_masked_in_its_desc_too_and_in_any_edit_text_class() {
        // ("Enter MPIN" would be a PIN pad by its words: the screen is told as one, decision 98/108(a))
        val got = seal(BANK, node(1, "Enter OTP", BANK), box(2, "", BANK, desc = "Digit 1 of 6: 4"),
            box(3, "7", BANK, cls = "TextInputEditText"))
        val want = sealed(BANK, out(1, "Enter OTP"), boxOut(2, "", "Digit •••• of ••••: ••••"),
            boxOut(3, "••••", cls = "TextInputEditText")).put("secret", true)
        assertJson("desc and class", want, got)
    }

    @Test fun text_outside_boxes_keeps_the_four_plus_rule() {
        // decision 110(a): only boxes lose every digit; "Step 2 of 3" and a 3-digit amount on the same screen stay
        val got = seal(BANK, node(1, "Enter OTP", BANK), node(2, "Step 2 of 3", BANK), node(3, "₹500", BANK),
            node(4, "Sent to 98765 43210", BANK), box(5, "48", BANK))
        val want = sealed(BANK, out(1, "Enter OTP"), out(2, "Step 2 of 3"), out(3, "₹500"), out(4, "Sent to ••••"),
            boxOut(5, "••••")).put("secret", true)
        assertJson("outside boxes", want, got)
    }

    @Test fun a_box_on_a_screen_that_names_no_secret_keeps_its_short_digits() {
        assertJson("chrome", sealed(CHROME, out(1, "Amount"), boxOut(2, "500")), seal(CHROME, node(1, "Amount", CHROME), box(2, "500", CHROME)))
        assertEquals(listOf("Ramesh Kumar", "500"), texts(seal(GPAY, node(1, "Ramesh Kumar", GPAY), box(2, "500", GPAY))))
    }

    @Test fun an_amount_box_on_a_screen_that_names_a_secret_is_unreadable_the_known_cost() {
        // decision 110, cost (a): the money Task stops there (decision 106)
        assertEquals(listOf("Pay with OTP", "••••"), texts(seal(CHROME, node(1, "Pay with OTP", CHROME), box(2, "500", CHROME))))
    }

    // ------------------------------------------------------------- F6, decision 110(b): 7+ digits on every screen

    @Test fun a_phone_number_in_contacts_never_leaves() {
        val got = seal(CONTACTS, node(1, "Ramesh Kumar", CONTACTS), node(2, "Mobile +91 98765 43210", CONTACTS, click = true))
        assertJson("contacts", sealed(CONTACTS, out(1, "Ramesh Kumar"), out(2, "Mobile +••••", true)), got)
    }

    @Test fun seven_or_more_digits_go_in_every_app_and_shorter_runs_stay() {
        val cases = listOf(
            Triple(BANK, "A/c No. 30012345678", "A/c No. ••••"),
            Triple(PHOTOS, "1234 5678 9012", "••••"),
            Triple(CHROME, "1234-5678-9012", "••••"),
            Triple(CHROME, "Call 9876543210", "Call ••••"),
            Triple(CHROME, "९८७६५ ४३२१०", "••••"),
            Triple(CHROME, "१२३४५६७", "••••"),
            Triple(SETTINGS, "IMEI 358240051111110", "IMEI ••••"),
            Triple(CHROME, "1234567", "••••"),
            // under seven, or broken by other marks: as they were
            Triple(CHROME, "Order 482917", "Order 482917"),
            Triple(CHROME, "१२३४५६", "१२३४५६"),
            Triple(SETTINGS, "Sharma Home 2024", "Sharma Home 2024"),
            Triple(CHROME, "₹1,00,000", "₹1,00,000"),
            Triple(SETTINGS, "192.168.1.100", "192.168.1.100"),
            Triple(CHROME, "12:45", "12:45"),
            Triple(CHROME, "48 29 17", "48 29 17"),
        )
        for ((app, line, want) in cases) {
            val got = seal(app, node(1, line, app), node(2, "", app, desc = line))
            assertJson("$app '$line'", sealed(app, out(1, want), out(2, "", desc = want)), got)
        }
    }

    @Test fun seven_plus_counts_in_another_window_and_on_the_status_bar() {
        val got = seal(CHROME, node(1, "Search", CHROME), node(2, "9876543210", CONTACTS), node(3, "12:45", SYSUI),
            visible = setOf(CHROME, CONTACTS, SYSUI))
        assertEquals(listOf("Search", "••••", "12:45"), texts(got))
    }

    @Test fun order_numbers_and_wifi_names_of_seven_plus_digits_are_hidden_the_known_cost() {
        // decision 110, cost (b)
        assertEquals(listOf("Order ••••", "Sharma ••••"),
            texts(seal(SETTINGS, node(1, "Order 12345678", SETTINGS), node(2, "Sharma 1234567", SETTINGS))))
    }

    // ------------------------------------------------------------- F7, decision 110(c): a secret word joined to digits

    @Test fun a_secret_word_joined_to_its_number_names_a_secret() {
        val got = seal(GMAIL, node(1, "Your OTP482917 for login", GMAIL))
        assertJson("glued", sealed(GMAIL, out(1, "Your OTP•••• for login")).put("secret", true), got)
        assertTrue(ScreenReader.isPrivate(got))
        for (t in listOf("482917OTP is yours", "PIN1234", "cvv123", "code482917", "MPIN-4829", "otp:4829", "ओटीपी482917"))
            assertTrue(t, seal(GMAIL, node(1, t, GMAIL)).optBoolean("secret"))
    }

    @Test fun a_secret_word_inside_a_longer_word_still_does_not_count() {
        for (t in listOf("Pincode 302001", "Pinterest 2024", "Barcode 12", "Opinion", "spinach 2", "covid 19", "Pinned"))
            assertFalse(t, seal(CHROME, node(1, t, CHROME)).has("secret"))
    }

    @Test fun her_speech_keeps_its_own_rule() {
        // decision 110(c) is for the SCREEN only: her words keep brain/secret.py's \b rule (speech-redact-cases.json),
        // so a glued "OTP482917" she says is not a secret word there, and its 6 digits are under the 7+ floor.
        assertFalse(Secrets.namesSecret("OTP482917"))
        assertEquals("OTP482917", Secrets.redactSpeech("OTP482917", false))
        assertTrue(Secrets.namesSecret("OTP 482917"))
    }

    // ------------------------------------------------------------- F5, decision 111: PIN words in a message app

    private val scams = listOf(
        "Dear customer your account will be blocked today. Reply with your MPIN to keep it active",
        "Your KYC expired. Confirm PIN at kyc-help.site now",
        "You won Rs 25 lakh lottery! Share your 6-digit OTP to claim")

    @Test fun a_scam_sms_that_names_a_pin_is_sent_whole_so_the_scam_check_can_read_it() {
        for (msg in scams) {
            val got = seal(SMS, node(1, "VK-BANKAL", SMS), node(2, msg, SMS))
            assertFalse(msg, ScreenReader.isPin(got))
            val sent = ScreenReader.forBrain(got)   // round 7: the one function HelperService.ask and step send through
            val want = sealed(SMS, out(1, "VK-BANKAL"), out(2, msg)).put("smsApp", true).put("msgApp", true).put("secret", true)
            assertJson(msg, want, sent)
        }
    }

    @Test fun a_scam_sms_that_names_a_pin_is_not_a_payment_screen_so_its_verdict_is_not_swapped() {
        // The same class, another instance: HelperService's no-Step reply guard (decision 93(c)) replaces any answer on
        // isPayment() with the payment line, and isPayment counts every PIN pad. Still private (no picture): it names one.
        for (msg in scams) {
            val got = seal(SMS, node(1, "VK-BANKAL", SMS), node(2, msg, SMS))
            assertFalse(msg, ScreenReader.isPayment(got)); assertTrue(msg, ScreenReader.isPrivate(got))
            val wa = seal(CHROME, node(1, "Search", CHROME), node(2, msg, WA), visible = setOf(CHROME, WA))
            assertFalse(msg, ScreenReader.isPayment(wa))
        }
    }

    @Test fun every_message_app_in_any_window_reads_pin_words_as_text() {
        for (app in listOf(WA, TC, "com.whatsapp.w4b", "com.samsung.android.messaging", "com.android.mms"))
            for (msg in scams) assertFalse("$app $msg", ScreenReader.isPin(seal(app, node(1, msg, app))))
        // a message app under another app (split screen): its lines still do not make a PIN pad
        val split = seal(CHROME, node(1, "Search", CHROME), node(2, scams[1], WA), visible = setOf(CHROME, WA))
        assertFalse(ScreenReader.isPin(split)); assertTrue(split.optBoolean("msgApp"))
        // a dump that did not come from seal: the package alone says message app
        assertFalse(ScreenReader.isPin(sealed(WA, JSONObject().put("text", "Enter PIN"))))
        assertTrue(ScreenReader.isPin(sealed(SETTINGS, JSONObject().put("text", "Enter PIN"))))
    }

    @Test fun a_real_pin_pad_inside_a_message_app_is_still_found_by_its_keys() {
        // WhatsApp payments: ten digit keys
        val keys = (0..9).map { node(10 + it, "$it", WA, click = true, cls = "Button") }
        val pad = seal(WA, node(1, "Enter UPI PIN", WA), *keys.toTypedArray())
        assertTrue(ScreenReader.isPin(pad))
        assertJson("pin only", JSONObject().put("package", WA).put("pin", true).put("nodes", JSONArray()).put("device", JSONObject()),
            ScreenReader.pinOnly(pad))
        // eight keys and the words: inside a message app only the keys count (decision 111)
        assertFalse(ScreenReader.isPin(seal(WA, node(1, "Enter UPI PIN", WA), *keys.take(8).toTypedArray())))
    }

    @Test fun pin_words_from_another_window_beside_a_message_app_still_count() {
        // PhonePe's PIN screen in split screen with WhatsApp: the words came from PhonePe's window, not the message app
        val got = seal(PHONEPE, node(1, "ENTER UPI PIN", PHONEPE), node(2, "Ramesh: hi", WA), visible = setOf(PHONEPE, WA))
        assertTrue(got.optBoolean("pin")); assertTrue(ScreenReader.isPin(got))
    }

    @Test fun a_pin_pad_whose_words_sit_in_a_box_is_told_before_the_box_is_masked() {
        // decision 110(a) masks every digit in a box on a secret screen: "Enter 6-digit PIN" written in the box (its
        // hint) would lose "6-digit", so the PIN pad is told before masking, as it already was in DigiLocker.
        val got = seal(CHROME, node(1, "Set up", CHROME), box(2, "Enter 6-digit PIN", CHROME))
        assertTrue(got.optBoolean("pin")); assertTrue(ScreenReader.isPin(got))
        assertEquals("Enter ••••-digit PIN", texts(got)[1])
    }

    @Test fun an_sms_notification_in_the_shade_is_not_a_message_app_the_scope_of_111() {
        // decision 111 names message apps; the shade (systemui) is not one, so a scam notification naming a PIN there
        // is still a PIN pad and sends only that (pinned so a change to it is a decision, not an accident)
        val got = seal(SYSUI, node(1, scams[1], SYSUI), visible = setOf(SYSUI))
        assertTrue(ScreenReader.isPin(got))
    }

    @Test fun no_window_tag_leaves_the_phone() {
        val got = seal(CHROME, node(1, "Enter OTP", CHROME), box(2, "4", CHROME), node(3, "x", WA), visible = setOf(CHROME, WA))
        assertFalse(got.toString().contains("_win")); assertFalse(anyDigit.containsMatchIn(texts(got).joinToString()))
    }
}
