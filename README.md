# Gambit

Local chess training and post-game analysis for one user. The original requirements document is stored under D:\GambitDB\documents.

## Development environment

Run commands in WSL from the Gambit directory.

- Frontend: React, TypeScript and Vite in a Node 22 container.
- Backend: FastAPI, python-chess, SQLAlchemy and Alembic in a Python 3.12 container.
- Engine: Stockfish installed in the backend image, using CPU.
- Database: the existing ml_env MySQL 8.4 service, with a separate gambit database and restricted user.
- Assets: /mnt/d/GambitDB for future models, datasets and tablebases.
- Local LLM: the existing ml_env llm-server, used by the coaching package under ml/.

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

The workspace starts with the standard chess position. Load a FEN/PGN or enable the free position editor to place pieces. Stockfish publishes its first three lines at depth 10, then updates them as it searches up to depth 25 or a 30-second safety limit.

For access from another device on the same trusted Wi-Fi, run this from WSL in the Gambit directory

```bash
docker compose -f compose.yaml -f compose.maia.yaml -f compose.lan.yaml --profile lan up -d --build lan-web
```

Open `http://WINDOWS_LAN_IP:8080` on the other device. Find the Windows Wi-Fi IPv4 address with `ipconfig`. If Windows Firewall blocks access, allow TCP 8080 on the Private network profile only. The LAN service serves compiled frontend assets and proxies the API. MySQL remains bound to localhost. Login is required. Use a trusted network because LAN HTTP is unencrypted.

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

Game Review stores one analysis per game. Choose Quick, Standard or Deep. Reanalysis replaces engine results and generated coach lines while preserving saved user branches. Explore legal moves on the board, save a line explicitly, or return to the actual game to discard an unsaved exploration.

The classifier uses engine evaluations, a small curated opening list and conservative sacrifice/alternative-move heuristics. Labels follow the familiar Chess.com vocabulary but are Gambit's own approximations. Forced moves are also marked in the detail panel.

PGNs imported from other sites can be saved through the library. The game schema supports a bot source and player perspective for future Gambit bot games. Bot play is planned for a later phase.

## Coaching

The top-level `ml/coaching/` package owns evidence, prompts, local model calls, coaching steps and practice selection. The backend exposes thin API routes in the same deployment.

Moves below Excellent receive two one-way coaching steps. Each step links to a saved legal engine line. Board-derived explanations are available immediately and the local model enriches them in the background. The model can make mistakes, so the engine lines remain available for verification. Coaching has no chat or conversation history.

Practice draws shuffled positions from the owner's analyzed games. Move on the board for coaching feedback, retry mistakes, and explore freely after solving. The board shows an evaluation bar without engine lines or suggestions. Rating estimates are provisional, with Gambit initialized from the latest Chess.com rating or 1200 and updated from analyzed game move quality and practice results. Reanalysis updates the existing game event instead of counting it twice. Coach practice has its own provisional rating. These estimates are not calibrated Elo ratings.

Activity shows a combined daily rating chart, phase error counts and opening results. Coach shows weakness patterns and recent analyzed games with ratings and results. See [implementation status](docs/implementation-status.md) for the remaining phases. The existing local `mugiwara-9b` model uses a 2,048-token output limit and a 1,024-token reasoning budget for coaching.

The single-analysis migration refuses to run if an installation contains multiple legacy analyses for a game. It preserves existing records. Archive duplicates separately before applying the migration if needed.

## Storage boundaries

Keep source code in the Gambit repository. Store downloaded models, tablebases, external game files and documents under `D:\GambitDB` (mounted as `/mnt/d/GambitDB` in WSL), or store application records in the MySQL database. Docker-managed database volumes remain on Docker Desktop's configured D: disk. Do not download datasets or model weights into the repository. Development build output goes to the frontend container's temporary directory, and dependencies live in Docker volumes or images.

After updating the schema, run `docker compose exec -T backend alembic upgrade head`. The backend and frontend share the existing Compose deployment. No additional model download is required for the current coach.

## Opening lessons

Open the Openings tab to practise eight White and Black repertoires. Guided lessons offer move hints, while challenges test recall. Completions are tracked separately in Activity.

## Learnings, Profile and review retention

Learnings contains the opening course. Each selected opening line automatically requests three Maia continuations from its final position. Select a continuation to preview it on the board. Maia must be enabled and its checkpoint available.

Profile uses the rating chart's duration for the game-results table. Win rate is wins divided by games with known results, including draws in the denominator.

When the 30th completed review is saved, Gambit removes the ten oldest completed reviews and their game records together, leaving 20. Compact statistics, rating events and solved-puzzle counts remain. Unsolved puzzles from removed games are no longer available. Archived games are skipped during reimport. This also removes saved branches for those games.

Deep review is the default and can search up to depth 25 for up to three seconds per position. Select Quick or Standard for faster reviews.

## Play bot

Choose Play bot to start a resumable local game. Random colour and Maia are the defaults. Maia uses rating-conditioned human-style move predictions. Stockfish offers strength-limited play from 1320 to 2600. These targets are approximate. Completed games appear in the library and Profile, and update the provisional Gambit estimate once. Analyzed bot games follow the same retention policy as other reviews.
