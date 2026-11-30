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
PROMISES = ["फ़ोन लगा", "फोन लगा", "phone लगा", "कॉल", "call", "कर देती", "कर दूँगी", "कर दूंगी", "कर दूँ", "दबा देती", "दबा दूँगी",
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
PAYMENT = "यह पैसे भरने वाली screen है। यहाँ मैं मदद नहीं करूँगी। किसी अपने से पूछ कर ही आगे बढ़िए।"
WIFI_START = "ठीक है, Wi-Fi चालू करते हैं।"
TAP_CIRCLE = "गोले वाले button को दबाइए। मैं इंतज़ार कर रही हूँ।"
GO_HOME = "पहले नीचे वाला Home button दबाइए, या नीचे से ऊपर की ओर खींचिए।"
WAIT = "थोड़ा रुकिए, मैं screen देख रही हूँ।"
# D2: said by the phone itself past 2 s of thinking. Listed so the Brain will voice it (it voices only its own lines).
FILLER = "एक second, देख रही हूँ…"

def unknown(listener):
    return f"माफ़ कीजिए, मैं समझ नहीं पाई। आप क्या करना {_form(listener, 'चाहती', 'चाहते')} हैं? जैसे, Wi-Fi चालू करना।"

def wifi_done(listener):
    return f"हो गया! आपका Wi-Fi जुड़ गया है। अगली बार आप ये खुद {_form(listener, 'कर लेंगी', 'कर लेंगे')}।"

# D4: she can talk to the Helper at any point; after an answer the Task carries on.
CARRY_ON = "चलिए, आगे बढ़ते हैं।"
NO_ANSWER = "माफ़ कीजिए, इसका जवाब मैं अभी नहीं दे पा रही।"
# Build 8: UPI, send money to a person. Helper points, she presses; it never sees the PIN.
UPI_WHO_Q = "किसको पैसे भेजने हैं? नाम बोलिए।"
UPI_AMOUNT_Q = "कितने रुपये भेजने हैं? बस रकम बोलिए।"
UPI_ALL_APPS = "यहाँ Google Pay नहीं दिख रहा। नीचे से ऊपर की ओर उँगली खींचिए, सारे app खुल जाएँगे।"
UPI_BLIND_EARLY = "यह screen Google Pay मुझे नहीं दिखाता। अगर वह ताला माँगे, तो अपना fingerprint लगाइए।"

def upi_blind(amt, listener="maa"):
    return (f"यह screen Google Pay मुझे नहीं दिखाता, इसलिए बोलकर बताती हूँ। बीच में {amt} लिखिए, फिर नीला तीर दबाइए। "
            f"फिर bank देखकर \"Pay ₹{amt}\" दबाइए। PIN आप खुद {_form(listener, 'डालिए', 'डालिए')}, मैं वह नहीं देखती।")

UPI_SEARCH = "ऊपर खोजने वाली जगह दबाइए।"
UPI_TWO_NAMES = "इस नाम के एक से ज़्यादा लोग हैं। जिनका number आपको पता है, उन्हें दबाइए।"
UPI_PRESS_PAY = "अब \"Pay\" दबाइए।"
UPI_NOT_THEM = "ठीक है, वापस चलते हैं। ऊपर बाईं ओर का तीर दबाइए।"
UPI_STOPPED = "ठीक है, रुक जाते हैं। पैसे नहीं गए हैं।"
UPI_PIN = "अब अपना UPI PIN डालिए। मैं यह screen नहीं देखती। PIN किसी को मत बताइए, मुझे भी नहीं।"
UPI_FAILED = "पैसे अभी नहीं गए। screen पर जो लिखा है, वह किसी अपने को दिखाइए।"
UPI_PARTIAL_NAME = "रुकिए। यहाँ पूरा नाम नहीं दिख रहा, तो पैसे किसी और को भी जा सकते हैं। मैं Pay नहीं दिखाऊँगी। किसी अपने से पूछ कर ही आगे बढ़िए।"
UPI_CANNOT_SEE_NAME = "मुझे यहाँ नाम नहीं दिख रहा। पैसे भेजने से पहले किसी अपने से नाम पक्का कर लीजिए।"
# Round 5 (decision 106): an amount screen or bank sheet whose amount cannot be read, or reads different, gets no Pay.
# Round 6 (decision 109(c)): the only control naming her person pays or sends ("Pay Ramesh"); Helper circles none.
UPI_CANNOT_FIND = "मैं यहाँ उनका नाम अलग से नहीं ढूँढ पा रही। ऊपर खोजने वाली जगह दबाकर उनका नाम लिखिए।"
UPI_AMOUNT_UNCHECKED = "रुकिए। यहाँ लिखी रकम मैं पक्की नहीं कर पा रही, इसलिए Pay नहीं दिखाऊँगी। किसी अपने से पूछ कर ही आगे बढ़िए।"

def upi_name_q(shown):
    return f"यहाँ नाम लिखा है: {shown}। क्या यही हैं? हाँ या नहीं बोलिए।"

def upi_confirm_q(name, amt, listener):
    return f"आप {name} को {amt} रुपये भेज {_form(listener, 'रही', 'रहे')} हैं। सही है? हाँ या नहीं बोलिए।"

def upi_type_name(latin_name):
    return f"यहाँ दबाइए और \"{latin_name}\" लिखिए।"

def upi_type_amount(amt):
    return f"यहाँ दबाइए और {amt} लिखिए।"

def upi_wrong_amount(shown, amt):
    return f"यहाँ {shown} लिखा है, {amt} नहीं। इसे मिटाकर {amt} लिखिए।"

def upi_pay(label, listener="maa"):
    return f"सब ठीक है। अब \"{label}\" दबाइए। फिर PIN आप खुद {_form(listener, 'डालेंगी', 'डालेंगे')}।"

def upi_done(name, amt):
    return f"हो गया! {name} को {amt} रुपये चले गए।"

# Build 9: Google Pay blocks a payment while an unverified accessibility app is on (seen on his Pixel, 29 Nov), and the
# pause works only before its pay screen opens. So on the person's page, after both yeses, Helper tells her the whole
# rest in one go and asks her to pause it: once it is off it cannot remind her of anything.
def upi_pause(amt, listener="maa"):
    return ("Google Pay पैसे भेजते समय मुझे चालू नहीं रहने देता, इसलिए अब मैं थोड़ी देर के लिए बंद हो जाऊँगी। "
            "phone के किनारे वाले दोनों आवाज़ के button एक साथ दबाकर तीन second रखिए। "
            f"फिर यह \"Pay\" दबाइए, {amt} लिखिए, और PIN आप खुद {_form(listener, 'डालिए', 'डालिए')}। "
            "पैसे जाने के बाद दोनों button फिर से तीन second दबाकर रखिए, मैं वापस आकर देख लूँगी।")

def upi_paused_blind(name):
    return f"मैं यह screen नहीं देख सकती। ऊपर बाईं ओर का तीर दबाकर {name} के पेज पर चलिए, वहाँ मैं देख लूँगी कि पैसे गए या नहीं।"

def upi_still_on(name):
    return (f"मैं अभी चालू हूँ, इसलिए Google Pay पैसे नहीं भेजेगा। ऊपर बाईं ओर का तीर दबाकर {name} के पेज पर लौटिए, "
            "फिर दोनों आवाज़ के button तीन second दबाकर मुझे बंद कीजिए।")

UPI_LOOKING = "एक second, देख रही हूँ कि पैसे गए या नहीं।"
UPI_NOT_SEEN = ("मुझे यहाँ नया भुगतान पक्का नहीं दिख रहा। दोबारा पैसे मत भेजिए। सबसे नीचे वाला संदेश देखिए: उसमें आज की "
                "तारीख और \"Paid\" हो, तो पैसे चले गए। पक्का न लगे, तो किसी अपने को दिखाइए।")

def upi_other_payee(payee):
    return f"रुकिए। यहाँ लिखा है कि पैसे {payee} को जाएँगे। यह वह नाम नहीं है। पैसे मत भेजिए, ऊपर बाईं ओर का तीर दबाइए।"

def mask_digits(text, keep=None):
    """M4: a run of 4 or more digits (a phone or account number) is never spoken, logged or voiced. `keep` is the
    Task's own amount, which she has to hear ("1,000 रुपये")."""
    import re
    def rep(m):
        d = re.sub(r"\D", "", m.group(0))
        keeps = {str(k) for k in (keep if isinstance(keep, (set, list, tuple)) else [keep]) if k is not None}
        return m.group(0) if len(d) < 4 or d in keeps else "••••"
    return re.sub(r"\d(?:[\d, \-]*\d)?", rep, text or "")

# Build 8: she left the Task ("रहने दो"), or there was nothing to say again.
ABANDON = "ठीक है, छोड़ देते हैं। जब चाहें, मदद button दबाइए।"
# D3: honest and warm when it cannot help. D3b (Mukund, 28 Nov): the phone then offers WhatsApp with her screenshot.
CANNOT = ("माफ़ कीजिए, यह मैं अभी नहीं सिखा सकती। अभी मैं Wi-Fi, आवाज़, screen की रोशनी, phone में जगह खाली करना, "
          "और WhatsApp पर video call या photo भेजना सिखा सकती हूँ।")

# EM-02 and EM-03: the start of each Task, and done. Done lines are said only when the phone shows it happened.
# Build 10: DigiLocker, "download my Aadhaar". Every line is fixed: nothing on her screen is ever said back.
DL_START = "ठीक है, DigiLocker से आपका Aadhaar निकालते हैं। हर कदम मैं दिखाऊँगी, दबाएँगी आप।"
DL_ALL_APPS = "यहाँ DigiLocker नहीं दिख रहा। नीचे से ऊपर की ओर उँगली खींचिए, सारे app खुल जाएँगे।"
def dl_open(name):
    return f"यह {name} है। इसे दबाइए।"
DL_SIGN_IN = "पहले sign in करना है। गोले वाले button को दबाइए।"
DL_ID_BOX = "मैं आपका number नहीं पढ़ती। इस डिब्बे को दबाकर अपना mobile number खुद लिखिए।"
DL_ID_SEND = "अब गोले वाले button को दबाइए।"
DL_OTP = "आपके phone पर एक OTP आया है। मैं उसे नहीं पढ़ती, आप भी किसी को मत बताइए। इस डिब्बे को दबाकर OTP खुद लिखिए।"
DL_OTP_SEND = "अब गोले वाले button को दबाइए।"
DL_PIN = "अब अपना छह अंकों का PIN खुद डालिए। मैं यह screen नहीं देखती। PIN किसी को मत बताइए, मुझे भी नहीं।"
DL_ISSUED = "आपके सरकारी कागज़ यहाँ रखे हैं। गोले वाले button को दबाइए।"
DL_AADHAAR = "यह आपका Aadhaar card है। इसे दबाइए।"
DL_GET = "Aadhaar अभी यहाँ नहीं जुड़ा। सहमति का डिब्बा हो, तो उस पर खुद निशान लगाइए। फिर गोले वाला button दबाइए।"
DL_OTHER_DOC = "यह Aadhaar नहीं, कोई और कागज़ खुला है। ऊपर बाईं ओर का तीर दबाइए।"
DL_BACK = "यह screen मुझे समझ नहीं आई। ऊपर बाईं ओर का तीर दबाइए।"
# Decision 108(b): an ID screen (DigiLocker, or the phone's "idApp" mark) outside the DigiLocker Task. One fixed line
# and Home: nothing on that screen is read into what she hears, the step log or the history.
ID_HOME = "इस app में मैं कुछ नहीं पढ़ती। पहले नीचे वाला Home button दबाइए।"
def dl_done(listener="maa"):
    return f"हो गया! आपका Aadhaar card खुल गया है। अब आप इसे कभी भी यहीं खोल कर देख {_form(listener, 'सकती', 'सकते')} हैं।"

START = {"wifi": WIFI_START, "volume": "ठीक है, आवाज़ ठीक करते हैं।", "brightness": "ठीक है, screen की रोशनी ठीक करते हैं।",
         "storage": "ठीक है, phone में जगह खाली करते हैं।", "video_call": "ठीक है, WhatsApp पर video call करते हैं।",
         "photo": "ठीक है, WhatsApp पर photo भेजते हैं।", "upi": "ठीक है, पैसे भेजते हैं। हर कदम मैं दिखाऊँगी, दबाएँगी आप।",
         "digilocker": DL_START}
DONE = {"volume": "हो गया! आवाज़ बदल गई है।", "brightness": "हो गया! screen की रोशनी बदल गई है।",
        "storage": "हो गया! phone में जगह खाली हो गई है।", "video_call": "घंटी जा रही है। अब बात कीजिए!",
        "photo": "हो गया! photo चली गई है।"}

# His Pixel test, 30 Nov: done before she pressed anything is "already so", never praise for what she did not do.
ALREADY = {"wifi": "आपका Wi-Fi पहले से चालू है। कुछ और करना हो, तो \"मदद\" दबाइए।"}
def already_line(task_id):
    return ALREADY.get(task_id, "यह पहले से हो चुका है। कुछ और करना हो, तो \"मदद\" दबाइए।")

def done_line(task_id, listener):
    return wifi_done(listener) if task_id == "wifi" else DONE.get(task_id, "हो गया!")

# Spec item 4: a gentle line when she taps something other than the Circle; then the Circle again.
WRONG_TAP = "कोई बात नहीं, वह दूसरा button था।"
# EM-03: "beta" is not what her phone calls him; the Helper asks the name once.
WHO_Q = "आपके phone में उनका नाम क्या लिखा है? नाम बोलिए।"
WHO_AGAIN = "माफ़ कीजिए, नाम समझ नहीं आया। बस नाम बोलिए।"
WHO_GAVE_UP = "माफ़ कीजिए, नाम समझ नहीं आया। मदद button दबाकर फिर से बोलिए, जैसे 'राहुल को video call करनी है'।"
SLIDE_UP = "गोले वाली पट्टी पर उँगली रखकर दाईं ओर खिसकाइए।"
SLIDE_DOWN = "गोले वाली पट्टी पर उँगली रखकर बाईं ओर खिसकाइए।"

# D5: the Helper checks the result itself, then walks a short fix list, one thing at a time.
CHECKING_INTERNET = "Wi-Fi जुड़ गया। internet चल रहा है या नहीं, यह देख रही हूँ।"
FIX_AIRPLANE = "phone हवाई जहाज़ वाले mode में है। पहले उसे बंद करते हैं।"
FIX_WIFI_OFF_ON = "Wi-Fi जुड़ा है, पर internet नहीं चल रहा। चलिए, Wi-Fi को एक बार बंद करके फिर चालू करते हैं।"
FIX_ROUTER = "अब घर के Wi-Fi डिब्बे, यानी router, का बिजली वाला plug निकालिए। दस तक गिनिए, फिर plug लगा दीजिए। फिर मदद button दबाकर बोलिए, 'हो गया'।"
FIX_ROUTER_LATER = "ठीक है। जब plug फिर से लगा दें, तब मदद button दबाकर बोलिए, 'हो गया'।"
FIX_ROUTER_WAIT = "ठीक है। router को चालू होने में एक-दो मिनट लगते हैं। मैं देख रही हूँ।"
FIX_GAVE_UP = "माफ़ कीजिए, मैं इसे ठीक नहीं कर पाई। लगता है दिक्कत internet कंपनी की तरफ़ से है, उन्हें phone करके बताइए।"
FIX_PASSWORD_Q = "लगता है password गलत लग गया। क्या आपके पास सही password है?"
FIX_PASSWORD_YES = "ठीक है। नेटवर्क के नाम को दबाइए और पासवर्ड ध्यान से फिर लिखिए।"
FIX_PASSWORD_WHERE = "password अक्सर router के नीचे लगे स्टिकर पर, 'Password' या 'WPA Key' के पास लिखा होता है।"
PASSWORD_GAVE_UP = "password फिर से गलत लगा। सही password मिल जाए, तब मदद button दबाकर फिर से बोलिए।"
SAY_YES_NO = "माफ़ कीजिए, मैं समझ नहीं पाई। बस 'हाँ' या 'नहीं' बोलिए।"

# Clear storage when the phone's own cleaner finds nothing: an honest end, never a push towards her photos.
STORAGE_NOTHING = "इस phone में अभी हटाने लायक फ़ालतू files नहीं हैं। photo या video हटाने से पहले किसी अपने से पूछ लीजिए।"

# D3b: said by the phone after a can't-do line, with one big button. WhatsApp opens with her screenshot and SHARE_TEXT;
# she picks the person and taps send herself. Never offered on a payment screen.
SHARE_OFFER = "चाहें तो नीचे का हरा button दबाइए। WhatsApp खुलेगा, इस screen की photo के साथ। भेजना आप खुद दबाइए।"
SHARE_TEXT = "मुझे यहाँ मदद चाहिए"
# D12 (Mukund, 28 Nov): after every Task that ends done, one spoken question; she answers haan or nahi.
DONE_Q = "काम हो गया? हाँ या नहीं बोलिए।"
DONE_YES = "बहुत अच्छा!"
DONE_YES_NO_GAVE_UP = "ठीक है।"

def done_no(logged):
    """`logged`: she agreed at setup, so the Helper may say it wrote it down. Never claimed without her yes."""
    return ("माफ़ कीजिए। मैंने यह लिख लिया है, ताकि आगे इसे सिखा सकूँ।" if logged
            else "माफ़ कीजिए। फिर से कोशिश करनी हो, तो मदद button दबाइए।")

# Task stops where the Helper could not get her there: the share is offered after these too.
GAVE_UP = {FIX_GAVE_UP, PASSWORD_GAVE_UP, STORAGE_NOTHING}
# D12: a failed Task is logged (with consent) without asking her: these, and a name never understood.
FAILED = GAVE_UP | {WHO_GAVE_UP}

# Lines the phone says on its own, without a Brain reply. The Brain voices these and the lines it returned, nothing else.
# The phone says these on a मदद press (his Pixel test, 30 Nov), so the Brain may voice them too.
PRESS_LINES = {"बोलिए, क्या करना है?", "बोलिए, क्या पूछना है?", "मैं सुन नहीं पाई। फिर से \"मदद\" दबाकर बोलिए।"}
APP_LINES = {FILLER, PAYMENT, SHARE_OFFER, DONE_Q, UPI_PIN, DL_PIN} | PRESS_LINES

# Build 9: "यह message असली है?" Fixed lines only: the verdict and its reasons come from rules, never from a model.
SCAM_YES = "यह संदेश धोखा लगता है।"
SCAM_WHY = {"prize": "इसमें इनाम या lottery जीतने की बात है।", "kyc": "इसमें KYC या खाता बंद होने का डर दिखाया है।",
            "threat": "इसमें बिजली या सेवा कटने की धमकी है।", "otp": "यह आपसे OTP माँग रहा है।",
            "link": "इसमें एक अनजान link है।", "urgent": "यह जल्दी करने को कह रहा है।"}
SCAM_DO = "कुछ भी मत दबाइए, और OTP, PIN या पैसे किसी को मत दीजिए। चाहें तो किसी अपने को दिखाइए।"
SCAM_LINK = "इसमें एक link है जिसे मैं नहीं पहचानती। भेजने वाले को न जानें, तो link मत दबाइए।"
# Round 6 (decision 111): a hidden screen (a PIN pad, or no words sent) is never "no common signs".
SCAM_UNREADABLE = "मैं यह screen नहीं पढ़ पा रही, इसलिए इस message के बारे में कुछ नहीं बता सकती। message खोलकर फिर से पूछिए।"
SCAM_NO_SIGNS = ("मुझे इसमें धोखे के आम निशान नहीं दिखे। फिर भी, कोई OTP, PIN या पैसे माँगे, तो मत दीजिए और किसी अपने से पूछिए।")
