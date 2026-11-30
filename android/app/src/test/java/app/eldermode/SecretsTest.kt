package app.eldermode

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** Build 11: the phone's redaction on the same cases the Brain's brain/secret.py is tested on. */
class SecretsTest {
    @Test fun the_shared_cases() {
        // Gradle runs unit tests from the app module: android/app -> brain/tests/fixtures
        val f = File("../../brain/tests/fixtures/speech-redact-cases.json")
        val cases = JSONObject(f.readText()).getJSONArray("cases")
        assertTrue(cases.length() >= 10)
        for (i in 0 until cases.length()) {
            val c = cases.getJSONObject(i)
            assertEquals(c.toString(), c.getString("want"), Secrets.redactSpeech(c.getString("text"), c.getBoolean("id")))
        }
    }
}
