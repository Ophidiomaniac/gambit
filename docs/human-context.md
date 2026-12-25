# Coaching and human lines

Game review starts with the played line and Stockfish's alternative. Continue through the coach steps for up to three high-rated Maia lines at 2600 and one line at your current Gambit rating. If no Gambit rating exists, the latest imported Chess.com rating or 1200 is used. These are model predictions, not actual master games. Ratings are bounded to 600–2600 for this integration.

Explorations request a fresh explanation and Stockfish continuations for the move just played. Save line stores the available comments and legal continuations with the variation. Returning to the game discards unsaved exploration.

## Enable Maia

From Windows PowerShell, run `./scripts/download-maia.ps1`. The checkpoint is stored in `D:\GambitDB\Models\Maia3`. Use `-Assets` if your assets directory differs and point `GAMBIT_ASSETS_DIR` at the same directory in WSL.

From the project directory in WSL, run

```bash
docker compose -f compose.yaml -f compose.maia.yaml build backend
docker compose -f compose.yaml -f compose.maia.yaml run --rm backend alembic upgrade head
docker compose -f compose.yaml -f compose.maia.yaml up -d
```

The optional image includes CPU PyTorch and Maia. Stockfish remains the objective analysis engine. Maia starts on demand. The [Maia-3 code](https://github.com/CSSLab/maia3) is AGPL-3.0, and its terms should be reviewed before distribution or network deployment. The [5M checkpoint](https://huggingface.co/UofTCSSLab/Maia3-5M) stays outside the repository.
