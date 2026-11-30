# Sahyogi (Elder mode)

Parents over 60 call their children for every phone problem. Sahyogi puts a big **मदद** (Help) button over every app.
She taps it and asks in Hindi, "Wi-Fi kaise chalu karu?". Sahyogi reads her screen as it is right now, draws a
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
the page with a real Pixel's Settings screens, where Sahyogi plays its Tasks with the guide, Circles and Hindi voice.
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

## Settings (environment variables)

None is required: `docker compose up` with no `.env` runs the whole main screen and the Pretend phone. To change a
setting, copy `.env.example` to `.env` and fill in only what you need. Two of them are service keys (marked below), and `FEEDBACK_KEY` is a password you make up; never commit
`.env`.

| Variable | Key? | Default | What it does |
|---|---|---|---|
| `THINKER` | no | `auto` | Who does Live reading: `auto`, `claude`, `anthropic` or `lesson` (no AI). `auto` picks the `claude` CLI if it is installed, else `anthropic` if `ANTHROPIC_API_KEY` is set, else `lesson`. |
| `ANTHROPIC_API_KEY` | **yes** | empty | Your Anthropic API key, for Live reading by Claude through the API. |
| `ANTHROPIC_MODEL` | no | `claude-haiku-5-5` | The model the `anthropic` thinker calls. |
| `CLAUDE_MODEL` | no | `haiku` | The model the `claude` CLI thinker uses. |
| `CLAUDE_CWD` | no | `/tmp` | The folder the `claude` CLI thinker runs in (keep it empty of project files). |
| `DAILY_CAP` | no | `300` | Thinker calls allowed per day; after that every Step uses the Fixed lesson. |
| `PORT` | no | `8787` | The port the Brain listens on. In docker leave it at 8787: `docker-compose.yml` maps 8787 to 8787. |
| `BRAIN_DATA` | no | `brain/data` (`/data` in docker) | Where the Brain keeps its cap counter and step log. |
| `DUMP_DIR` | no | empty | A folder to save every screen the phone sends (to grow the test fixtures). |
| `APK_PATH` | no | `brain/app.apk` (`.env.example` sets `../release/helper.apk`; docker uses `/release/helper.apk`) | The Android app the main screen offers for download. Missing: the main screen says the app is not built yet. |
| `PUBLIC_URL` | no | empty (guessed) | The address a phone on the same Wi-Fi opens from the QR code. Inside docker, set it to `http://<your computer's Wi-Fi address>:8787`. |
| `VOICE` | no | `auto` | `auto`, `elevenlabs` or `phone`. `auto` uses ElevenLabs when a key is set, else the phone's own voice. |
| `ELEVENLABS_API_KEY` | **yes** | empty | Your ElevenLabs key, for the Brain's Hindi voice. |
| `ELEVENLABS_KEY_FILE` | no (a path to a file that holds the key) | empty | Use instead of `ELEVENLABS_API_KEY` to keep the key in a file. Outside docker only: the compose file does not mount it. |
| `ELEVENLABS_VOICE_ID` | no | `PxwkR1hvdP8F80sNTjMh` (Palak M, Hindi) | The ElevenLabs voice. |
| `ELEVENLABS_MODEL` | no | `eleven_multilingual_v2` | The ElevenLabs model. |
| `ELEVENLABS_TIMEOUT` | no | `8` | Seconds to wait for ElevenLabs before the phone's voice speaks instead. |
| `TTS_DAILY_CHARS` | no | `20000` | New characters voiced per day; past it the phone's own voice speaks. Lines already voiced are cached and free. |
| `FEEDBACK_KEY` | a password you make up | empty | Opens the /feedback page from other computers as `/feedback?key=<key>`. Empty: it opens only on the Brain's own computer. Inside docker you will likely need to set it, because requests reach the container from docker's network, not from the computer itself (not tested). |
| `BRAIN_KEY` | a password you make up | empty | Optional sign-in. Empty: the Brain is open, as on your own Wi-Fi or in docker. Set: asking, steps, voice and her answers need the `X-Brain-Key` header, so the Android app must be built with the same key (`BRAIN_KEY=... ./gradlew assembleRelease`). Pages, `/health` and the family share are unchanged. |

**Live reading inside docker needs `ANTHROPIC_API_KEY`.** The `claude` thinker runs the Claude Code CLI, which is not in
the docker image (it is `python:3.12-slim` with the Brain only). So inside docker, `THINKER=auto` uses the API key if
you set one, and otherwise the Fixed lesson. The `claude` thinker works only when you run the Brain outside docker on
a computer where `claude` is installed and signed in.

**The Brain has no sign-in.** Anyone who can reach its port can use it, so keep it on your own Wi-Fi, never on the open
internet as it is.

## The parts

- `android/`: Sahyogi app (Kotlin). An accessibility service reads the screen; overlays draw the Help button,
  the Circle, an arrow for swipes, and a caption. Hindi speech in uses Android's built-in speech recognition (on most phones Google's
  speech service); speech out uses the phone's own voice, or the Brain's ElevenLabs voice when a key is set.
  Build: `cd android && ./gradlew assembleDebug`. A built copy is in `release/helper.apk`.
- `brain/`: the Brain (Python, standard library only). `POST /ask` turns her Ask into a Task and returns the first
  Step; `POST /step` returns the next Step for the current screen. It checks every thinker answer: the button must
  exist on her screen and be tappable, the Circle uses the screen's own coordinates, nothing that pays or sends gets a Circle before
  her two yeses in the money Task (below) and the PIN pad never does, and Wi-Fi counts as done only when the phone reports it connected.
- Talking and getting unstuck: tapping the Help button mid-Task pauses the Circle; any question gets one or two plain
  Hindi lines, then the Circle comes back. After the Wi-Fi Task Sahyogi checks the phone itself (connected and the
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
- The DigiLocker Task ("मुझे आधार कार्ड डाउनलोड करना है"): fixed Steps, no model. Sahyogi points at Sign In, the
  number box, the OTP box, Issued Documents and her Aadhaar; she types the mobile number, the OTP and the PIN herself.
  Done only when the Aadhaar document itself is open. Sahyogi never reads, says, stores or sends an OTP, an Aadhaar
  number, a PIN or what the document says: the phone masks every digit run in DigiLocker, the Brain says only fixed
  lines there, never sends a DigiLocker screen to the model and never saves one, and no picture of DigiLocker ever
  leaves the phone (no family screen share, no WhatsApp share).
- Numbers on her screen: inside a UPI app, a message app, and on the lock screen and notification shade, any run of 4
  or more digits (an OTP, a phone or account number) is masked on the phone before the screen is sent; inside
  DigiLocker every digit is.
- During a Task she can say "रहने दो" (stop), "फिर से बताओ" (say the last Step again), or ask for another Task.
- The money Task (send money to a person on Google Pay). Sahyogi points, she presses; it never presses Pay, never
  reads or hears the PIN. Pay is pointed at only after two yeses from her: to the person's name as the app shows it,
  and to the name and amount read back. Only an explicit yes (हाँ, yes, सही) counts as yes for money; "ok" or "ठीक है" does not. Phone and account numbers are
  never spoken or logged. Done only when the app shows the payment went through.
- Google Pay hides its amount, bank and PIN screens from accessibility apps, and blocks a payment while an
  unverified accessibility app (Sahyogi, installed outside the Play Store) is on. So on the person's page, after the
  two yeses, Sahyogi tells her the rest in one go and asks her to pause it: hold both volume keys for three seconds,
  press Pay, type the amount, enter the PIN, then hold both volume keys again. Sahyogi comes back to the same Task and
  says done when it sees the new "Paid" message. The volume-key shortcut is set up once per phone, by hand
  (Settings > Accessibility > Sahyogi > Sahyogi shortcut).

## Phone setup

1. Install `release/helper.apk` (allow installs from your browser or file app when asked).
2. Open Sahyogi: tap **1. माइक की अनुमति दें**, then **2. Sahyogi चालू करें** and switch Sahyogi on.
   If the switch is greyed out: Settings > Apps > Sahyogi > ⋮ > **Allow restricted settings**.
3. Set the Brain address. Over USB, `adb reverse tcp:8787 tcp:8787` and the default `http://127.0.0.1:8787` keep
   working while Wi-Fi is off, which the Wi-Fi Task needs.

A typed Ask for testing (debug build only): `adb shell am broadcast -a app.eldermode.ASK --es ask "wifi chalu karo" -n app.eldermode/.AskReceiver`
(debug build only, same receiver: `--ez dump true` saves the screen it reads, `--ez demo true` flies the guide,
`--es brain <url>` sets the Brain address).

## Tests

    cd brain && python3 -m unittest discover -s tests

Tests run on saved screens: most are hand-made from Pixel and Samsung layouts, some using labels read from an emulator,
and one is a real Google Pay home screen from a Pixel, with names replaced. The docker build runs this suite too.
