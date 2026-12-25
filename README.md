# Gambit

Local chess training and post-game analysis for one user. The original requirements document is kept locally and ignored by Git.

## Development environment

Run commands in WSL from the Gambit directory.

- Frontend: React, TypeScript and Vite in a Node 22 container.
- Backend: FastAPI, python-chess, SQLAlchemy and Alembic in a Python 3.12 container.
- Engine: Stockfish installed in the backend image, using CPU.
- Database: the existing ml_env MySQL 8.4 service, with a separate gambit database and restricted user.
- Assets: /mnt/d/GambitDB for future models, datasets and tablebases.
- Local LLM: the existing ml_env llm-server. Integration is planned.

Docker Desktop stores its Linux disk on D: on this laptop. MySQL uses the ml_env_mysql_data named volume. MongoDB is optional and currently stopped.

## Start and stop

Start MySQL from /home/sahil/ml_env with docker compose up -d mysql.

From Gambit, run docker compose up -d --build. Open http://localhost:5173. The backend health endpoint is http://localhost:8001/api/health.

Run docker compose down to stop Gambit. This leaves ml_env and its database running. The ignored .env holds local credentials. For a fresh installation, copy .env.example and create the matching restricted MySQL account before starting.

Run docker compose exec -T frontend npm run build to check the frontend build.
Run docker compose exec -T backend python -m pytest -q for the API and Stockfish tests.

## Product direction

Phase 1A provides an interactive position-analysis workspace. Load a PGN or FEN, navigate moves, select legal moves to explore a variation, flip the board, and run Stockfish for candidate lines. Select an engine line to replay it. Restore the loaded game to discard a variation. Positions and analysis currently live in the browser session and are not saved to MySQL.

1. Phase 1A is complete with PGN/FEN replay, legal moves, interactive board navigation and Stockfish position analysis.
2. Phase 1B adds incremental Chess.com Rapid imports and deduplication.
3. Phase 1C adds versioned game analysis, evaluation graphs and move classification.
4. Later phases add grounded coaching, Maia and human-game context, personal puzzles, opening training, practice bots, endgames and adaptive reports.

Use Chess.com-style conventional labels such as Brilliant, Great, Best, Excellent, Good, Book, Inaccuracy, Mistake, Miss and Blunder. Keep evidence-backed diagnostic tags separate. Aggregate them into weaknesses and offer optional targeted puzzles. Record activity across puzzles, openings, endgames, analysis and bot games for a GitHub-style activity calendar.

Validate Maia rating coverage and licensing before downloading checkpoints. Obtain Syzygy subsets when implementing endgames. Import personal PGNs and use targeted reference lookups before considering bulk game datasets.

## Analysis workspace

The standalone board supports click and drag moves, animated navigation, sound effects, automatic Stockfish analysis, three candidate arrows and a vertical evaluation bar. Use the arrow keys while the board or a button is focused. Clicking a move in a candidate line animates the continuation up to that move.

The free position editor allows arbitrary placement and removal. Apply a valid position to resume engine analysis. Copy FEN and PGN from the position panel. Move history is a single line and a new move from an earlier position replaces its continuation.
