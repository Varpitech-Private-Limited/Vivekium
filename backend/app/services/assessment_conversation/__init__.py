"""The old assessment, kept only for a candidate who had STARTED it (W-91).

Everybody else takes the paper (`services/assessment_paper`). A conversation
with `started_at` set and no paper keeps its old rules to the end: one question
at a time, one clock per question, typed or spoken prose, AI follow-ups.

WHAT STAYS FOR IT. This package, `interviewer`, `ppi_interview`,
`answer_classification`, `vaada_context`, `interview_telemetry`,
`assessment_formats/evaluation`, `workers/tasks_voice`, the voice and
per-question clock settings, the start, respond, draft and voice routes in
`api/assessment_conversation`, and `assessment-conversation.tsx` with its
answer components. Nothing of it asks a coding question.

WHEN IT CAN GO. When this returns zero, read across every tenant:

    SELECT count(*) FROM assessment_conversations
    WHERE started_at IS NOT NULL AND mode <> 'paper'
      AND status NOT IN ('completed', 'terminated');

Old REPORTS do not need it: they are read from their stored rows.
"""
