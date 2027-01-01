"""The Vivekium AI conversation: the one assessment engine (W-106, W-107;
Final Build Document sections 4 and 5).

One conversation on one 90 minute server clock (plus employer extra time),
which stops only while a question is being written or during a permitted
break. There is no fixed number of questions: the coverage ledger, in code,
decides the follow-ups, the next question, the close and the three gates. A
model writes the questions, reads each answer for the sub-parameters it
touched, and screens each answer. Every answer arrives as text: a candidate who
speaks has their own browser write the words in the answer box, and the server
never hears or learns it. Contract:
docs/architecture/AI_INTERVIEW_DESIGN.md.

    coverage    the ledger, the gates and the time control
    agent       the resume study (once) and the reading of each answer
    slots       kinds of question, their timing, the rubric slot, the level
    inputs      what a writer reads, screened, without pay
    writer      one candidate's question set, then each rubric
    style       the checks every question passes (35 words, never-ask list)
    generation  prepared at invite, placed as chosen, written live when needed
    turns       the turn loop, the guardrails and the finish
    followup    what comes before the coverage decides
    clock       the one conversation clock
    pauses      the one pause record
    restart     resets an unfinished assessment of an older format
"""
