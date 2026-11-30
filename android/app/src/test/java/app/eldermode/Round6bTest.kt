package app.eldermode

import android.graphics.Rect
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test

/** Decision 112, phone half. (a) Words are matched the way the Brain's screen.norm() reads them. (b) The privacy
 *  decisions HelperService used to make inline are plain functions here, so these tests run what HelperService calls. */
class Round6bTest {
    private val DL = "com.digilocker.android"
    private val GPAY = "com.google.android.apps.nbu.paisa.user"
    private val CHROME = "com.android.chrome"
    private val SETTINGS = "com.android.settings"
    private val SYSUI = "com.android.systemui"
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
    /** A dump not from seal (no marks): only its words and keys decide. */
    private fun dump(pkg: String, vararg n: JSONObject) = JSONObject().put("package", pkg).put("nodes", JSONArray(n.toList()))

    private fun canon(v: Any?): String = when (v) {
        is JSONObject -> v.keySet().sorted().joinToString(",", "{", "}") { "\"$it\":" + canon(v.get(it)) }
        is JSONArray -> (0 until v.length()).joinToString(",", "[", "]") { canon(v.get(it)) }
        is String -> "\"$v\""
        is Number -> v.toLong().toString()
        else -> v.toString()
    }
    private fun assertJson(msg: String, want: JSONObject, got: JSONObject) = assertEquals(msg, canon(want), canon(got))

    // ------------------------------------------------------------- (a) norm(): the Brain's own outputs

    /** Each right-hand side is what brain/brain/screen.py norm() returned for the left (run with python3 on 29 Nov):
     *  lowercase, U+2011 and U+2010 to "-", every run of what Python's \s matches to one space, stripped. */
    @Test fun normMatchesTheBrainsNorm() {
        val cases = listOf(
            "Enter\nPIN" to "enter pin", "Enter  PIN" to "enter pin", "Enter 6\u2011digit PIN" to "enter 6-digit pin",
            "Enter 6\u2010digit PIN" to "enter 6-digit pin", "Security\nPIN" to "security pin", "Net\u00A0Banking" to "net banking",
            "  Card\tNumber \r\n" to "card number", "Pay\u202F₹500" to "pay ₹500", "UPI\u3000PIN" to "upi pin",
            "a\u2028b\u2029c" to "a b c", "x\u0085y\u1680z" to "x y z", "p\u001Cq\u001Fr" to "p q r",
            "Zero\u200Bwidth" to "zero\u200Bwidth", "Pay\u2007₹" to "pay ₹", "ENTER\u00A0\u00A0UPI\u00A0PIN" to "enter upi pin",
            "" to "", "\u00A0" to "", "Dash \u2012 and \u2013 stay" to "dash \u2012 and \u2013 stay")
        for ((s, want) in cases) assertEquals(s, want, ScreenReader.norm(s))
    }

    /** Every character Python's \s matches (python3, 29 Nov), and nothing else in the BMP's usual spaces. */
    @Test fun normTreatsExactlyPythonsWhitespaceAsSpace() {
        val py = listOf(0x9, 0xa, 0xb, 0xc, 0xd, 0x1c, 0x1d, 0x1e, 0x1f, 0x20, 0x85, 0xa0, 0x1680, 0x2000, 0x2001, 0x2002, 0x2003,
            0x2004, 0x2005, 0x2006, 0x2007, 0x2008, 0x2009, 0x200a, 0x2028, 0x2029, 0x202f, 0x205f, 0x3000)
        for (c in 0..0xFFFF) {
            if (c in 0xD800..0xDFFF) continue
            val ch = c.toChar()
            val got = ScreenReader.norm("a${ch}b")
            if (c in py) assertEquals("U+%04X".format(c), "a b", got)
            else if (ch != '\u2011' && ch != '\u2010' && ch.lowercaseChar() == ch && ch.uppercaseChar() == ch)
                assertEquals("U+%04X".format(c), "a${ch}b", got)
        }
    }

    // ------------------------------------------------------------- (a) PIN pads, the reviewer's cases

    private val pinCases = listOf("Enter\nPIN", "Enter  PIN", "Enter 6\u2011digit PIN", "Security\nPIN",
        "Enter 6\u2010digit PIN", "Enter\u00A0UPI\u00A0PIN", "Set\u00A0PIN")

    @Test fun pinWordsWithLineBreaksSpacesAndNonBreakingHyphensAreAPinPad() {
        for (t in pinCases) {
            assertTrue(t, ScreenReader.isPin(dump(SETTINGS, node(1, t, SETTINGS))))
            assertTrue("desc: $t", ScreenReader.isPin(dump(SETTINGS, node(1, "", SETTINGS, desc = t))))
        }
    }

    /** The digit keys are read through norm() too: the Brain's upi.is_pin counts norm(label) in "0".."9", so a key
     *  "5" followed by U+0085 (which Kotlin's trim() keeps) is still a key. */
    @Test fun digitKeysAreReadAsTheBrainReadsThem() {
        val keys = (0..9).map { node(10 + it, "$it\u0085", SETTINGS, click = true) }.toTypedArray()
        assertTrue(ScreenReader.isPin(dump(SETTINGS, *keys)))
        assertTrue(seal(SETTINGS, *keys).optBoolean("pin"))
        assertFalse(ScreenReader.isPin(dump(SETTINGS, *keys.take(8).toTypedArray())))
    }

    /** seal() decides the PIN pad from the whole lines: the whole dump, then the mark. */
    @Test fun sealMarksThePinPadFromNormalisedWords() {
        for (t in pinCases) {
            val got = seal(SETTINGS, node(1, t, SETTINGS), node(2, "Cancel", SETTINGS, click = true))
            assertJson(t, JSONObject().put("package", SETTINGS).put("nodes", JSONArray(listOf(out(1, t), out(2, "Cancel", true))))
                .put("pin", true).put("secret", true), got)
        }
        // DigiLocker's "Security\nPIN": every digit goes, and the pad is still told first
        val dl = seal(DL, node(1, "Security\nPIN", DL), node(2, "Enter 6\u2011digit PIN", DL, click = true, cls = "EditText"))
        assertJson("dl", JSONObject().put("package", DL).put("nodes", JSONArray(listOf(out(1, "Security\nPIN"),
            out(2, "Enter ••••\u2011digit PIN", true, "EditText")))).put("pin", true).put("idApp", true).put("secret", true), dl)
    }

    /** Decision 111 holds with the new matching: in a message app the words are a message's text. */
    @Test fun inAMessageAppNormalisedPinWordsAreStillNotAPad() {
        for (t in pinCases) {
            assertFalse(t, seal(WA, node(1, t, WA)).optBoolean("pin"))
            assertFalse(t, ScreenReader.isPin(dump(WA, node(1, t, WA))))
        }
    }

    @Test fun ordinaryWordsAreNotAPinPad() {
        for (t in listOf("Pincode 302001", "Spinner", "Open\nSettings", "Opinion\u00A0poll"))
            assertFalse(t, ScreenReader.isPin(dump(SETTINGS, node(1, t, SETTINGS))))
    }

    // ------------------------------------------------------------- (a) payment words

    @Test fun paymentWordsWithANoBreakSpaceOrALineBreakAreAPaymentScreen() {
        for (t in listOf("Net\u00A0Banking", "Net\nbanking", "Card\u00A0Number", "Pay\u00A0₹500", "Pay\u202F₹ 500", "Enter  UPI PIN"))
            for (d in listOf(dump(CHROME, node(1, t, CHROME)), dump(CHROME, node(1, "", CHROME, desc = t)))) {
                assertTrue(t, ScreenReader.isPaymentWords(d)); assertTrue(t, ScreenReader.isPayment(d)); assertTrue(t, ScreenReader.isPrivate(d))
            }
        assertFalse(ScreenReader.isPaymentWords(dump(CHROME, node(1, "Network\u00A0settings", CHROME))))
    }

    @Test fun aMenuEntryThatOnlyNamesPaymentsIsStillNotAPaymentScreen() {
        // U+0085 (NEXT LINE): Python's \s strips it, Kotlin's trim() does not; the Brain reads "payments" here
        for (t in listOf("Payment", "Payments\u00A0", "\nभुगतान", "Payments.", "Payments\u0085"))
            assertFalse(t, ScreenReader.isPaymentWords(dump(WA, node(1, t, WA, click = true))))
        // the same words not tappable are a payment screen
        assertTrue(ScreenReader.isPaymentWords(dump(WA, node(1, "Payments\u00A0", WA))))
    }

    // ------------------------------------------------------------- (b) P7: which of her words are redacted

    @Test fun herWordsLoseEveryDigitInDigiLockerOrItsTask() {
        val home = seal(SETTINGS, node(1, "Wi-Fi", SETTINGS, click = true))
        val dl = seal(DL, node(1, "Issued Documents", DL, click = true))
        val split = seal(CHROME, node(1, "News", CHROME), node(2, "Issued Documents", DL), visible = setOf(CHROME, DL))
        val dlPad = ScreenReader.forBrain(seal(DL, node(1, "Security PIN", DL)))
        val said = "mera code 48 hai aur 500 bhejo"
        fun r(task: String?, scr: JSONObject) = Secrets.redactSpeech(said, ScreenReader.idSpeech(task, scr))
        assertEquals("mera code •••• hai aur •••• bhejo", r("digilocker", home))   // her Task, on any screen
        assertEquals("mera code •••• hai aur •••• bhejo", r(null, dl))
        assertEquals("mera code •••• hai aur •••• bhejo", r("upi", dl))
        assertEquals("mera code •••• hai aur •••• bhejo", r(null, split))           // DigiLocker in split screen
        assertEquals("mera code •••• hai aur •••• bhejo", r(null, dlPad))           // its PIN pad (only marks left)
        assertEquals("mera code •••• hai aur •••• bhejo", r(null, dump(DL, node(1, "Home", DL))))   // by package alone
        // elsewhere the amount stays (the money Task needs it); a 7+ run still goes
        assertEquals(said, r(null, home)); assertEquals(said, r("upi", seal(GPAY, node(1, "Ramesh Kumar", GPAY))))
        assertEquals("number •••• hai", Secrets.redactSpeech("number 98765 43210 hai", ScreenReader.idSpeech(null, home)))
        assertFalse(ScreenReader.idSpeech(null, home)); assertFalse(ScreenReader.idSpeech("wifi", home))
        assertTrue(ScreenReader.idSpeech("digilocker", home)); assertTrue(ScreenReader.idSpeech(null, dl))
    }

    // ------------------------------------------------------------- (b) P8: what /ask and /step send

    @Test fun fromAPinPadOnlyThatItIsOneLeavesForTheBrain() {
        val gpayPad = seal(GPAY, node(1, "Enter UPI PIN", GPAY), node(2, "Ramesh Kumar", GPAY), node(3, "₹500", GPAY))
        assertJson("gpay", JSONObject().put("package", GPAY).put("pin", true).put("nodes", JSONArray()).put("device", JSONObject())
            .put("moneyApp", true), ScreenReader.forBrain(gpayPad))
        val dlPad = seal(DL, node(1, "Security\nPIN", DL), node(2, "Welcome, Sunita", DL))
        assertJson("dl", JSONObject().put("package", DL).put("pin", true).put("nodes", JSONArray()).put("device", JSONObject())
            .put("idApp", true), ScreenReader.forBrain(dlPad))
        // a pad known by its keys only, from a raw dump with a device block: nothing of it goes
        val keys = (0..9).map { node(10 + it, "$it", SETTINGS, click = true) }.toTypedArray()
        val raw = dump(SETTINGS, node(1, "Sunita's phone", SETTINGS), *keys).put("device", JSONObject().put("wifiOn", true))
        assertJson("keys", JSONObject().put("package", SETTINGS).put("pin", true).put("nodes", JSONArray()).put("device", JSONObject()),
            ScreenReader.forBrain(raw))
        // decision 112(a) reaches it: "Enter\nPIN" on a dump not yet sealed
        assertJson("norm", JSONObject().put("package", CHROME).put("pin", true).put("nodes", JSONArray()).put("device", JSONObject()),
            ScreenReader.forBrain(dump(CHROME, node(1, "Enter\nPIN", CHROME), node(2, "Ramesh", CHROME))))
    }

    @Test fun anOrdinaryScreenGoesAsSealedTheSameObject() {
        val s = seal(SETTINGS, node(1, "Wi-Fi", SETTINGS, click = true), node(2, "Sharma Home 1234", SETTINGS))
        val before = canon(s)
        assertSame(s, ScreenReader.forBrain(s)); assertEquals(before, canon(ScreenReader.forBrain(s)))
        // a message naming a PIN in WhatsApp is the message, not a pad (decision 111): it goes, already masked
        val wa = seal(WA, node(1, "Share your MPIN 4821 now", WA))
        assertSame(wa, ScreenReader.forBrain(wa))
        assertEquals("Share your MPIN •••• now", wa.getJSONArray("nodes").getJSONObject(0).getString("text"))
    }

    @Test fun whereHerFingerLandedOnAPinPadIsNeverSent() {
        val tap = Rect(10, 20, 30, 40)
        val pad = ScreenReader.forBrain(seal(GPAY, node(1, "Enter UPI PIN", GPAY)))
        assertNull(ScreenReader.tapFor(pad, tap))
        assertNull(ScreenReader.tapFor(seal(GPAY, node(1, "Enter UPI PIN", GPAY)), tap))
        assertNull(ScreenReader.tapFor(dump(SETTINGS, node(1, "Enter\u00A0PIN", SETTINGS)), tap))
        assertSame(tap, ScreenReader.tapFor(seal(SETTINGS, node(1, "Wi-Fi", SETTINGS)), tap))
        assertNull(ScreenReader.tapFor(seal(SETTINGS, node(1, "Wi-Fi", SETTINGS)), null))
    }

    // ------------------------------------------------------------- (b) P11: nothing drawn over a payment screen

    @Test fun nothingIsDrawnOverAPaymentScreen() {
        val bank = dump(CHROME, node(1, "Net banking", CHROME), node(2, "Continue", CHROME, click = true))
        val bankNbsp = dump(CHROME, node(1, "Net\u00A0Banking", CHROME), node(2, "Continue", CHROME, click = true))
        val gpay = seal(GPAY, node(1, "Ramesh Kumar", GPAY, click = true))
        val gpaySplit = seal(SETTINGS, node(1, "Wi-Fi", SETTINGS), node(2, "Ramesh", GPAY), visible = setOf(SETTINGS, GPAY))
        val anyPad = ScreenReader.forBrain(seal(SETTINGS, node(1, "Enter PIN", SETTINGS)))
        val dlPad = ScreenReader.forBrain(seal(DL, node(1, "Security PIN", DL)))
        val dlFee = seal(DL, node(1, "Pay ₹ 30 fee", DL), node(2, "Proceed", DL, click = true))
        val settings = seal(SETTINGS, node(1, "Wi-Fi", SETTINGS, click = true))
        for (k in listOf("tap", "pause", "question", "blind", "shy", "wait", "home", "back", "scroll", "swipe_down")) {
            assertTrue(k, ScreenReader.stopsDrawing(k, null, bank))
            assertTrue(k, ScreenReader.stopsDrawing(k, null, bankNbsp))
            assertTrue(k, ScreenReader.stopsDrawing(k, "upi", bank))          // the money Task, but not a UPI app
            assertTrue(k, ScreenReader.stopsDrawing(k, null, gpay))
            assertTrue(k, ScreenReader.stopsDrawing(k, "wifi", gpay))         // another Task inside a UPI app
            assertTrue(k, ScreenReader.stopsDrawing(k, "digilocker", gpay))
            assertTrue(k, ScreenReader.stopsDrawing(k, null, gpaySplit))
            assertTrue(k, ScreenReader.stopsDrawing(k, null, anyPad))
            assertTrue(k, ScreenReader.stopsDrawing(k, "upi", dlPad))         // DigiLocker's PIN outside its Task
            assertTrue(k, ScreenReader.stopsDrawing(k, null, dlPad))
            assertTrue(k, ScreenReader.stopsDrawing(k, "digilocker", dlFee))  // payment words inside DigiLocker
            assertFalse(k, ScreenReader.stopsDrawing(k, "upi", gpay))         // the money Task in its app draws
            assertFalse(k, ScreenReader.stopsDrawing(k, "upi", gpaySplit))
            assertFalse(k, ScreenReader.stopsDrawing(k, "digilocker", dlPad)) // decision 98: her Task carries on
            assertFalse(k, ScreenReader.stopsDrawing(k, null, settings))
            assertFalse(k, ScreenReader.stopsDrawing(k, "upi", settings))
        }
        for (k in listOf("done", "stop")) for (s in listOf(bank, gpay, anyPad, dlFee, settings)) {
            assertFalse(k, ScreenReader.stopsDrawing(k, null, s))
            assertFalse(k, ScreenReader.stopsDrawing(k, "wifi", s))
        }
    }

    /** Decision 93(c): an answer with no Step on a payment screen is never spoken or pointed. */
    @Test fun anAnswerWithNoStepOnAPaymentScreenIsSilenced() {
        val bank = dump(CHROME, node(1, "Net\u00A0Banking", CHROME))
        val gpay = seal(GPAY, node(1, "Ramesh Kumar", GPAY))
        val settings = seal(SETTINGS, node(1, "Wi-Fi", SETTINGS))
        val answer = JSONObject().put("say", "यह मैसेज ठगी जैसा है")
        val step = JSONObject(answer.toString()).put("step", JSONObject().put("kind", "tap"))
        assertTrue(ScreenReader.silencesAnswer(answer) { bank })
        assertTrue(ScreenReader.silencesAnswer(answer) { gpay })
        assertTrue(ScreenReader.silencesAnswer(answer) { ScreenReader.forBrain(seal(SETTINGS, node(1, "Enter PIN", SETTINGS))) })
        assertFalse(ScreenReader.silencesAnswer(answer) { settings })
        var looked = 0
        assertFalse(ScreenReader.silencesAnswer(step) { looked++; gpay })   // a Step is checked by stopsDrawing instead
        assertEquals("the screen is read only for an answer with no Step", 0, looked)
    }

    // ------------------------------------------------------------- (b) P10: the share offer

    @Test fun theShareOfferIsShownOnlyOnAScreenThatIsNotPrivate() {
        val settings = seal(SETTINGS, node(1, "Wi-Fi", SETTINGS, click = true))
        val privateOnes = mapOf(
            "payment words" to dump(CHROME, node(1, "Net\u00A0Banking", CHROME)),
            "upi app" to seal(GPAY, node(1, "Ramesh Kumar", GPAY)),
            "upi split" to seal(SETTINGS, node(1, "Wi-Fi", SETTINGS), node(2, "Ramesh", GPAY), visible = setOf(SETTINGS, GPAY)),
            "pin pad" to ScreenReader.forBrain(seal(SETTINGS, node(1, "Enter\nPIN", SETTINGS))),
            "digilocker" to seal(DL, node(1, "Issued Documents", DL)),
            "digilocker split" to seal(CHROME, node(1, "News", CHROME), node(2, "Home", DL), visible = setOf(CHROME, DL)),
            "sms" to seal(SMS, node(1, "Hello", SMS)),
            "shade" to seal(SYSUI, node(1, "Battery saver", SYSUI).put("_big", true)),
            "secret" to seal(CHROME, node(1, "Your verification code", CHROME)))
        assertTrue(ScreenReader.mayOfferShare(true) { settings })
        for ((k, s) in privateOnes) {
            assertTrue(k, ScreenReader.isPrivate(s))
            assertFalse(k, ScreenReader.mayOfferShare(true) { s })
            assertFalse(k, ScreenReader.mayOfferShare(false) { s })
        }
        var looked = 0
        assertFalse(ScreenReader.mayOfferShare(false) { looked++; settings })
        assertEquals("the screen is read only when the Brain offers a share", 0, looked)
    }
}
