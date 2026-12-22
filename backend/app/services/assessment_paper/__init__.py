"""The assessment paper: 30 questions against the job's locked contract (W-89).

`blueprint`   what a paper holds: exact counts per level and field, and which
              skill each question measures. Pure, so everybody on a job gets
              the same skills, section counts and weights.
`inputs`      the one read of what a paper is written from.
`writing`     the model calls that write questions and check them blind.
`verify`      the rules a question and a whole paper must pass.
`bank`        the questions one company reuses.
`generation`  the run: bank, write, check, refill, save.
"""
