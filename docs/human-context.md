# Coaching and human lines

Game review starts with the played line and Stockfish's alternative. Continue through the coach steps for up to three high-rated Maia lines at 2600 and one line at your current Gambit rating. If no Gambit rating exists, the latest imported Chess.com rating or 1200 is used. These are model predictions, not actual master games. Ratings are bounded to 600–2600 for this integration.

Explorations request a fresh explanation and Stockfish continuations for the move just played. Save line stores the available comments and legal continuations with the variation. Returning to the game discards unsaved exploration.

## Enable Maia

On Windows, run `./scripts/download-maia.ps1 -Assets "<host-assets-directory>"` in PowerShell. The checkpoint is stored under `Models/Maia3` within that directory. Set `GAMBIT_ASSETS_DIR` in `.env` to the same directory as seen by Docker Compose.

For another operating system, obtain the [5M checkpoint](https://huggingface.co/UofTCSSLab/Maia3-5M) and place it at `Models/Maia3/maia3-5m.pt` under the assets directory.

From the project directory, run

```bash
docker compose -f compose.yaml -f compose.maia.yaml build backend
docker compose -f compose.yaml -f compose.maia.yaml run --rm backend alembic upgrade head
docker compose -f compose.yaml -f compose.maia.yaml up -d
```

Include `-f compose.mysql.yaml` only if starting a separate standalone database. The optional image includes CPU PyTorch and Maia. Stockfish remains the objective analysis engine. Maia starts on demand. The [Maia-3 code](https://github.com/CSSLab/maia3) is AGPL-3.0. Review its terms before distribution or network deployment.
