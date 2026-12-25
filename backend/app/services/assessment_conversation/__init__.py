"""The Vivekium AI interview: the one assessment engine (W-106, W-107).

One text chat interview on one 60 minute server clock, which stops only while
a question is being written. Code decides the question count, the slot types,
their order and the one extra turn per main question; a model words each
question and its hidden rubric and screens each answer. Spoken answers come
from Sarvam through the relay, with Amazon Transcribe as the fallback, and are
sent as text. Contract: docs/architecture/AI_INTERVIEW_DESIGN.md.

    slots       the plan in code
    inputs      what a writer reads, screened, without pay
    writer      one question, then its rubric in a second call
    style       the checks every written question passes
    generation  prepared at invite, written live one ahead, reserves
    turns       the turn loop, the guardrails and the finish
    followup    the deterministic follow-up table
    clock       the one interview clock
    pauses      the one pause record
    restart     resets an unfinished assessment of an older format
"""
