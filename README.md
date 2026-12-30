# Gambit

A self-hosted chess study workspace for analysing positions, reviewing games and practising with a local coach.

## Screenshots

### Board analysis
![Board analysis with a sample opening and Stockfish continuations](docs/screenshots/board-analysis.png)

### Learnings
![Learning paths in Gambit](docs/screenshots/learnings.png)

### Common patterns
![Searchable common-pattern studies](docs/screenshots/common-patterns.png)

Screenshots use an isolated demo database and a synthetic study position.

## Features

- **Board analysis** - legal move exploration, FEN/PGN loading, move history, evaluation and live Stockfish continuations.
- **Game library and review** - import Chess.com Rapid games or PGN, review move classifications, explore and save branches, and read coach explanations.
- **Coach and practice** - one-way explanations, practice from reviewed games, and separate rated general puzzles with hints, retries and theme statistics.
- **Learnings** - guided openings, middlegame strategies, calculation, defence, pawn structures, endgames, common patterns, gambits and traps. The exchange decisions masterclass includes theory, worked examples and challenges.
- **Play bot** - play Maia-style opponents when enabled or strength-limited Stockfish, with completed games saved to the library.
- **Profile** - rating trends, results, move statistics, training progress and a daily activity calendar.
- **Endgame tables** - optional Syzygy probing for supported positions. The app also supports a trusted-LAN web app layout.

## How to use Gambit

1. Open the workspace and create the owner account on the first visit. Subsequent visits use the saved browser session.
2. Use **Board analysis** for temporary positions. Load a FEN or PGN, move pieces legally, or replay an engine line.
3. In **Game library**, import games and choose **Analyze** or **Review**. Explore variations in the review and save lines you want to keep.
4. Use **Learnings** for guided courses and **Puzzles** for rated practice. **Coach** offers practice from your reviewed games.
5. Play a game in **Play bot** and inspect results, ratings and training progress in **Profile**.

## Setup

### Prerequisites

- Docker with Docker Compose
- MySQL 8.4 with a dedicated database and restricted user, or the bundled MySQL overlay
- An OpenAI-compatible chat completions server for local coaching
- An external assets directory for models and tablebases

The backend includes Stockfish. Maia is optional and requires a larger CPU image and its checkpoint.

### Configure

Copy `.env.example` to `.env` and set the values for your installation. Keep `.env` private and outside Git.

| Variable | Purpose |
| --- | --- |
| `GAMBIT_DB_HOST`, `GAMBIT_DB_PORT` | MySQL address reachable from the backend container |
| `GAMBIT_DB_NAME`, `GAMBIT_DB_USER`, `GAMBIT_DB_PASSWORD` | Dedicated database and account |
| `GAMBIT_DB_ROOT_PASSWORD` | Root password only when using the bundled MySQL service |
| `GAMBIT_SHARED_NETWORK` | Docker network shared with your services |
| `GAMBIT_LLM_BASE_URL`, `GAMBIT_LLM_MODEL` | Reachable LLM base URL and served model identifier |
| `GAMBIT_ASSETS_DIR` | Host directory outside this repository for downloaded assets |
| `GAMBIT_SYZYGY_PATH` | Tablebase path inside the container |
| `GAMBIT_SESSION_SECRET` | Stable, unique session-signing secret |
| `GAMBIT_SECURE_COOKIE` | Set to `true` when serving over HTTPS |

Use a URL-safe database password. Generate a session secret with

```bash
python3 -c 'import secrets; print(secrets.token_hex(32))'
```

Create the shared Docker network if it does not exist, or set `GAMBIT_SHARED_NETWORK` to an existing network.

```bash
docker network create gambit-services
```

For a separately hosted MySQL or LLM server, configure an address reachable from the backend container. Container DNS names work on a shared Docker network. Host services may be reachable through `host.docker.internal`, depending on the host configuration.

For the shared `ml_env` MySQL deployment, set `GAMBIT_SHARED_NETWORK` to the
network containing MySQL, `GAMBIT_DB_HOST` to its network alias (usually
`mysql`), and supply the database name, user and password in `.env`.
The backend connects using `DATABASE_URL` assembled from these settings.

### Start

For an existing MySQL service:

```bash
docker compose up -d --build
docker compose exec -T backend alembic upgrade head
```

The optional `compose.mysql.yaml` starts a separate MySQL container for standalone
installations. It is unnecessary when using the shared `ml_env` MySQL service.
For a standalone database, set `GAMBIT_DB_HOST=mysql` and the root password in `.env`, then use

```bash
docker compose -f compose.yaml -f compose.mysql.yaml up -d --build
docker compose -f compose.yaml -f compose.mysql.yaml exec -T backend alembic upgrade head
```

Wait for MySQL to be ready before migrating. Open [localhost:5173](http://localhost:5173) and create the owner account. The health endpoint is [localhost:8001/api/health](http://localhost:8001/api/health).

Stop with `docker compose down`, including any overlays used at startup. The bundled database uses a named volume and persists across ordinary stops. Configure Docker storage location and backups for your environment.
### Optional models and data

**Maia** runs on CPU when enabled. Download its checkpoint into the external assets directory. On Windows PowerShell

```powershell
./scripts/download-maia.ps1 -Assets "<host-assets-directory>"
```

Set `GAMBIT_ASSETS_DIR` to the same directory as seen by Docker Compose. For other systems and licensing details, see [human context](docs/human-context.md).

```bash
docker compose -f compose.yaml -f compose.maia.yaml up -d --build
docker compose -f compose.yaml -f compose.maia.yaml exec -T backend alembic upgrade head
```

Include the MySQL overlay in these commands if you use it.

**Syzygy** tables are optional. The verified 3-5 piece set uses about 1 GB of external storage. Install or verify it with

```bash
docker compose exec -T backend python -m ml.endgames.download
```

**General puzzles** can be imported from the CC0 Lichess puzzle export into MySQL after migrations. The importer streams the download and filters the sample.

```bash
docker compose exec -T backend python -m ml.puzzles.import_lichess --limit 1500
```

The first ten completed general puzzles calibrate the separate puzzle rating. Hints highlight the starting piece. Incorrect moves can be retried, and game practice does not affect the general-puzzle rating.

### Trusted LAN access

Create the owner account locally first. To serve the compiled app on a trusted network

```bash
docker compose -f compose.yaml -f compose.lan.yaml --profile lan up -d --build lan-web
```

Open `http://<host-lan-ip>:8080` on another device. Allow the port only on a trusted network. HTTP is unencrypted, so use HTTPS before exposing the app beyond that network. On iPhone, open the address in Chrome and use **Share → Add to Home Screen**. The host must remain awake and reachable.

Create the owner account locally before enabling LAN access. For HTTPS, set
`GAMBIT_SECURE_COOKIE=true` in `.env`. Keep the database and LLM gateway on
private networks and never commit `.env`, model files or exported games.

Include any other overlays used by your installation. Stop the LAN service with the same Compose files and `--profile lan stop lan-web`.

## Technical overview

### Code structure

| Path | Responsibility |
| --- | --- |
| `frontend/src/` | React and TypeScript workspace, chessboard, course views and responsive layouts |
| `backend/app/` | FastAPI routes, authentication, SQLAlchemy models and orchestration |
| `backend/migrations/` | Alembic database migrations |
| `ml/coaching/` | LLM prompts, evidence, coaching and retained reports |
| `ml/openings/`, `ml/endgames/`, `ml/learning/`, `ml/patterns/` | Curriculum, annotated studies and progress |
| `ml/puzzles/`, `ml/tactics/` | Puzzle import, rating and move themes |
| `ml/human/`, `ml/bots/` | Maia integration and bot play |
| `docs/` | Screenshots and implementation notes |

For the coaching payload and tactical evidence fields, see [Coach inference](docs/coach-inference.md).

### Pipelines

1. **Position analysis** validates the board and streams Stockfish lines as the search deepens.
2. **Game review** replays the game, evaluates moves, classifies them and prepares coaching from legal lines. Saved reviews and branches are stored in MySQL.
3. **Coaching** uses two model calls. The inference stage receives structured board and move evidence and returns short statements with source IDs. The presentation stage receives only those statements and formats them for the learner. Source IDs are checked, although this cannot prove every inference is correct. Live responses stream the presentation stage. Saved reviews store the completed text.
4. **Prompts** live in `ml/coaching/coach_prompts.yaml`. The file contains shared instructions and task-specific rules for reviews, exploration, hints, lessons, opening practice, human lines and questions. Course supplements use the same pipeline.
5. **Review concurrency** defaults to 10 baseline and 8 verification Stockfish workers in board mode, with 4 shared CPU processes for deterministic move classification. Set `GAMBIT_BOARD_STOCKFISH_WORKERS`, `GAMBIT_BOARD_STOCKFISH_VERIFY_WORKERS` and `GAMBIT_BOARD_CLASSIFY_WORKERS` in `.env` to tune these limits. Stockfish uses one thread per worker. LLM and hybrid reviews retain the existing `GAMBIT_STOCKFISH_WORKERS` and `GAMBIT_STOCKFISH_VERIFY_WORKERS` limits (6 each by default) and the existing inference and formatting limits. Concurrent reviews share the engine capacity. The inference stage uses medium reasoning, with a 512-token budget for live requests and 1,024 for reviews and lessons. Presentation disables reasoning. The model and chat template must support these controls.
6. **Learning and practice** use replayable study positions, guided steps, challenges and stored progress. Maia predictions are optional model-generated alternatives.

### Database design

MySQL stores the owner account, imported games, game analyses and moves, saved variations, puzzles, ratings and activity. SQLAlchemy models live in `backend/app/` and schema changes are managed by Alembic. The owner password is salted and hashed. Browser sessions use a signed, HTTP-only cookie.

There is one current review per game. At the retention threshold of 30 completed reviews, the oldest ten are removed together. Compact statistics and solved-puzzle counts remain available after detailed reviews are removed. Reanalysis replaces the existing review and avoids double-counting.

Downloaded models and tablebases belong in the external assets directory. Keep database backups, private exports and generated benchmark prompt suites outside the repository. The checked-in benchmark reports contain aggregate timings and configuration measurements.

### Development

```bash
docker compose exec -T frontend npm run build
docker compose exec -T backend python -m pytest -q
```

See [implementation status](docs/implementation-status.md) for scope and follow-up work.

## Artwork and licensing

Chess piece vectors are adapted from "Chess board with pieces set for strategy games" by Nendra Wahyu on Vecteezy. Verify the applicable asset license before public redistribution. Maia-3 has its own licensing terms, described in [human context](docs/human-context.md).
