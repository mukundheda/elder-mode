package app.eldermode

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** Decision 108(a): the lists the phone and the Brain both keep live once, in brain/tests/fixtures/shared-lists.json.
 *  This holds ScreenReader's own lists equal to it, and then checks that each entry does its job on a screen, so a
 *  list that matches the file but is no longer read would fail too. */
class SharedListsTest {
    // Gradle runs unit tests from the app module: android/app -> brain/tests/fixtures (as SecretsTest does)
    private val lists = JSONObject(File("../../brain/tests/fixtures/shared-lists.json").readText())
    private fun list(k: String): List<String> = lists.getJSONArray(k).let { a -> (0 until a.length()).map { a.getString(it) } }

    private fun screen(pkg: String, vararg n: JSONObject) = JSONObject().put("package", pkg).put("nodes", JSONArray(n.toList()))
    private fun n(text: String, click: Boolean = false, desc: String = "") =
        JSONObject().put("text", text).put("desc", desc).put("click", click)
    private fun win(id: Int, text: String, win: String) =
        JSONObject().put("id", id).put("text", text).put("desc", "").put("cls", "TextView").put("viewId", "")
            .put("click", false).put("bounds", JSONArray(listOf(0, 0, 10, 10))).put("_win", win)

    @Test fun the_phone_keeps_the_same_lists_as_the_file() {
        // sorted, so a missing entry, an extra one, or a repeated one all fail
        assertEquals("upi_apps", list("upi_apps").sorted(), ScreenReader.UPI_APPS.sorted())
        assertEquals("id_apps", list("id_apps").sorted(), ScreenReader.ID_APPS.sorted())
        assertEquals("message_apps", list("message_apps").sorted(), ScreenReader.MESSAGE_APPS.sorted())
        assertEquals("payment_marks", list("payment_marks").sorted(), ScreenReader.PAYMENT_MARKS.sorted())
        assertEquals("menu_entry", list("menu_entry").sorted(), ScreenReader.MENU_ENTRY.sorted())
        assertEquals("pin_marks", list("pin_marks").sorted(), ScreenReader.PIN_MARKS.sorted())
    }

    @Test fun pretend_pay_stays_brain_only() {
        // The file names it as a Brain-only extra: no phone ever runs it, so the phone must not list it.
        for (p in list("upi_apps_brain_only")) assertFalse(p, p in ScreenReader.UPI_APPS)
    }

    @Test fun every_upi_app_marks_the_dump_and_is_private() {
        for (p in list("upi_apps")) {
            val out = ScreenReader.seal(p, setOf(p), JSONArray(listOf(win(1, "98765 43210", p))), false)
            assertTrue(p, out.optBoolean("moneyApp")); assertTrue(p, ScreenReader.isUpiApp(out)); assertTrue(p, ScreenReader.isPrivate(out))
            assertEquals(p, "••••", out.getJSONArray("nodes").getJSONObject(0).getString("text"))
        }
    }

    @Test fun every_id_app_masks_every_digit_and_is_private() {
        for (p in list("id_apps")) {
            val out = ScreenReader.seal(p, setOf(p), JSONArray(listOf(win(1, "Step 2 of 3", p))), false)
            assertTrue(p, out.optBoolean("idApp")); assertTrue(p, ScreenReader.isIdApp(out)); assertTrue(p, ScreenReader.isPrivate(out))
            assertEquals(p, "Step •••• of ••••", out.getJSONArray("nodes").getJSONObject(0).getString("text"))
        }
    }

    @Test fun every_message_app_masks_four_plus_digits() {
        for (p in list("message_apps")) {
            val out = ScreenReader.seal(p, setOf(p), JSONArray(listOf(win(1, "Call 98765 43210, 3 new", p))), false)
            assertEquals(p, "Call ••••, 3 new", out.getJSONArray("nodes").getJSONObject(0).getString("text"))
        }
    }

    @Test fun every_payment_mark_makes_a_payment_screen_in_any_app() {
        for (m in list("payment_marks")) {
            val s = screen("com.android.chrome", n("Search"), n("Please  " + m.uppercase() + " here"))
            assertTrue(m, ScreenReader.isPaymentWords(s)); assertTrue(m, ScreenReader.isPayment(s)); assertTrue(m, ScreenReader.isPrivate(s))
            // in a desc too
            assertTrue(m, ScreenReader.isPaymentWords(screen("com.android.chrome", n("", desc = m))))
        }
        assertFalse(ScreenReader.isPaymentWords(screen("com.android.chrome", n("Search"), n("Pay later"))))
    }

    @Test fun a_tappable_entry_that_only_names_payments_is_not_a_payment_screen() {
        for (m in list("menu_entry")) {
            // WhatsApp's attach sheet: "Payments" is one button among others
            for (label in listOf(m, m.replaceFirstChar { it.uppercase() }, " $m. ", "$m.")) {
                val s = screen("com.whatsapp", n("Gallery", true), n(label, true))
                assertFalse("'$label'", ScreenReader.isPaymentWords(s)); assertFalse("'$label'", ScreenReader.isPrivate(s))
                // the same word read from the desc of a button with no text
                assertFalse("'$label' desc", ScreenReader.isPaymentWords(screen("com.whatsapp", n("", true, desc = label))))
            }
            // not tappable, or more words than the entry: a payment screen
            assertTrue(m, ScreenReader.isPaymentWords(screen("com.whatsapp", n(m))))
            assertTrue(m, ScreenReader.isPaymentWords(screen("com.whatsapp", n("$m failed", true))))
        }
    }

    @Test fun every_pin_mark_makes_a_pin_pad() {
        for (m in list("pin_marks")) {
            assertTrue(m, ScreenReader.isPin(screen("com.android.settings", n("Please " + m.uppercase()))))
            assertTrue(m, ScreenReader.isPin(screen("com.android.settings", n("", desc = m))))
            assertTrue(m, ScreenReader.isPayment(screen("com.android.settings", n(m))))
        }
        assertFalse(ScreenReader.isPin(screen("com.android.settings", n("Pincode"), n("Spinner"))))
    }
}
