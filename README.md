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

## Progressive analysis and LAN access

The workspace starts with an empty position editor. Choose Starting position, load a FEN/PGN, or place pieces and apply the position. Stockfish publishes its first three lines at depth 10, then updates them as it searches up to depth 25 or a 30-second safety limit.

For access from another device on the same trusted Wi-Fi, run this from WSL in the Gambit directory

```bash
docker compose -f compose.yaml -f compose.lan.yaml --profile lan up -d --build lan-web
```

Open `http://WINDOWS_LAN_IP:8080` on the other device. Find the Windows Wi-Fi IPv4 address with `ipconfig`. If Windows Firewall blocks access, allow TCP 8080 on the Private network profile only. The LAN service serves compiled frontend assets and proxies the chess API. MySQL remains bound to localhost. LAN access has no login, so use it only on a trusted network.

Stop LAN access with

```bash
docker compose -f compose.yaml -f compose.lan.yaml --profile lan stop lan-web
```

## Artwork

Chess piece vectors are adapted from “Chess board with pieces set for strategy games” by Nendra Wahyu on Vecteezy (asset 85633439). Attribution appears in the analysis workspace. The supplied license information recommends attribution for Free License downloads. Check the applicable Vecteezy terms before redistributing the artwork.

## Accounts and Phase 1B

On first use, open http://localhost:5173 and create the single owner account. Signup closes after the owner is created. The browser keeps a signed, HTTP-only session cookie for 90 days and renews it when the workspace is opened. Use Sign out to clear it.

For a new installation, copy .env.example to .env, set the MySQL credentials, and set GAMBIT_SESSION_SECRET to a unique random value. Generate one with `python3 -c 'import secrets; print(secrets.token_hex(32))'`. Start MySQL and the Gambit containers, then run `docker compose exec -T backend alembic upgrade head` before creating the owner. Keep the signing secret stable to preserve sessions.

Create the owner locally before enabling the optional LAN service. LAN HTTP traffic is unencrypted. Use only a trusted network, and enable secure cookies when deploying behind HTTPS.

The Game library imports public Chess.com Rapid games by username. Imports run sequentially, retain the original PGN, deduplicate by game URL and refresh recent archives on subsequent imports. Browse by player, opening, date, colour, result and rating, then open a saved game in Analysis. The Activity view records imported games and analysis sessions. Chess.com public archive freshness depends on its API cache.

## Board Analysis and Game Review

Board Analysis is a temporary workspace for arbitrary FENs, PGNs and variations. It runs Stockfish and does not save positions, games or engine lines. Its activity can be counted in the calendar.

Game Review opens a saved library game. Choose Quick, Standard or Deep and start analysis. Gambit stores the evaluation and candidate lines for each position, move classifications and engine settings in a new version. Reopening a completed version uses the saved results. Reanalysis creates another version.

The classifier uses engine evaluations, a small curated opening list and conservative sacrifice/alternative-move heuristics. Labels follow the familiar Chess.com vocabulary but are Gambit's own approximations. Forced moves are also marked in the detail panel.

PGNs imported from other sites can be saved through the library. The game schema supports a bot source and player perspective for future Gambit bot games. Bot play and LLM coaching are planned for later phases.
