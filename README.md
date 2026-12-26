# Gambit

A local chess training workspace with game analysis, coaching, practice, opening lessons and bot games.

## Requirements

- Docker with Docker Compose
- A MySQL 8.4 server and a dedicated database and user
- An OpenAI-compatible chat completions server for LLM coaching
- An external directory for models and datasets

The frontend, API and Stockfish run in containers. Maia is an optional CPU model with a larger image and a separate checkpoint.

## Configure

Copy `.env.example` to `.env` in the project directory. Keep `.env` private and out of Git.

| Variable | Meaning |
| --- | --- |
| `GAMBIT_DB_HOST`, `GAMBIT_DB_PORT` | MySQL address reachable from the backend container |
| `GAMBIT_DB_NAME`, `GAMBIT_DB_USER`, `GAMBIT_DB_PASSWORD` | Dedicated database and account |
| `GAMBIT_SHARED_NETWORK` | Existing Docker network shared with your services |
| `GAMBIT_LLM_BASE_URL` | Server base URL reachable from the backend, without `/v1` |
| `GAMBIT_LLM_MODEL` | Model identifier accepted by that server |
| `GAMBIT_ASSETS_DIR` | Host directory outside the repository for downloaded assets |
| `GAMBIT_SYZYGY_PATH` | Optional container path for verified Syzygy tables, default `/assets/Tablebases/Syzygy` |
| `GAMBIT_SESSION_SECRET` | Long random secret for signed sessions |

Use a URL-safe database password. Generate a session secret with `python3 -c 'import secrets; print(secrets.token_hex(32))'`. Keep it stable to retain browser sessions.

Create the shared network if it does not exist.

```bash
docker network create gambit-services
```

Set `GAMBIT_SHARED_NETWORK` to its name. If your services already share a Docker network, use that network instead. Container DNS names work on the shared network. A server on the host can usually be reached through `host.docker.internal`. Check connectivity from the backend container.

### MySQL

Provision the database and a restricted account on your MySQL server. Alternatively, run the optional bundled MySQL service. Set `GAMBIT_DB_HOST=mysql` and add a strong `GAMBIT_DB_ROOT_PASSWORD` to `.env` first.

```bash
docker compose -f compose.yaml -f compose.mysql.yaml up -d mysql
```

The optional service stores data in a Docker named volume. Configure Docker's storage location to suit your machine. It does not publish the database port to the host.

### LLM server

Host an OpenAI-compatible server exposing `/v1/chat/completions`, or use an existing reachable server. Set its base URL and served model name in `.env`. Coaching can fall back to board-derived explanations when the LLM is unavailable.

Coach requests ask for medium reasoning effort. Live explanations use a 512-token reasoning budget and a 1,024-token total generation cap. Saved game-review explanations are refined in the background with a 1,024-token reasoning budget and a 2,048-token total cap. Move-exploration and game-practice explanations stream into the page. The server's model chat template must support reasoning controls for those settings to take effect. Coach prompts are grounded in supplied legal lines and engine evidence.

## Start

For an existing MySQL service:

```bash
docker compose up -d --build
docker compose exec -T backend alembic upgrade head
```

When using the bundled MySQL overlay, include `-f compose.yaml -f compose.mysql.yaml` in Compose commands. Wait for MySQL to be ready before running migrations.

Open http://localhost:5173 and create the owner account. The backend health endpoint is http://localhost:8001/api/health. Sessions last up to 90 days and renew when the workspace opens.

Stop Gambit with `docker compose down`. This does not stop independently hosted services. The bundled database volume persists unless explicitly removed.

## Maia

Download the checkpoint outside the repository. On Windows PowerShell, supply the desired assets directory.

```powershell
./scripts/download-maia.ps1 -Assets "C:\\path\\to\\gambit-assets"
```

Point `GAMBIT_ASSETS_DIR` to that same directory in the host environment where Compose runs. In WSL, use the corresponding mounted path. See [human context](docs/human-context.md) for the optional build.

```bash
docker compose -f compose.yaml -f compose.maia.yaml up -d --build
docker compose -f compose.yaml -f compose.maia.yaml exec -T backend alembic upgrade head
```

## LAN access

Create the owner account locally first. To serve the compiled frontend on a trusted network:

```bash
docker compose -f compose.yaml -f compose.maia.yaml -f compose.lan.yaml --profile lan up -d --build lan-web
```

Open `http://<host-lan-ip>:8080` on another device. Use your host's current Wi-Fi address and allow the port on the trusted network if needed. LAN HTTP is unencrypted. Stop the service with the same Compose files and `--profile lan stop lan-web`. Omit the Maia overlay if you have not enabled it.

On iPhone, open that LAN address in Chrome, tap **Share**, then **Add to Home Screen**. Enable **Open as Web App** if shown. The home-screen app connects to the same Gambit server, so keep the laptop awake and reachable over Wi-Fi.

## Features

- Temporary board analysis with FEN/PGN loading and Stockfish lines
- Chess.com Rapid imports and PGN library
- Saved game reviews, move classifications, coaching and explored branches
- Personal game practice, opening and endgame courses, and rated general puzzles
- Resumable bot games with Maia or strength-limited Stockfish
- Profile activity, rating estimates and game results

## Syzygy endgame tablebases

Syzygy supplies precomputed win/draw/loss and distance-to-zeroing information
for supported endgames. Gambit supports the complete 3–5 piece set. The pieces
include both kings. The set uses about 1 GB of external storage.

Install or verify the tables from the backend container

```bash
docker compose exec -T backend python -m ml.endgames.download
```

When using a WSL path such as `/mnt/d/...` for the assets mount, run Compose
from that WSL distribution. Running the Windows Docker CLI with a Linux
mount path can bind an empty directory in the Docker VM instead.

The downloader verifies each file against a pinned checksum manifest and writes
to the configured assets mount. It can be rerun to verify existing files and
replace incomplete downloads. Stockfish uses the tables after installation.
Board analysis, game review and endgame courses show a tablebase result when
the position is supported. The 50-move counter can affect the result, and
castling-rights positions are excluded.

General puzzles use a locally generated, Stockfish-checked bank stored in MySQL. After migrations, generate the initial bank once with the following command. Generation can take several minutes.

```bash
docker compose exec -T backend python -m ml.puzzles.generate --count 240
docker compose exec -T backend python -m ml.puzzles.generate --advanced --count 40 --seed 2026 --max-candidates 500
# Optional longer sequences
docker compose exec -T backend python -m ml.puzzles.generate --long --count 6 --seed 2048 --max-candidates 150

Import a quality-filtered sample of up to 1,500 Lichess puzzles (compressed data is streamed directly into MySQL):

```bash
docker compose exec -T backend python -m ml.puzzles.import_lichess --limit 1500
```

Lichess publishes this export under CC0. Gambit stores source IDs, source-game links, ratings, popularity, and theme metadata with imported puzzles.

General-puzzle hints highlight only the solution piece's starting square. A clean solve earns points based on the puzzle's difficulty relative to your rating. You can undo incorrect moves and retry as often as you like. Solving after a wrong move without a hint is worth 0. Solving with a hint, solving after a wrong move following a hint, and revealing the full solution cost roughly 20%, 40%, and 60% of the clean reward respectively, with minimum penalties of 1, 2, and 3 points before rating limits.
```

These commands add new positions on each run. Use a different seed to expand the bank. Puzzle difficulty is an initial estimate. The first 10 completed general puzzles calibrate the separate puzzle rating. Game practice never changes that rating. Themes can overlap. Profile move statistics cover the owner’s moves in currently retained reviews.

Ratings are provisional estimates. Maia lines are model predictions. Game reviews retain at most 29 completed games. At 30, the oldest ten are removed together while compact statistics and solved-puzzle counts remain. Saved branches for removed games are also removed.

## Development

```bash
docker compose exec -T frontend npm run build
docker compose exec -T backend python -m pytest -q
```

Keep code in the repository and downloaded models, datasets and tablebases in the configured assets directory. See [implementation status](docs/implementation-status.md) for planned work.

## Artwork

Chess piece vectors are adapted from “Chess board with pieces set for strategy games” by Nendra Wahyu on Vecteezy (asset 85633439). Check the applicable license before redistribution.
