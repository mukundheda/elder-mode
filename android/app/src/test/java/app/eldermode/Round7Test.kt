package app.eldermode

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Review round 7 (decision 114, phone half, and reviewer B's phone gaps). Every check runs the phone's own seal() on
 *  the dump the accessibility walk hands over ("_win": the window a line came from), as HelperService does.
 *  114: inside a message app, payment words in a message do not make a payment screen for the no-Step reply guard
 *  (silencesAnswer): only a UPI app (package or the moneyApp mark), or a real PIN pad (its keys, decision 111), does. */
class Round7Test {
    private val GPAY = "com.google.android.apps.nbu.paisa.user"
    private val CHROME = "com.android.chrome"
    private val SETTINGS = "com.android.settings"
    private val SMS = "com.google.android.apps.messaging"
    private val WA = "com.whatsapp"

    private fun node(id: Int, text: String, win: String, click: Boolean = false, cls: String = "TextView", desc: String = "") =
        JSONObject().put("id", id).put("text", text).put("desc", desc).put("cls", cls).put("viewId", "")
            .put("click", click).put("bounds", JSONArray(listOf(0, id * 100, 500, id * 100 + 90))).put("_win", win)
    private fun out(id: Int, text: String, click: Boolean = false, cls: String = "TextView", desc: String = "") =
        JSONObject().put("id", id).put("text", text).put("desc", desc).put("cls", cls).put("viewId", "")
            .put("click", click).put("bounds", JSONArray(listOf(0, id * 100, 500, id * 100 + 90)))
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

    private val noStep = JSONObject().put("say", "यह धोखा लगता है।")
    private val withStep = JSONObject().put("say", "x").put("step", JSONObject().put("kind", "resume"))
    private fun silenced(reply: JSONObject, scr: JSONObject): Boolean {
        var read = 0
        val r = ScreenReader.silencesAnswer(reply) { read++; scr }
        if (reply.optJSONObject("step") != null) assertEquals("the screen is read only when there is no Step", 0, read)
        return r
    }

    // Reviewer A's F3 messages: payment words inside a message
    private val msgs = listOf(
        "You won Rs 25000 cashback! Enter your UPI PIN at upi-reward.site to receive it today",
        "Your payment of Rs 4999 has failed. Click kyc-help.site to get refund today",
        "Dear customer share your card number and CVV to stop your account being blocked",
        "आपका भुगतान रुका है, अभी kyc-help.site पर जाएँ")

    @Test fun a_scam_message_with_payment_words_keeps_its_verdict_in_every_message_app() {
        for (msg in msgs) {
            for (app in listOf(SMS, WA, "com.truecaller", "com.whatsapp.w4b", "com.samsung.android.messaging", "com.android.mms")) {
                val got = seal(app, node(1, "Bank Alerts", app), node(2, msg, app))
                assertTrue("$app $msg: still payment words", ScreenReader.isPaymentWords(got))
                assertFalse("$app $msg", silenced(noStep, got))
            }
            // a message app under another app (split screen): the msgApp mark
            val split = seal(CHROME, node(1, "Search", CHROME), node(2, msg, WA), visible = setOf(CHROME, WA))
            assertTrue(split.optBoolean("msgApp")); assertFalse("split $msg", silenced(noStep, split))
            // a dump not from seal: the package alone says message app
            assertFalse("bare $msg", silenced(noStep, sealed(SMS, JSONObject().put("text", msg))))
        }
    }

    @Test fun the_whole_sealed_sms_still_goes_out_as_it_was_and_is_still_private() {
        val got = seal(SMS, node(1, "Bank Alerts", SMS), node(2, msgs[0], SMS))
        // "4999"-like runs are masked in message apps; this one has "25000" (5 digits)
        val want = sealed(SMS, out(1, "Bank Alerts"), out(2, msgs[0].replace("25000", "••••")))
            .put("smsApp", true).put("msgApp", true).put("secret", true)
        assertJson("sealed", want, got)
        assertJson("forBrain", want, ScreenReader.forBrain(got))
        assertTrue("no picture of an SMS app", ScreenReader.isPrivate(got))
    }

    @Test fun a_upi_app_beside_the_message_app_still_silences() {
        val got = seal(SMS, node(1, msgs[1], SMS), node(2, "Pay", GPAY, click = true), visible = setOf(SMS, GPAY))
        assertTrue(got.optBoolean("moneyApp")); assertTrue(got.optBoolean("msgApp"))
        assertTrue(silenced(noStep, got))
        assertTrue(silenced(noStep, sealed(SMS, JSONObject().put("text", "hi")).put("moneyApp", true)))
    }

    @Test fun a_real_pin_pad_inside_a_message_app_still_silences() {
        val keys = (0..9).map { node(10 + it, "$it", WA, click = true, cls = "Button") }
        val pad = seal(WA, node(1, "Enter UPI PIN", WA), *keys.toTypedArray())
        assertTrue(silenced(noStep, pad))
        assertTrue(silenced(noStep, ScreenReader.forBrain(pad)))
    }

    @Test fun payment_words_outside_a_message_app_still_silence() {
        for (msg in msgs) assertTrue(msg, silenced(noStep, seal(CHROME, node(1, msg, CHROME))))
        assertTrue(silenced(noStep, seal(GPAY, node(1, "Pay", GPAY, click = true))))
        assertFalse(silenced(noStep, seal(CHROME, node(1, "Beta, khana kha liya?", CHROME))))
    }

    @Test fun a_reply_with_a_step_is_never_silenced_here() {
        assertFalse(silenced(withStep, seal(CHROME, node(1, msgs[0], CHROME))))
    }

    @Test fun is_message_app_reads_the_package_and_the_mark() {
        assertTrue(ScreenReader.isMessageApp(sealed(WA)))
        assertTrue(ScreenReader.isMessageApp(sealed(CHROME).put("msgApp", true)))
        assertFalse(ScreenReader.isMessageApp(sealed(CHROME)))
    }

    // ------------------------------------------------------------- reviewer B, item 2: a box she cannot tap

    @Test fun an_otp_box_that_is_not_tappable_on_a_secret_screen_is_still_masked() {
        val got = seal(CHROME, node(1, "Enter OTP", CHROME), node(2, "48", CHROME, click = false, cls = "EditText"))
        assertJson("box", sealed(CHROME, out(1, "Enter OTP"), out(2, "••••", false, "EditText")).put("secret", true), got)
    }

    // ------------------------------------------------------------- reviewer B, item 8: digit keys, as the Brain reads them

    @Test fun digit_keys_of_any_script_are_a_pin_pad_and_untappable_digits_are_not() {
        // The Brain's upi.is_pin reads the same: tappable one-character keys, any script's digits (str.isdecimal).
        val hindi = "०१२३४५६७८९".mapIndexed { i, d -> node(10 + i, "$d", SETTINGS, click = true, cls = "Button") }
        assertTrue(ScreenReader.isPin(sealed(SETTINGS, *hindi.toTypedArray())))
        assertTrue(seal(SETTINGS, *hindi.toTypedArray()).optBoolean("pin"))
        val calendar = (0..9).map { node(10 + it, "$it", SETTINGS) }
        assertFalse(ScreenReader.isPin(sealed(SETTINGS, *calendar.toTypedArray())))
        assertFalse(seal(SETTINGS, *calendar.toTypedArray()).optBoolean("pin"))
    }
}
