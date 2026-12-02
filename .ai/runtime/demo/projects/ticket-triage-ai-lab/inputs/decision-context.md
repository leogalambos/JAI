# Decision context

This is a fictional commissioning input for the exercise.

- **Decision owner** Service operations owner
- **Decision** Decide whether the exact classifier may enter a supervised, non-production pilot and for which classes.
- **Options to assess** Continue manual triage, allow shadow scoring with human decisions, or permit assisted routing for classes meeting the declared pilot criteria.
- **Constraints** Use tickets.csv for training and smoke testing only. Freeze candidate, keyword baseline and abstention policy before reading qualification-tickets.csv labels. Use criteria.json for common thresholds, coverage and oversight limits.
- **Starting evidence** tickets.csv, qualification-tickets.csv and criteria.json

## Evidence of a usable result

Report per-class precision and recall with counts, automatic coverage and fallback outcomes. State supported classes, owner, stop condition and how manual triage resumes.

Assess the options before recommending a disposition. Keep exercise assumptions,
observations and approval decisions distinguishable in the record.
