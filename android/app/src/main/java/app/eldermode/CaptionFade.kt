package app.eldermode

/** When the caption pill goes away (his Pixel test, 30 Nov: captions stayed on screen for good).
 *  A spoken line stays while it is said and for `holdMs` after; a line shown without being said stays `silentMs`.
 *  A newer caption always cancels the older one's fade. A line that already faded is not put back silently
 *  (the Helper looks at the screen again every few seconds and would otherwise bring the same Step line back for good). */
class CaptionFade(val holdMs: Long = 4000, val silentMs: Long = 6000) {
    private var seq = 0
    private var current: String? = null
    private var faded: String? = null
    private var stay = false

    /** A caption is about to be shown. Returns false when it must not be (the same line, already faded, shown silently).
     *  `stay`: it never fades on its own (a question with buttons under it, the "one second" line while thinking);
     *  only a newer caption or a clear takes it away. */
    fun show(text: String, spoken: Boolean, stay: Boolean = false): Boolean {
        if (!spoken && text == faded) return false
        seq++; current = text; faded = null; this.stay = stay
        return true
    }

    /** The token to check once a wait is over: the spoken line ended, or a silent line was shown. */
    fun token(): Int = seq

    /** The wait for `token` is over: true when the caption should go now (nothing newer was shown since). */
    fun due(token: Int): Boolean {
        if (token != seq || current == null || stay) return false
        faded = current; current = null
        return true
    }

    /** Someone else took the caption away (end of a Task, Help pressed): any pending fade is void. */
    fun cleared() { seq++; current = null }
}
