# Helper (Elder mode)

Parents over 60 call their children for every phone problem. Helper puts a big **मदद** (Help) button over every app.
She taps it and asks in Hindi, "Wi-Fi kaise chalu karu?". The Helper reads her screen as it is right now, draws a
Circle around the one button she should tap next, says it in Hindi, and waits for her tap. It never taps for her,
so she learns to do it herself. It stops on any payment screen, except inside the money Task (below), where it
points and she presses.

What it teaches today: Wi-Fi, volume, screen brightness, freeing phone storage, a WhatsApp video call, sending a photo
on WhatsApp, sending money to a person on Google Pay (UPI), checking whether a message is a scam, and opening her
Aadhaar card in DigiLocker.

## Run it

    docker compose up

Open http://localhost:8787. The main screen has a QR code that installs the app on an Android phone, the
install walkthrough (unknown sources, Allow restricted settings), and the **Pretend phone** at /pretend: a phone on
the page with a real Pixel's Settings screens, where the Helper plays its Tasks with the guide, Circles and Hindi voice.
"Pretend Pay" on its home screen is a practice UPI app with pretend money: tap the chip "रमेश को 100 रुपये भेजने हैं"
and answer हाँ to walk the whole payment. "Pretend Locker" is a practice DigiLocker with a sample document only (no
number, no name): tap the chip "मुझे आधार कार्ड डाउनलोड करना है" and follow the Circle to the sample Aadhaar.
"Pretend Messages" holds two made-up messages: open one, then tap the chip "यह मैसेज असली है?" to hear whether it
shows the signs of a scam.

Inside docker the Brain cannot see your computer's Wi-Fi address, so the QR code shows a docker address. Set
`PUBLIC_URL=http://<your computer's Wi-Fi address>:8787` in `.env` when a phone should install from the QR code.

The same command runs the Brain anywhere (a laptop or a server): `docker compose up`. The main screen needs no keys: with no key set, the Brain uses the Fixed lesson
(written Steps that match button labels, not screen positions). Add your own `ANTHROPIC_API_KEY` in `.env`
(copy `.env.example`) for Live reading by Claude.

## The parts

- `android/`: the Helper app (Kotlin). An accessibility service reads the screen; overlays draw the Help button,
  the Circle, an arrow for swipes, and a caption. Hindi speech in and out uses the phone's own voice.
  Build: `cd android && ./gradlew assembleDebug`. A built copy is in `release/helper.apk`.
- `brain/`: the Brain (Python, standard library only). `POST /ask` turns her Ask into a Task and returns the first
  Step; `POST /step` returns the next Step for the current screen. It checks every thinker answer: the button must
  exist on her screen and be tappable, the Circle uses the screen's own coordinates, payment screens never get a
  Circle, and Wi-Fi counts as done only when the phone reports it connected.
- Talking and getting unstuck: tapping the Help button mid-Task pauses the Circle; any question gets one or two plain
  Hindi lines, then the Circle comes back. After the Wi-Fi Task the Helper checks the phone itself (connected and the
  internet really working). If not, it walks a short fix list one thing at a time: airplane mode off, Wi-Fi off and on,
  restart the router. A wrong password gets one question, then back to the network.
- Who it speaks to: set once at setup (माँ or पापा). Hindi words that agree with the listener change; nothing is guessed.
- The Help button can be dragged onto the X at the bottom to hide it; the notification "मदद चाहिए?" brings it back.
- Voice: with an ElevenLabs key (`ELEVENLABS_API_KEY` or `ELEVENLABS_KEY_FILE`), the Brain voices its own lines at
  `POST /speak` (Palak M, Hindi, eleven_multilingual_v2), cached on disk, with a daily character cap. It voices only
  lines it returned, never other text. No key, a failure, or the setting "फ़ोन की आवाज़" in the app: the phone's own voice.
- A question about a thing ("यह Wi-Fi क्या होता है?") outside a Task is answered; it does not start the Task.
- Thinkers: `claude` (the Claude Code CLI), `anthropic` (your API key), `lesson` (no AI). A daily cap limits AI calls.
- The guide: a small warm "jugnu" (firefly) with eyes flies to the button, lands with a ring, talks while pointing,
  shuts its eyes on a PIN screen, and hops when the Task is done. The setting "सिर्फ़ गोला" shows only the ring.
- The DigiLocker Task ("मुझे आधार कार्ड डाउनलोड करना है"): fixed Steps, no model. Helper points at Sign In, the
  number box, the OTP box, Issued Documents and her Aadhaar; she types the mobile number, the OTP and the PIN herself.
  Done only when the Aadhaar document itself is open. Helper never reads, says, stores or sends an OTP, an Aadhaar
  number, a PIN or what the document says: the phone masks every digit run in DigiLocker, the Brain says only fixed
  lines there, never sends a DigiLocker screen to the model and never saves one, and no picture of DigiLocker ever
  leaves the phone (no family screen share, no WhatsApp share).
- Numbers on her screen: inside a UPI app, a message app, and on the lock screen and notification shade, any run of 4
  or more digits (an OTP, a phone or account number) is masked on the phone before the screen is sent; inside
  DigiLocker every digit is.
- During a Task she can say "रहने दो" (stop), "फिर से बताओ" (say the last Step again), or ask for another Task.
- The money Task (send money to a person on Google Pay). Helper points, she presses; it never presses Pay, never
  reads or hears the PIN. Pay is pointed at only after two yeses from her: to the person's name as the app shows it,
  and to the name and amount read back. Only a clear हाँ counts as yes for money. Phone and account numbers are
  never spoken or logged. Done only when the app shows the payment went through.
- Google Pay hides its amount, bank and PIN screens from accessibility apps, and blocks a payment while an
  unverified accessibility app (Helper, installed outside the Play Store) is on. So on the person's page, after the
  two yeses, Helper tells her the rest in one go and asks her to pause it: hold both volume keys for three seconds,
  press Pay, type the amount, enter the PIN, then hold both volume keys again. Helper comes back to the same Task and
  says done when it sees the new "Paid" message. The volume-key shortcut is set up once per phone, by hand
  (Settings > Accessibility > Helper > Helper shortcut).

## Phone setup

1. Install `release/helper.apk` (allow installs from your browser or file app when asked).
2. Open Helper: tap **1. माइक की अनुमति दें**, then **2. Helper चालू करें** and switch Helper on.
   If the switch is greyed out: Settings > Apps > Helper > ⋮ > **Allow restricted settings**.
3. Set the Brain address. Over USB, `adb reverse tcp:8787 tcp:8787` and the default `http://127.0.0.1:8787` keep
   working while Wi-Fi is off, which the Wi-Fi Task needs.

A typed Ask for testing (debug build only): `adb shell am broadcast -a app.eldermode.ASK --es ask "wifi chalu karo" -n app.eldermode/.AskReceiver`
(debug build only, same receiver: `--ez dump true` saves the screen it reads, `--ez demo true` flies the guide,
`--es brain <url>` sets the Brain address).

## Tests

    cd brain && python3 -m unittest discover -s tests

Tests run on saved screen dumps: hand-made Pixel and Samsung layouts, plus real dumps from a Pixel 8 Pro and an emulator.
