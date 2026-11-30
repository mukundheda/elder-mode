package app.eldermode

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** Build 11, Codex round 4 finding 1 (decision 97): inside DigiLocker no digit leaves the phone, however few.
 *  These run the phone's own seal() on the JVM; the dump it is given is what the accessibility walk collects. */
class PrivacyTest {
    private val DL = "com.digilocker.android"
    private val GPAY = "com.google.android.apps.nbu.paisa.user"
    private val CHROME = "com.android.chrome"
    private val SYSUI = "com.android.systemui"

    private fun node(id: Int, text: String, win: String, click: Boolean = false, cls: String = "TextView", desc: String = "") =
        JSONObject().put("id", id).put("text", text).put("desc", desc).put("cls", cls).put("viewId", "")
            .put("click", click).put("bounds", JSONArray(listOf(0, id * 100, 500, id * 100 + 90))).put("_win", win)

    private fun seal(pkg: String, vararg n: JSONObject, visible: Set<String> = setOf(pkg), truncated: Boolean = false) =
        ScreenReader.seal(pkg, visible, JSONArray(n.toList()), truncated)

    private fun allText(o: JSONObject): String {
        val ns = o.getJSONArray("nodes")
        return (0 until ns.length()).joinToString(" | ") { ns.getJSONObject(it).let { n -> n.optString("text") + " " + n.optString("desc") } }
    }
    private val anyDigit = Regex("[0-9०-९]")

    @Test fun incremental_otp_entry_never_leaves_digilocker() {
        // She types the OTP one digit at a time; Helper looks again after each pause (TYPE_VIEW_TEXT_CHANGED).
        for (typed in listOf("4", "48", "482", "4829", "48291", "482917")) {
            val out = seal(DL, node(1, "Enter OTP", DL), node(2, typed, DL, click = true, cls = "EditText"))
            assertFalse("$typed -> ${allText(out)}", anyDigit.containsMatchIn(allText(out)))
        }
    }

    @Test fun one_box_per_digit_never_leaves_digilocker() {
        val boxes = (1..6).map { node(it + 1, "${(it * 3) % 10}", DL, click = true, cls = "EditText") }
        val out = seal(DL, node(1, "Enter OTP", DL), *boxes.toTypedArray())
        assertFalse(allText(out), anyDigit.containsMatchIn(allText(out)))
    }

    @Test fun pin_fragment_and_hindi_digits_never_leave_digilocker() {
        for (t in listOf("1", "12", "123", "१२३", "PIN: 9 1", "x1x2")) {
            val out = seal(DL, node(1, t, DL), node(2, "hint", DL, desc = t))
            assertFalse("$t -> ${allText(out)}", anyDigit.containsMatchIn(allText(out)))
        }
    }

    @Test fun digilocker_in_split_screen_is_masked_too() {
        // DigiLocker's document view has a "Split Screen" button (read on his Pixel): the app above may be another one.
        val out = seal(CHROME, node(1, "Search", CHROME, click = true), node(2, "1234 5678 9012", DL), node(3, "12", DL),
            visible = setOf(CHROME, DL))
        assertFalse(allText(out), anyDigit.containsMatchIn(allText(out)))
    }

    @Test fun digilocker_anywhere_on_screen_marks_the_dump_so_her_words_are_masked_too() {
        assertTrue(seal(CHROME, node(1, "Search", CHROME), node(2, "x", DL), visible = setOf(CHROME, DL)).optBoolean("idApp"))
        assertTrue(seal(DL, node(1, "Home", DL)).optBoolean("idApp"))
        assertFalse(seal(GPAY, node(1, "Pay", GPAY)).has("idApp"))
    }

    @Test fun an_otp_notification_over_digilocker_is_masked() {
        val out = seal(DL, node(1, "Your OTP is 482", SYSUI), node(2, "Enter OTP", DL), visible = setOf(SYSUI, DL))
        assertFalse(allText(out), anyDigit.containsMatchIn(allText(out)))
    }

    @Test fun a_digilocker_pin_pad_is_still_a_pin_pad_after_masking() {
        val keys = (0..9).map { node(it + 1, "$it", DL, click = true, cls = "Button") }
        val out = seal(DL, *keys.toTypedArray())
        assertTrue(ScreenReader.isPin(out))
        assertFalse(allText(out), anyDigit.containsMatchIn(allText(out)))
    }

    @Test fun the_window_tag_never_leaves_the_phone() {
        val out = seal(GPAY, node(1, "Pay", GPAY, click = true), node(2, "x", SYSUI), visible = setOf(GPAY, SYSUI))
        assertFalse(out.toString().contains("_win"))
    }

    @Test fun upi_amounts_stay_readable_and_numbers_do_not() {
        // Unchanged rule (build 8, 9): in a UPI app a run of 4+ digits goes, the amount she types stays.
        val out = seal(GPAY, node(1, "₹500", GPAY), node(2, "₹1,000", GPAY), node(3, "98765 43210", GPAY))
        val ns = out.getJSONArray("nodes")
        assertEquals(listOf("₹500", "₹1,000", "••••"), (0 until 3).map { ns.getJSONObject(it).getString("text") })
    }

    @Test fun a_upi_app_in_split_screen_masks_its_numbers() {
        val out = seal(CHROME, node(1, "Search", CHROME), node(2, "98765 43210", GPAY), visible = setOf(CHROME, GPAY))
        assertFalse(allText(out), Regex("\\d{4}").containsMatchIn(allText(out)))
    }

    @Test fun other_apps_are_left_as_they_were() {
        val out = seal("com.android.settings", node(1, "Sharma Home 2024", "com.android.settings"))
        assertEquals("Sharma Home 2024", out.getJSONArray("nodes").getJSONObject(0).getString("text"))
    }

    // ------------------------------------------------------------- build 12: lock screen and notification shade (decision 102)
    // Build 11's probe saw the lock screen send 24 digits to the Brain: an OTP notification there left the phone as shown.

    private val SETTINGS = "com.android.settings"
    private val LAUNCHER = "com.google.android.apps.nexuslauncher"
    private val otpShaped = Regex("[0-9०-९](?:[ \\-]?[0-9०-९]){3,}")

    @Test fun an_otp_notification_on_the_lock_screen_never_leaves_the_phone() {
        for (t in listOf("Your OTP is 4829", "482917 is your verification code", "Code 48291734", "OTP 4829 17",
                "OTP 482-917", "आपका OTP ४८२९१७ है", "Call 9876543210 now", "+91 98765 43210")) {
            val out = seal(SYSUI, node(1, t, SYSUI), node(2, "", SYSUI, desc = t), visible = setOf(SYSUI))
            assertFalse("$t -> ${allText(out)}", otpShaped.containsMatchIn(allText(out)))
        }
    }

    @Test fun the_notification_shade_over_an_app_is_masked_and_the_app_is_not() {
        // The shade pulled down over Settings: the shade's lines are masked; Settings' own rows are as they were.
        val out = seal(SYSUI, node(1, "Messages • 482917 is your OTP", SYSUI), node(2, "Sharma Home 2024", SETTINGS),
            visible = setOf(SYSUI, SETTINGS))
        val ns = out.getJSONArray("nodes")
        // Review round 5 (decision 105): this shade line names a secret ("OTP"), so the WHOLE screen now gets the 4+
        // rule and Settings' "2024" goes too (stricter than build 12). The per-window property of decision 102 is still
        // held below, with a shade line that names no secret.
        assertEquals(listOf("Messages • •••• is your OTP", "Sharma Home ••••"), (0 until 2).map { ns.getJSONObject(it).getString("text") })
        val plain = seal(SYSUI, node(1, "Ramesh • call me on 98765 43210", SYSUI), node(2, "Sharma Home 2024", SETTINGS),
            visible = setOf(SYSUI, SETTINGS))
        val ps = plain.getJSONArray("nodes")
        assertEquals(listOf("Ramesh • call me on ••••", "Sharma Home 2024"), (0 until 2).map { ps.getJSONObject(it).getString("text") })
    }

    @Test fun the_status_bar_does_not_mask_the_app_under_it() {
        // The status bar is a systemui window on every screen: the rule follows the window a line came from, not the
        // windows she can see, or every app's numbers would go.
        val out = seal(SETTINGS, node(1, "12:45", SYSUI), node(2, "Sharma Home 2024", SETTINGS), node(3, "Storage 1024 MB", SETTINGS),
            visible = setOf(SYSUI, SETTINGS))
        val ns = out.getJSONArray("nodes")
        assertEquals(listOf("12:45", "Sharma Home 2024", "Storage 1024 MB"), (0 until 3).map { ns.getJSONObject(it).getString("text") })
    }

    @Test fun short_numbers_on_the_lock_screen_stay_readable() {
        // The clock, the date, the battery and a 3-digit count are not OTP-shaped and stay.
        val t = listOf("12:45", "Sun, 29 Nov", "85%", "3 new messages", "₹500 received", "Wi-Fi 5G")
        val out = seal(LAUNCHER, *t.mapIndexed { i, s -> node(i + 1, s, SYSUI) }.toTypedArray(), visible = setOf(SYSUI, LAUNCHER))
        val ns = out.getJSONArray("nodes")
        assertEquals(t, (0 until t.size).map { ns.getJSONObject(it).getString("text") })
    }

    @Test fun a_wifi_name_with_four_digits_in_the_internet_panel_is_masked_the_known_cost() {
        // Decision 102's cost, pinned: the Internet panel is systemui, so "Sharma Home 2024" there reads "Sharma Home ••••".
        val out = seal(SYSUI, node(1, "Internet", SYSUI), node(2, "Sharma Home 2024", SYSUI, click = true), visible = setOf(SYSUI))
        val ns = out.getJSONArray("nodes")
        assertEquals(listOf("Internet", "Sharma Home ••••"), (0 until 2).map { ns.getJSONObject(it).getString("text") })
        assertFalse(out.toString().contains("_win"))
        assertFalse(out.has("idApp")); assertFalse(out.has("pin")); assertFalse(out.has("doc"))
    }

    @Test fun hindi_digit_runs_are_masked_in_upi_and_message_apps_too() {
        // Same class: the 4+ rule read ASCII digits only on the phone, while the Brain's copy of the pattern (Python)
        // matched every script, so the two disagreed on "९८७६५ ४३२१०".
        val out = seal(GPAY, node(1, "₹५००", GPAY), node(2, "९८७६५ ४३२१०", GPAY))
        val ns = out.getJSONArray("nodes")
        assertEquals(listOf("₹५००", "••••"), (0 until 2).map { ns.getJSONObject(it).getString("text") })
    }

    // ------------------------------------------------------------- round 4's next attack: a cut-off tree

    private fun aadhaarView(): Array<JSONObject> = arrayOf(
        node(1, "Asha Devi", DL), node(2, "xxxxxxxx1234", DL), node(3, "Address:", DL),
        node(4, "", DL, desc = "QR Code"), node(5, "Share", DL, click = true, cls = "Button"))

    @Test fun the_whole_aadhaar_view_is_marked_and_sends_controls_only() {
        val out = seal(DL, *aadhaarView())
        assertEquals("aadhaar", out.optString("doc"))
        assertEquals(1, out.getJSONArray("nodes").length())
        assertFalse(allText(out).contains("Asha"))
    }

    @Test fun a_cut_off_digilocker_screen_is_never_the_document_and_sends_no_text() {
        // The walk stopped at MAX_NODES: whatever was left out may be the box to type in or the "Get Document" button,
        // and the "Address:" label that marks the document view may be the part that was cut.
        val out = seal(DL, *aadhaarView(), truncated = true)
        assertTrue(out.optBoolean("truncated"))
        assertFalse(out.has("doc"))
        val cut = seal(DL, node(1, "Asha Devi", DL), node(2, "C/O Ram, Jaipur", DL), node(3, "Share", DL, click = true), truncated = true)
        assertFalse(allText(cut).contains("Asha")); assertFalse(allText(cut).contains("Jaipur"))
        assertEquals(1, cut.getJSONArray("nodes").length())
    }
}
