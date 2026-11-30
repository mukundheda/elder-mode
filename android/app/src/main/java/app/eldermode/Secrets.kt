package app.eldermode

/** Build 11 (Codex round 4 finding 3, decision 101): what she SAYS (or types, on a debug build) never leaves the phone
 *  with an identity number, an OTP or a PIN in it. Same rule and same words as the Brain's brain/secret.py, which does
 *  it again on arrival; both are tested on brain/tests/fixtures/speech-redact-cases.json.
 *  - any run of 7 or more digits goes, always (Aadhaar 12, VID 16, a mobile number 10, an account number);
 *  - every digit goes, however few, in DigiLocker or its Task, or when she names a secret in the same sentence.
 *  A money amount ("500", "1,000") stays otherwise: the money Task needs it. */
object Secrets {
    private const val MASK = "••••"
    private const val D = "0-9०-९"
    private val LONG = Regex("[$D](?:[ \\-]?[$D]){6,}")
    private val ANY = Regex("[$D](?:[ \\-]?[$D])*")
    val WORDS = listOf("otp", "pin", "mpin", "aadhaar", "aadhar", "adhaar", "password", "passcode", "cvv", "vid",
        "ओटीपी", "पिन", "आधार", "पासवर्ड")
    private val LATIN = Regex("\\b(?:" + WORDS.filter { w -> w.all { it.code < 128 } }.joinToString("|") + ")\\b", RegexOption.IGNORE_CASE)
    private val HINDI = WORDS.filter { w -> w.any { it.code >= 128 } }

    fun namesSecret(t: String) = LATIN.containsMatchIn(t) || HINDI.any { t.contains(it) }

    /** Review round 5 (decision 105): the words that make a SCREEN secret, for ScreenReader. The same list, plus "code"
     *  ("verification code", Google Play services' "use code 482917"). Her speech keeps WORDS alone, which must stay
     *  equal to brain/secret.py's list (a Brain test holds them equal).
     *  Review round 6 (decision 110(c)): on a SCREEN the word's edge is a non-letter, not \b, so a word joined to its
     *  number ("OTP482917", "482917OTP", "PIN1234") still names a secret; a letter on either side ("Pincode",
     *  "Opinion") still does not. Her speech keeps \b (LATIN above), as brain/secret.py does. */
    private val SCREEN_LATIN = Regex("(?<![A-Za-z])(?:code|" + WORDS.filter { w -> w.all { it.code < 128 } }.joinToString("|") + ")(?![A-Za-z])", RegexOption.IGNORE_CASE)
    fun screenNamesSecret(t: String) = SCREEN_LATIN.containsMatchIn(t) || HINDI.any { t.contains(it) }

    fun redactSpeech(text: String, idContext: Boolean): String =
        if (idContext || namesSecret(text)) text.replace(ANY, MASK) else text.replace(LONG, MASK)
}
