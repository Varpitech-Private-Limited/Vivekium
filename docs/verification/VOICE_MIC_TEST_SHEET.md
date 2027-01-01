# Microphone test sheet

**Status:** not done. Nobody has yet spoken into the new mic button: automated tests use a stand-in for the browser's recognition, so **the microphone is not proven** until this sheet is filled in. One person, about 15 minutes for each browser. Use a test candidate and a test job whose skills name PostgreSQL, Kubernetes and FastAPI. Write what you see, not what you expected.

| | Chrome on Windows | Chrome on a Mac | Safari on a Mac |
|---|---|---|---|
| Tester and date | | | |
| Browser version | | | |
| System version | | | |
| Microphone (built in, headset) | | | |
| On a Mac: Siri on? Dictation on? | not needed | | |

## Steps

| # | Do this | It should | Chrome, Windows | Chrome, Mac | Safari, Mac |
|---|---|---|---|---|---|
| 1 | Open the link, accept both ticks, pass the system check, start, press Ready. Type "abc 123" | Letters and numbers appear in full screen | | | |
| 2 | Press the mic | The button shows it is listening. Note every question the browser asks | | | |
| 3 | Say sentence A | Words appear while you speak | | | |
| 4 | Be silent for 30 seconds, then say sentence B | The mic is still on, and no words are lost or doubled | | | |
| 5 | With the mic on, type " (typed)" at the end, then say sentence C | Your typing stays, and the new words come beside it | | | |
| 6 | Look at the screen after step 2 | You are still in full screen, and no "You left the conversation screen" showed | | | |
| 7 | Click in the middle of the text and say "one two three" | The words go where you clicked | | | |
| 8 | Press the mic again | The mic turns off and the text stays. Nothing is sent | | | |
| 9 | Turn the mic on, speak, press Send | The answer is sent and the mic is off. No late words in the next box | | | |
| 10 | Turn the mic on, speak, go to another window and come back | The mic is off and the words are kept | | | |
| 11 | Block the microphone for the site, press the mic | One plain sentence, and typing works | | | |
| 12 | Mic on, turn the internet off, speak | One plain sentence, the words are kept, and typing works | | | |
| 13 | Safari only: turn Siri and Dictation off, press the mic | One plain sentence that names Siri or Dictation, and typing works | not needed | not needed | |
| 14 | Speak without a pause for 3 minutes | No words lost or doubled. Note any gap and at what time | | | |
| 15 | Finish the interview | It ends at once, with no voice review | | | |
| 16 | Open the same link in another browser (Edge or Firefox) | The panel "Take this assessment in Google Chrome" with a link to copy | | | |

## Sentences

Say each at your usual speed. Copy the text from the box exactly as it came, mistakes included.

- **A.** "We moved our orders table from MySQL to PostgreSQL and kept both running for two weeks."
- **B.** "I deploy the service on Kubernetes with three replicas and a rolling update."
- **C.** "The API is written in FastAPI, and it reads from PostgreSQL through a connection pool."

| Sentence | Chrome, Windows: raw text | Chrome, Mac: raw text | Safari, Mac: raw text |
|---|---|---|---|
| A | | | |
| B | | | |
| C | | | |

| Word | Chrome, Windows: right? | Chrome, Mac: right? | Safari, Mac: right? |
|---|---|---|---|
| PostgreSQL | | | |
| Kubernetes | | | |
| FastAPI | | | |

## Afterwards

- Open the candidate's Conversation notes. Speaking must not show as a paste or as leaving the screen. What they say:
- Result for each browser (works, works with faults, does not work) and the faults:
