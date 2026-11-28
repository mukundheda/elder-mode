"""The Helper's Hindi lines. Short, one idea each.
The Helper itself speaks in female forms ("मैं समझ नहीं पाई"). Words that agree with the listener change
with who it is speaking to: a mother ("maa") or a father ("papa"), set once at setup, never guessed."""
LISTENERS = ("maa", "papa")

def who(listener):
    """Missing or unknown listener: "maa", the form the Helper used before the setting existed."""
    return listener if listener in LISTENERS else "maa"

def _form(listener, maa, papa):
    return papa if who(listener) == "papa" else maa

# The thinker's words are spoken to her. Any that promise the Helper will act, or call someone, are never passed on
# (the Helper only shows; calling family is not decided, D3b). Too long is also refused: one idea per line.
PROMISES = ["फ़ोन लगा", "फोन लगा", "कॉल", "call", "कर देती", "कर दूँगी", "कर दूंगी", "कर दूँ", "दबा देती", "दबा दूँगी",
            "दबा दूंगी", "दबा रही", "लगा देती", "लगा दूँगी", "भेज देती", "भेज दूँगी", "i will", "i'll", "let me"]
MAX_WORDS = 25
# In the video call Task "कॉल" names the button she presses, so only the promise forms are refused there.
CALL_PROMISES = ["कॉल कर दे", "कॉल कर दूँ", "कॉल कर दूं", "कॉल करती हूँ", "कॉल करती हूं", "कॉल लगा", "कॉल मिला", "call kar",
                 "i will call", "i'll call"]

def safe(text, task_id=None):
    t = (text or "").strip()
    low = t.lower()
    banned = [p for p in PROMISES if p not in ("कॉल", "call")] + CALL_PROMISES if task_id == "video_call" else PROMISES
    return bool(t) and len(t.split()) <= MAX_WORDS and not any(p in low for p in banned)

GREET = "नमस्ते! मैं आपकी मदद के लिए यहाँ हूँ।"
PAYMENT = "यह पैसे भरने वाली स्क्रीन है। यहाँ मैं मदद नहीं करूँगी। किसी अपने से पूछ कर ही आगे बढ़िए।"
WIFI_START = "ठीक है, Wi-Fi चालू करते हैं।"
TAP_CIRCLE = "गोले वाले बटन को दबाइए। मैं इंतज़ार कर रही हूँ।"
GO_HOME = "पहले नीचे वाला होम बटन दबाइए, या नीचे से ऊपर की ओर खींचिए।"
WAIT = "थोड़ा रुकिए, मैं स्क्रीन देख रही हूँ।"
# D2: said by the phone itself past 2 s of thinking. Listed so the Brain will voice it (it voices only its own lines).
FILLER = "एक सेकंड, देख रही हूँ…"

def unknown(listener):
    return f"माफ़ कीजिए, मैं समझ नहीं पाई। आप क्या करना {_form(listener, 'चाहती', 'चाहते')} हैं? जैसे, Wi-Fi चालू करना।"

def wifi_done(listener):
    return f"हो गया! आपका Wi-Fi जुड़ गया है। अगली बार आप ये खुद {_form(listener, 'कर लेंगी', 'कर लेंगे')}।"

# D4: she can talk to the Helper at any point; after an answer the Task carries on.
CARRY_ON = "चलिए, आगे बढ़ते हैं।"
NO_ANSWER = "माफ़ कीजिए, इसका जवाब मैं अभी नहीं दे पा रही।"
# D3: honest and warm when it cannot help. D3b (Mukund, 28 Nov): the phone then offers WhatsApp with her screenshot.
CANNOT = ("माफ़ कीजिए, यह मैं अभी नहीं सिखा सकती। अभी मैं Wi-Fi, आवाज़, स्क्रीन की रोशनी, फ़ोन में जगह खाली करना, "
          "और WhatsApp पर वीडियो कॉल या फ़ोटो भेजना सिखा सकती हूँ।")

# EM-02 and EM-03: the start of each Task, and done. Done lines are said only when the phone shows it happened.
START = {"wifi": WIFI_START, "volume": "ठीक है, आवाज़ ठीक करते हैं।", "brightness": "ठीक है, स्क्रीन की रोशनी ठीक करते हैं।",
         "storage": "ठीक है, फ़ोन में जगह खाली करते हैं।", "video_call": "ठीक है, WhatsApp पर वीडियो कॉल करते हैं।",
         "photo": "ठीक है, WhatsApp पर फ़ोटो भेजते हैं।"}
DONE = {"volume": "हो गया! आवाज़ बदल गई है।", "brightness": "हो गया! स्क्रीन की रोशनी बदल गई है।",
        "storage": "हो गया! फ़ोन में जगह खाली हो गई है।", "video_call": "घंटी जा रही है। अब बात कीजिए!",
        "photo": "हो गया! फ़ोटो चली गई है।"}

def done_line(task_id, listener):
    return wifi_done(listener) if task_id == "wifi" else DONE.get(task_id, "हो गया!")

# Spec item 4: a gentle line when she taps something other than the Circle; then the Circle again.
WRONG_TAP = "कोई बात नहीं, वह दूसरा बटन था।"
# EM-03: "beta" is not what her phone calls him; the Helper asks the name once.
WHO_Q = "आपके फ़ोन में उनका नाम क्या लिखा है? नाम बोलिए।"
WHO_AGAIN = "माफ़ कीजिए, नाम समझ नहीं आया। बस नाम बोलिए।"
WHO_GAVE_UP = "माफ़ कीजिए, नाम समझ नहीं आया। मदद बटन दबाकर फिर से बोलिए, जैसे 'राहुल को वीडियो कॉल करनी है'।"
SLIDE_UP = "गोले वाली पट्टी पर उँगली रखकर दाईं ओर खिसकाइए।"
SLIDE_DOWN = "गोले वाली पट्टी पर उँगली रखकर बाईं ओर खिसकाइए।"

# D5: the Helper checks the result itself, then walks a short fix list, one thing at a time.
CHECKING_INTERNET = "Wi-Fi जुड़ गया। इंटरनेट चल रहा है या नहीं, यह देख रही हूँ।"
FIX_AIRPLANE = "फ़ोन हवाई जहाज़ वाले मोड में है। पहले उसे बंद करते हैं।"
FIX_WIFI_OFF_ON = "Wi-Fi जुड़ा है, पर इंटरनेट नहीं चल रहा। चलिए, Wi-Fi को एक बार बंद करके फिर चालू करते हैं।"
FIX_ROUTER = "अब घर के Wi-Fi डिब्बे, यानी राउटर, का बिजली वाला प्लग निकालिए। दस तक गिनिए, फिर प्लग लगा दीजिए। फिर मदद बटन दबाकर बोलिए, 'हो गया'।"
FIX_ROUTER_LATER = "ठीक है। जब प्लग फिर से लगा दें, तब मदद बटन दबाकर बोलिए, 'हो गया'।"
FIX_ROUTER_WAIT = "ठीक है। राउटर को चालू होने में एक-दो मिनट लगते हैं। मैं देख रही हूँ।"
FIX_GAVE_UP = "माफ़ कीजिए, मैं इसे ठीक नहीं कर पाई। लगता है दिक्कत इंटरनेट कंपनी की तरफ़ से है, उन्हें फ़ोन करके बताइए।"
FIX_PASSWORD_Q = "लगता है पासवर्ड गलत लग गया। क्या आपके पास सही पासवर्ड है?"
FIX_PASSWORD_YES = "ठीक है। नेटवर्क के नाम को दबाइए और पासवर्ड ध्यान से फिर लिखिए।"
FIX_PASSWORD_WHERE = "पासवर्ड अक्सर राउटर के नीचे लगे स्टिकर पर, 'Password' या 'WPA Key' के पास लिखा होता है।"
PASSWORD_GAVE_UP = "पासवर्ड फिर से गलत लगा। सही पासवर्ड मिल जाए, तब मदद बटन दबाकर फिर से बोलिए।"
SAY_YES_NO = "माफ़ कीजिए, मैं समझ नहीं पाई। बस 'हाँ' या 'नहीं' बोलिए।"

# Clear storage when the phone's own cleaner finds nothing: an honest end, never a push towards her photos.
STORAGE_NOTHING = "इस फ़ोन में अभी हटाने लायक फ़ालतू फ़ाइलें नहीं हैं। फ़ोटो या वीडियो हटाने से पहले किसी अपने से पूछ लीजिए।"

# D3b: said by the phone after a can't-do line, with one big button. WhatsApp opens with her screenshot and SHARE_TEXT;
# she picks the person and taps send herself. Never offered on a payment screen.
SHARE_OFFER = "चाहें तो नीचे का हरा बटन दबाइए। WhatsApp खुलेगा, इस स्क्रीन की फ़ोटो के साथ। भेजना आप खुद दबाइए।"
SHARE_TEXT = "मुझे यहाँ मदद चाहिए"
# D12 (Mukund, 28 Nov): after every Task that ends done, one spoken question; she answers haan or nahi.
DONE_Q = "काम हो गया? हाँ या नहीं बोलिए।"
DONE_YES = "बहुत अच्छा!"
DONE_YES_NO_GAVE_UP = "ठीक है।"

def done_no(logged):
    """`logged`: she agreed at setup, so the Helper may say it wrote it down. Never claimed without her yes."""
    return ("माफ़ कीजिए। मैंने यह लिख लिया है, ताकि आगे इसे सिखा सकूँ।" if logged
            else "माफ़ कीजिए। फिर से कोशिश करनी हो, तो मदद बटन दबाइए।")

# Task stops where the Helper could not get her there: the share is offered after these too.
GAVE_UP = {FIX_GAVE_UP, PASSWORD_GAVE_UP, STORAGE_NOTHING}
# D12: a failed Task is logged (with consent) without asking her: these, and a name never understood.
FAILED = GAVE_UP | {WHO_GAVE_UP}

# Lines the phone says on its own, without a Brain reply. The Brain voices these and the lines it returned, nothing else.
APP_LINES = {FILLER, PAYMENT, SHARE_OFFER, DONE_Q}
