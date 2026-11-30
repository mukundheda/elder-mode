package app.eldermode

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Round 5b (reviewer B's test gaps): code that no phone test could fail on. The PIN pad's nine keys, the document
 *  view's two labels and the Aadhaar mark (decision 100), and the WHOLE output of the document view (every control, its
 *  text emptied, its desc cut to 30), pinned on seal()'s real output rather than by reading the source. */
class Round5bTest {
    private val DL = "com.digilocker.android"
    private val GPAY = "com.google.android.apps.nbu.paisa.user"
    private val CHROME = "com.android.chrome"
    private val SETTINGS = "com.android.settings"

    private fun node(id: Int, text: String, win: String, click: Boolean = false, cls: String = "TextView", desc: String = "") =
        JSONObject().put("id", id).put("text", text).put("desc", desc).put("cls", cls).put("viewId", "")
            .put("click", click).put("bounds", JSONArray(listOf(0, id * 100, 500, id * 100 + 90))).put("_win", win)

    /** What leaves the phone for that node: the same fields with the window tag gone and text/desc as given. */
    private fun out(id: Int, text: String, click: Boolean = false, cls: String = "TextView", desc: String = "") =
        JSONObject().put("id", id).put("text", text).put("desc", desc).put("cls", cls).put("viewId", "")
            .put("click", click).put("bounds", JSONArray(listOf(0, id * 100, 500, id * 100 + 90)))

    private fun seal(pkg: String, vararg n: JSONObject, visible: Set<String> = setOf(pkg), truncated: Boolean = false) =
        ScreenReader.seal(pkg, visible, JSONArray(n.toList()), truncated)

    /** One canonical string for a JSON value (keys sorted), so a whole output is compared at once. */
    private fun canon(v: Any?): String = when (v) {
        is JSONObject -> v.keySet().sorted().joinToString(",", "{", "}") { "\"$it\":" + canon(v.get(it)) }
        is JSONArray -> (0 until v.length()).joinToString(",", "[", "]") { canon(v.get(it)) }
        is String -> "\"$v\""
        is Number -> v.toLong().toString()
        else -> v.toString()
    }
    private fun assertJson(want: JSONObject, got: JSONObject) = assertEquals(canon(want), canon(got))
    private fun dump(pkg: String, vararg n: JSONObject) = JSONObject().put("package", pkg).put("nodes", JSONArray(n.toList()))

    // ------------------------------------------------------------- K9: a pad of nine keys is a PIN pad

    private fun pad(keys: List<String>, click: Boolean = true, desc: Boolean = false) = dump(GPAY,
        *keys.mapIndexed { i, k -> JSONObject().put("text", if (desc) "" else k).put("desc", if (desc) k else "").put("click", click) }.toTypedArray())

    @Test fun nine_digit_keys_are_a_pin_pad_and_eight_are_not() {
        assertTrue(ScreenReader.isPin(pad((1..9).map { "$it" })))
        assertTrue(ScreenReader.isPin(pad((0..8).map { "$it" })))
        assertTrue("keys named in desc", ScreenReader.isPin(pad((1..9).map { "$it" }, desc = true)))
        assertFalse(ScreenReader.isPin(pad((1..8).map { "$it" })))
        assertFalse("keys she cannot tap", ScreenReader.isPin(pad((0..9).map { "$it" }, click = false)))
        assertFalse("the same key ten times", ScreenReader.isPin(pad(List(10) { "1" })))
        assertFalse("two-digit buttons", ScreenReader.isPin(pad((10..19).map { "$it" })))
        assertFalse("letters", ScreenReader.isPin(pad(listOf("a", "b", "c", "d", "e", "f", "g", "h", "i", "j"))))
        assertFalse(ScreenReader.isPin(JSONObject().put("package", GPAY)))
        assertTrue("the seal's mark alone", ScreenReader.isPin(JSONObject().put("pin", true)))
    }

    @Test fun a_nine_key_pad_in_digilocker_is_told_before_its_digits_are_masked() {
        val keys = (1..9).map { node(it, "$it", DL, click = true, cls = "Button") }
        val sealed = seal(DL, *keys.toTypedArray())
        assertTrue(sealed.optBoolean("pin"))
        val eight = seal(DL, *keys.take(8).toTypedArray())
        assertFalse(eight.has("pin")); assertFalse(ScreenReader.isPin(eight))
    }

    // ------------------------------------------------------------- K11, K12: which DigiLocker screen is the document

    private fun aadhaarView() = arrayOf(
        node(1, "Asha Devi", DL), node(2, "xxxxxxxx1234", DL), node(3, "Address:", DL),
        node(4, "C/O Ram Kumar, 12 MG Road, Jaipur 302001", DL), node(5, "", DL, cls = "ImageView", desc = "QR Code"),
        node(6, "Share", DL, click = true, cls = "Button", desc = "Share this document with another app"),
        node(7, "Split Screen", DL, click = true, cls = "Button", desc = "Split Screen 2 apps side by side view"))

    /** The document view sends its tappable controls only: text "" (K4) and desc cut to 30 (K5), after masking. */
    private fun controlsOnly() = JSONArray(listOf(
        out(6, "", true, "Button", "Share this document with anoth"),
        out(7, "", true, "Button", "Split Screen •••• apps side by")))

    @Test fun the_whole_output_of_the_aadhaar_view() {
        // "QR Code" names a secret ("code", decision 105/107(a)), so the dump is marked secret too: the known cost.
        val want = JSONObject().put("package", DL).put("nodes", controlsOnly()).put("doc", "aadhaar").put("idApp", true).put("secret", true)
        assertJson(want, seal(DL, *aadhaarView()))
    }

    @Test fun another_document_is_other_and_sends_controls_only() {
        // A PAN card: the same view, no "xxxxxxxx" + four digits
        val pan = aadhaarView().also { it[1] = node(2, "ABCDE1234F", DL) }
        val want = JSONObject().put("package", DL).put("nodes", controlsOnly()).put("doc", "other").put("idApp", true).put("secret", true)
        assertJson(want, seal(DL, *pan))
        // the Aadhaar mark is exactly eight x's then the four (masked) digits
        for (t in listOf("xxxxxxx1234", "xxxxxxxxx1234", "xxxxxxxx 1234", "Aadhaar xxxxxxxx1234", "12341234"))
            assertEquals(t, "other", seal(DL, *aadhaarView().also { it[1] = node(2, t, DL) }).getString("doc"))
        assertEquals("aadhaar", seal(DL, *aadhaarView().also { it[1] = node(2, " XXXXXXXX1234 ", DL) }).getString("doc"))
    }

    @Test fun a_qr_code_without_address_is_not_the_document_view() {
        val got = seal(DL, node(1, "Asha Devi", DL), node(2, "xxxxxxxx1234", DL), node(3, "", DL, cls = "ImageView", desc = "QR Code"),
            node(4, "Share", DL, click = true, cls = "Button"))
        val want = JSONObject().put("package", DL).put("idApp", true).put("secret", true).put("nodes", JSONArray(listOf(
            out(1, "Asha Devi"), out(2, "xxxxxxxx••••"), out(3, "", cls = "ImageView", desc = "QR Code"), out(4, "Share", true, "Button"))))
        assertJson(want, got)
    }

    @Test fun an_address_without_a_qr_code_is_not_the_document_view() {
        val got = seal(DL, node(1, "Address:", DL), node(2, "Jaipur 302001", DL), node(3, "xxxxxxxx1234", DL),
            node(4, "Share", DL, click = true, cls = "Button"))
        val want = JSONObject().put("package", DL).put("idApp", true).put("nodes", JSONArray(listOf(
            out(1, "Address:"), out(2, "Jaipur ••••"), out(3, "xxxxxxxx••••"), out(4, "Share", true, "Button"))))
        assertJson(want, got)
    }

    @Test fun the_labels_count_in_hindi_and_in_any_case() {
        val hindi = aadhaarView().also { it[2] = node(3, "पता:", DL) }
        assertEquals("aadhaar", seal(DL, *hindi).getString("doc"))
        val cased = aadhaarView().also { it[2] = node(3, " ADDRESS: ", DL); it[4] = node(5, "", DL, cls = "ImageView", desc = "qr code") }
        assertEquals("aadhaar", seal(DL, *cased).getString("doc"))
        // near misses are not the labels
        assertFalse(seal(DL, *aadhaarView().also { it[2] = node(3, "Address", DL) }).has("doc"))
        assertFalse(seal(DL, *aadhaarView().also { it[2] = node(3, "Address: Jaipur", DL) }).has("doc"))
        assertFalse(seal(DL, *aadhaarView().also { it[4] = node(5, "", DL, desc = "QR Code scanner") }).has("doc"))
    }

    @Test fun the_same_labels_outside_digilocker_are_an_ordinary_screen() {
        val got = seal(CHROME, node(1, "Address:", CHROME), node(2, "", CHROME, desc = "QR Code"), node(3, "Share", CHROME, click = true))
        assertFalse(got.has("doc")); assertFalse(got.has("idApp"))
        assertEquals(listOf("Address:", "", "Share"), (0 until 3).map { got.getJSONArray("nodes").getJSONObject(it).getString("text") })
    }

    @Test fun the_whole_output_of_a_cut_off_digilocker_screen() {
        // a cut-off tree is never the document (no "doc"), and sends controls only, cut the same way
        val want = JSONObject().put("package", DL).put("nodes", controlsOnly()).put("truncated", true).put("idApp", true).put("secret", true)
        assertJson(want, seal(DL, *aadhaarView(), truncated = true))
    }

    // ------------------------------------------------------------- the same class: other outputs pinned whole

    @Test fun the_whole_output_of_an_ordinary_screen_keeps_every_field() {
        val toggle = node(2, "Wi-Fi", SETTINGS, click = true, cls = "Switch").put("checked", true).put("range", JSONArray(listOf(0.0, 10.0, 3.0)))
        val want = JSONObject().put("package", SETTINGS).put("nodes", JSONArray(listOf(
            out(1, "Sharma Home 2024"), out(2, "Wi-Fi", true, "Switch").put("checked", true).put("range", JSONArray(listOf(0, 10, 3))))))
        assertJson(want, seal(SETTINGS, node(1, "Sharma Home 2024", SETTINGS), toggle))
        // cut off but not DigiLocker: the words stay, and the Brain is told it was cut
        val cut = seal(SETTINGS, node(1, "Sharma Home 2024", SETTINGS), truncated = true)
        assertJson(JSONObject().put("package", SETTINGS).put("truncated", true).put("nodes", JSONArray(listOf(out(1, "Sharma Home 2024")))), cut)
    }

    @Test fun the_whole_output_of_a_pin_pad_is_that_it_is_one() {
        val keys = (0..9).map { node(it + 1, "$it", DL, click = true, cls = "Button") }
        val sealed = seal(CHROME, node(20, "Enter OTP", CHROME), *keys.toTypedArray(), visible = setOf(CHROME, DL, GPAY))
        val want = JSONObject().put("package", CHROME).put("pin", true).put("nodes", JSONArray()).put("device", JSONObject())
            .put("idApp", true).put("moneyApp", true)
        assertJson(want, ScreenReader.pinOnly(sealed))    // no secret, shade or smsApp mark, no node, no device field
        assertJson(JSONObject().put("package", SETTINGS).put("pin", true).put("nodes", JSONArray()).put("device", JSONObject()),
            ScreenReader.pinOnly(dump(SETTINGS, JSONObject().put("text", "Enter PIN"))))
    }

    @Test fun a_dump_without_the_secret_mark_is_read_by_its_words() {
        // namesSecret's fallback (a dump that did not come from seal): the words on it still count, text or desc
        assertTrue(ScreenReader.namesSecret(dump(CHROME, JSONObject().put("text", "Enter OTP"))))
        assertTrue(ScreenReader.namesSecret(dump(CHROME, JSONObject().put("text", "").put("desc", "Verification code"))))
        assertTrue(ScreenReader.namesSecret(dump(CHROME, JSONObject().put("text", "आपका पिन"))))
        assertTrue(ScreenReader.namesSecret(JSONObject().put("secret", true)))
        assertFalse(ScreenReader.namesSecret(dump(CHROME, JSONObject().put("text", "Pincode 302001"))))
        assertFalse(ScreenReader.namesSecret(JSONObject().put("package", CHROME)))
        assertTrue(ScreenReader.isPrivate(dump(CHROME, JSONObject().put("text", "Enter OTP"))))
    }
}
