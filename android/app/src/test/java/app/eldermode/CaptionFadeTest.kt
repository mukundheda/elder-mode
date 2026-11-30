package app.eldermode

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** His Pixel test, 30 Nov: captions never faded. */
class CaptionFadeTest {
    @Test fun spokenLineFadesAfterItEnds() {
        val f = CaptionFade()
        assertTrue(f.show("यह बटन दबाइए।", spoken = true))
        val t = f.token()
        assertTrue("the caption goes once its wait is over", f.due(t))
    }

    @Test fun newerCaptionCancelsOlderFade() {
        val f = CaptionFade()
        f.show("पहली लाइन", spoken = true); val t = f.token()
        f.show("दूसरी लाइन", spoken = true)
        assertFalse("the old line's fade must not take the new line away", f.due(t))
        assertTrue(f.due(f.token()))
    }

    @Test fun fadedLineIsNotPutBackSilently() {
        val f = CaptionFade()
        f.show("यह बटन दबाइए।", spoken = true); f.due(f.token())
        assertFalse("the Helper looks again and must not bring the same line back for good", f.show("यह बटन दबाइए।", spoken = false))
        assertTrue("said again (replay), it comes back", f.show("यह बटन दबाइए।", spoken = true))
    }

    @Test fun newSilentLineShowsAndFades() {
        val f = CaptionFade()
        f.show("यह बटन दबाइए।", spoken = true); f.due(f.token())
        assertTrue(f.show("दूसरी बात", spoken = false))
        assertTrue(f.due(f.token()))
    }

    @Test fun clearedVoidsPendingFade() {
        val f = CaptionFade()
        f.show("लाइन", spoken = true); val t = f.token()
        f.cleared()
        assertFalse(f.due(t))
        assertTrue("cleared by someone else is not a fade: the same line may come back", f.show("लाइन", spoken = false))
    }

    @Test fun stayingLineNeverFadesOnItsOwn() {
        val f = CaptionFade()
        f.show("देखने दें?", spoken = true, stay = true)
        assertFalse("the family question stays while its buttons are up", f.due(f.token()))
        f.show("अगली लाइन", spoken = true)
        assertTrue("a newer line fades as usual", f.due(f.token()))
    }
}
