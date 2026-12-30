# Editing the curriculum

The shared source of authored course content is [content.json](content.json).
The application reads it through `ml.curriculum.content`. Python modules provide
types, validation, interactive behaviour and generated explanations.

## Where to edit

| Section | Contents |
| --- | --- |
| `openings` | Courses, move orders, variations, comparisons, gambit notes and optional videos |
| `endgames` | Lesson descriptions, positions and technique notes |
| `concepts` | Middlegame, calculation, gambit and trap lessons and exercises |
| `masterclasses` | Exchange, calculation and self-analysis workshop material |
| `study_notes` | Recognition, plans, defensive resources and transitions |
| `patterns` | Common-pattern positions, routes and pinned curricula |
| `notation` | Tutorial examples and exercise starting positions |
| `difficulty` | Editorial difficulty levels and ordering |
| `references` | Maintainer research references, hidden from learners |
| `study_examples` | Editable positions, move sequences, teaching points and screened comparisons |
| `screened_lines` | Reviewed engine comparisons for scripted lesson and masterclass lines |
| `miscellaneous_watches` | Optional video library and topic descriptions |

Keep course IDs stable because saved progress refers to them. When adding a
course, copy a nearby entry of the same kind and update its notes, difficulty
and any related comparison or exercise entries. Use standard algebraic notation
for moves and six-field FEN for positions. Check that every line is legal from
its stated starting position. JSON uses double-quoted strings and escaped
newlines; triple-quoted strings are available in Python, not JSON.

## Validate changes

Run these commands inside the backend container from the repository root.

```sh
docker compose exec backend python -m ml.curriculum.audit_catalog
docker compose exec backend python -m ml.curriculum.audit_catalog --depth 12 --workers 4
docker compose exec backend python -m pytest -q
```

The optional Stockfish pass compares scripted moves with engine alternatives.
Its warnings include deliberately weak moves in traps and comparison lines.
Review them in context; a depth-limited score alone does not establish that
an example is wrong. Use `--report PATH` to save detailed results. The audit
does not write to the application database.

The development server watches JSON changes. Restart the backend after editing
if running without the development reloader.

## Study slides and screening

Study examples are stored as six-field FEN positions and UCI moves. Each slide
uses the position at that move, with descriptions calculated from legal board
state. Edit the teaching point and source note alongside a line when changing
its purpose. Keep the positions distinct within a lesson.

Run the catalogue audit and the study screening before changing examples:

```sh
docker compose exec backend python -m ml.curriculum.audit_catalog --depth 12 --workers 4
docker compose exec backend python -m ml.curriculum.audit_study_slides --depth 12 --workers 4
```

Screening is depth-limited. Deliberate mistakes in trap demonstrations may be
flagged. The stored comparisons explain selected alternatives in context.
The build script is a starting point for generating cases, and hand-authored
cases and comparisons should be preserved when editing the catalogue.
See [STUDY_AUDIT.md](STUDY_AUDIT.md) for the audit scope and counts.

## Study repetition

The shared study reader groups a case with a longer line when its positions
are a subset of that line. Lines with the same starting and ending position
can also be grouped. Different branches remain available, and an identical
position and move is explained only once per lesson. Original cases and notes
remain in `study_examples` in `content.json`.

Stage IDs remain stable for saved progress. Redundant study slots are hidden
and skipped during navigation. Practice, challenges and specialist courses
keep their existing workflows.

Regenerate the per-lesson report inside the backend container with
`python -m ml.curriculum.audit_study_repetition`. See
[STUDY_REPETITION_AUDIT.md](STUDY_REPETITION_AUDIT.md).
