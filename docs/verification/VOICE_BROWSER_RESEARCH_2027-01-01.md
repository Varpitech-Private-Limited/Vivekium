# Speech to text in the browser

**Status:** measurement. Read on 2027-01-01 for the browser voice change (owner, 2027-01-01). "Verified" means a primary source (a specification, the browser maker's documentation, or the browser's own source code) was read and says it. It does **not** mean it was seen happening: no automated browser recognises speech, and no real Mac was used. What a person must still check is [VOICE_MIC_TEST_SHEET.md](VOICE_MIC_TEST_SHEET.md).

Source code was read on the `main` branches on 2027-01-01 (Chromium main was version 162.0.8253.0). Code on `main` can differ from the browser a candidate has.

## What changes the design

1. **No desktop Chrome has an Indian English pack for recognition on the computer.** Asking for `en-IN` finds the first English pack, which is US English. So on most computers the voice goes to Google's service, and the consent sentence ("depending on your device") is needed as written.
2. **Hints for technical terms (`phrases`) work only when Chrome recognises on the computer.** With Google's service, and in Safari, `voice_terms` change nothing. The terms are sent when they can help and never cause a failure.
3. **Every session ends by itself.** The page restarts it.
4. **Safari needs Siri or Dictation switched on in macOS**, which a web page cannot see in advance.
5. **The Chrome logo and the Safari icon may not be used** without the owner's permission from Google and Apple. The browser names in plain text may.

None of these changes a locked owner decision.

## Recognition on the computer

| Fact | Status | Source |
|---|---|---|
| `SpeechRecognition.available({langs, processLocally})` answers `unavailable`, `downloadable`, `downloading` or `available`. Blocked by permissions policy, it answers `unavailable` | Verified | [Web Speech API draft, 27 October 2026](https://webaudio.github.io/web-speech-api/), [MDN](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition/available_static) |
| `install()` downloads a language pack and needs a click when it would download. The product never calls it: a large download needs the owner's word | Verified | [MDN](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition/install_static) |
| `processLocally` is false unless set, and then the browser chooses | Verified | [MDN](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition/processLocally) |
| With `processLocally` on and no pack, `start()` fails. MDN names `service-not-allowed`; Chromium's code gives `language-not-supported` | Sources disagree; both are handled | [MDN](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition/processLocally), [Chromium](https://raw.githubusercontent.com/chromium/chromium/main/content/browser/speech/speech_recognition_manager_impl.cc) |
| Chrome 139 (5 August 2025) has `available`, `install` and `processLocally`, and the name without `webkit` | Verified | [MDN compatibility data](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/SpeechRecognition.json) |
| The desktop packs include no `en-IN`; it is matched by language alone to the first `en` pack, `en-US` | Verified in code, not on a computer | [pack list](https://raw.githubusercontent.com/chromium/chromium/main/components/soda/constants.cc), [matching](https://raw.githubusercontent.com/chromium/chromium/main/chrome/browser/speech/on_device_speech_recognition_impl.cc) |
| Chrome may say `downloadable` for a pack that is there, until the microphone is allowed or the site itself fetched it (against fingerprinting). The voice then goes to Google's service | Verified in code | [Chromium](https://raw.githubusercontent.com/chromium/chromium/main/chrome/browser/speech/on_device_speech_recognition_impl.cc) |
| The permissions policy `on-device-speech-recognition` defaults to the page's own origin. Left out of the product's header, nothing is blocked | Verified | [MDN, 30 September 2025](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy/on-device-speech-recognition), [Chromium](https://raw.githubusercontent.com/chromium/chromium/main/services/network/public/cpp/permissions_policy/permissions_policy_features.json5) |
| Safari has none of `available`, `install`, `processLocally` and `phrases` | Verified | [MDN compatibility data](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/SpeechRecognition.json) |
| Safari recognises on the Mac when macOS supports the language there, otherwise at Apple. The page is not told which | Verified in code and in Apple's text | [WebKit](https://raw.githubusercontent.com/WebKit/WebKit/main/Source/WebCore/Modules/speech/cocoa/WebSpeechRecognizerTask.mm), [Apple, 14 December 2026](https://www.apple.com/legal/privacy/data/en/ask-siri-dictation/) |
| Chrome otherwise sends the sound to `https://www.google.com/speech-api/full-duplex/v1` | Verified in code | [Chromium](https://raw.githubusercontent.com/chromium/chromium/main/content/browser/speech/network_speech_recognition_engine_impl.cc) |

## Hints and punctuation

| Fact | Status | Source |
|---|---|---|
| `phrases` holds `SpeechRecognitionPhrase(phrase, boost)`, boost from 0 to 10, 1 unless given. Chrome 142 (28 October 2025) | Verified | [MDN](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition/phrases), [compatibility data](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/SpeechRecognitionPhrase.json) |
| Where phrases are not supported the session fails with `phrases-not-supported`. Chrome supports them only with `processLocally`. The product then tries once more without them | Verified in code | [Chromium](https://raw.githubusercontent.com/chromium/chromium/main/third_party/blink/renderer/modules/speech/speech_recognition.cc) |
| `unspokenPunctuation` asks for punctuation nobody spoke. Announced 28 May 2026 for desktop Chrome 151; experimental | Verified | [blink-dev](https://groups.google.com/a/chromium.org/g/blink-dev/c/cD_-fohuHrs), [MDN](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognition/unspokenPunctuation) |
| It acts only on the computer; the code for Google's service does not use it | Verified in code | [Chromium](https://raw.githubusercontent.com/chromium/chromium/main/content/browser/speech/network_speech_recognition_engine_impl.cc) |

## Sessions and time limits

| Fact | Status | Source |
|---|---|---|
| `continuous` and `interimResults` are off unless set; `end` always follows; `start()` on a running session throws; `stop()` asks for a last result and `abort()` does not. The draft states no time limit | Verified | [Web Speech API draft](https://webaudio.github.io/web-speech-api/) |
| Chrome: no speech for 8 seconds gives `no-speech`; 15 seconds of silence ends a continuous session. No longest session was found in the code read | Verified in code; the limit of Google's own service is not published | [Chromium](https://raw.githubusercontent.com/chromium/chromium/main/content/browser/speech/speech_recognizer_impl.cc), [network engine](https://raw.githubusercontent.com/chromium/chromium/main/content/browser/speech/network_speech_recognition_engine_impl.cc) |
| Chrome on a desktop keeps recognising in a hidden tab, so the page must stop it; a second session ends the first | Verified in code | [Chromium](https://raw.githubusercontent.com/chromium/chromium/main/content/browser/speech/speech_recognition_manager_impl.cc) |
| Safari: `continuous` is partial from 14.1 and full from 17 | Verified | [MDN compatibility data](https://raw.githubusercontent.com/mdn/browser-compat-data/main/api/SpeechRecognition.json) |
| Safari: WebKit allows a task one hour; Apple's older note (2017) says one minute for a request to its servers | Verified in code and note; which applies today is **not verified** | [WebKit](https://raw.githubusercontent.com/WebKit/WebKit/main/Source/WebCore/Modules/speech/cocoa/WebSpeechRecognizerTask.mm), [Apple QA1951](https://developer.apple.com/library/archive/qa/qa1951/_index.html) |
| Safari: several or stuck results in continuous mode, fixed in February 2023 | Verified | [WebKit bug 252936](https://bugs.webkit.org/show_bug.cgi?id=252936) |
| A phrase sometimes arrives twice around a restart | **Not verified** (seen only in search results). Guarded all the same: three or more repeated words across a join are dropped | |

## What each error code means

| Code | Chrome | Safari | Status |
|---|---|---|---|
| `not-allowed` | The microphone permission is denied or taken back | Microphone or speech permission denied or declined, or the page is not visible | Verified in code |
| `service-not-allowed` | Recognition on the computer is not permitted, or Google's service refused | macOS has no recogniser for it: language or service unavailable. Dictation and Siri both off giving this is an inference from the code, **not verified** | Code |
| `audio-capture` | The sound could not be captured | The sound source could not be made | Verified in code |
| `network` | No connection to Google's service | Not sent by the code read | Verified in code |
| `language-not-supported` | The language pack is missing | Not sent by the code read | Verified in code |
| `no-speech` | Nothing heard for 8 seconds | Not sent by the code read; the session only ends | Verified in code |
| `aborted` | The page or another session stopped it | Another request began, or the task failed | Verified in code |

Sources: [Chromium](https://raw.githubusercontent.com/chromium/chromium/main/content/browser/speech/speech_recognizer_impl.cc), [WebKit error codes](https://raw.githubusercontent.com/WebKit/WebKit/main/Source/WebCore/Modules/speech/SpeechRecognitionErrorCode.h), [WebKit permissions](https://raw.githubusercontent.com/WebKit/WebKit/main/Source/WebKit/UIProcess/SpeechRecognitionPermissionManager.cpp), [MDN](https://developer.mozilla.org/en-US/docs/Web/API/SpeechRecognitionErrorEvent/error). Whether Safari always sends `end` after an error is **not verified**, so the page does not wait for it.

## Permissions, clicks and full screen

| Fact | Status | Source |
|---|---|---|
| Safari's recognition needs Siri switched on in macOS (WebKit, 2021), or Siri or Dictation (WebKit bug, 2021). Dictation is in System Settings, Keyboard, Dictation | Verified as stated in 2021; today's macOS **not verified** | [WebKit, 29 April 2021](https://webkit.org/blog/11648/new-webkit-features-in-safari-14-1/), [bug 225298](https://bugs.webkit.org/show_bug.cgi?id=225298), [Apple](https://support.apple.com/guide/mac-help/use-dictation-mh40584/mac) |
| Safari asks separately for speech recognition and for the microphone. The microphone for one site is set in Safari, Settings, Websites, Microphone | Verified in code and help | [WebKit](https://raw.githubusercontent.com/WebKit/WebKit/main/Source/WebKit/UIProcess/SpeechRecognitionPermissionManager.cpp), [Apple](https://support.apple.com/guide/safari/websites-ibrwe2159f50/mac) |
| How long Safari remembers the answer, and whether its question takes the page out of full screen | **Not verified** | |
| Chrome asks for the microphone once for a site. The system check asks before full screen, so Chrome should not ask again inside it | Inference, **not verified** | |
| `start()` needs no click: neither the draft nor Chromium's code asks for one. The product starts only on a click; its quiet restarts have none | Verified for Chrome. For Safari **not verified** | [Web Speech API draft](https://webaudio.github.io/web-speech-api/) |
| Safari has full screen under the standard names from 16.4 (27 March 2023) | Verified | [WebKit](https://webkit.org/blog/13966/webkit-features-in-safari-16-4/) |
| Letters can be typed in Safari's full screen on a Mac. An old fault ([bug 121496](https://bugs.webkit.org/show_bug.cgi?id=121496)) blocked them; the code read allows them | Verified in code, **not on a Mac**. First step of the test sheet | [WebKit](https://raw.githubusercontent.com/WebKit/WebKit/main/Source/WebKit/WebProcess/FullScreen/WebFullScreenManager.cpp) |
| Safari has no `navigator.keyboard.lock`. Safari 26.4 (24 March 2026) lists a keyboard lock option for full screen, but WebKit's main branch marks it unstable and off | Sources disagree. Not used | [MDN](https://developer.mozilla.org/en-US/docs/Web/API/Keyboard/lock), [WebKit](https://webkit.org/blog/17862/webkit-features-for-safari-26-4/) |

## Logos

| Fact | Status | Source |
|---|---|---|
| Google's Chrome logo needs approval through its Partner Marketing Hub. Its product names may be written as plain text | Verified; the Hub's own Chrome page needs a sign in and was not read | [Google brand rules](https://about.google/brand-resource-center/rules/), [guidance](https://about.google/brand-resource-center/guidance/) |
| Apple's icons need a licence. The word Safari may be used to refer to it, with a credit line | Verified | [Apple guidelines](https://www.apple.com/legal/intellectual-property/guidelinesfor3rdparties.html) |

So the panel shows neutral computer icons, the names in plain text and one trademark line.

## Not read

The Apple forum thread 694847 refused the request, chromestatus.com needs a browser to show its pages, and most of Apple's Speech framework pages show only a title without one.
