# Fundamentals coverage

The `fundamentals_checklist` in [content.json](content.json) maps core topics to
actual courses or the notation tutorial. The Chess fundamentals page displays
the same map. The automated test checks that every referenced ID exists.

The review uses FIDE's laws for move legality and draw rules, and the Lichess
Practice topic list for tactical and endgame themes. Chess.com's beginner
strategy and opening guidance informed the planning and development sections.
These references are for maintainers and do not appear as required reading.

Run the following from the repository root.

```sh
docker compose exec backend python -m pytest -q tests/test_fundamentals.py
docker compose exec backend python -m ml.curriculum.audit_catalog
docker compose exec backend python -m ml.curriculum.audit_catalog --depth 12 --workers 4
```

The first command checks the map, video metadata and exact notation of the new
examples. The second checks catalogue positions and legal scripted moves.
The third compares moves with Stockfish. Deliberately weak moves in traps and
comparisons can produce warnings. A legal line or a mapped topic alone does
not prove that every explanation or variation is correct.
