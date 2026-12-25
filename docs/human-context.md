# Human-level context

Stockfish remains the source of objective analysis. Maia-3 suggests human-like moves for the side-to-move and opponent ratings. These ratings are model inputs and do not directly translate Chess.com ratings. Suggestions are not Stockfish evaluations or move probabilities.

## Enable Maia

From Windows PowerShell, run `./scripts/download-maia.ps1`. The checkpoint is saved to `D:\\GambitDB\\Models\\Maia3`. If your assets mount differs, pass `-Assets` and ensure `GAMBIT_ASSETS_DIR` points to the same directory from WSL.

From the project directory in WSL, run

```bash
docker compose -f compose.yaml -f compose.maia.yaml up -d --build backend
```

The optional image includes CPU PyTorch and Maia. The standard image remains lightweight. In Game review, select a move and use Human context to compare suggestions. The engine starts on the first request. The checkpoint is never copied into the repository.

## Master examples

Find master examples queries the Lichess Masters opening explorer for the selected position through move 20. It sends only the FEN to Lichess on request and returns move counts and links to games. If authentication is required, set `LICHESS_EXPLORER_TOKEN` in the local, ignored environment file and use the overlay. Requests are serialized and cached in memory. Rate limits are respected.

## Sources and licensing

- [Maia-3](https://github.com/CSSLab/maia3) is AGPL-3.0. Review its terms before distributing or offering a network service.
- [Maia-3 5M checkpoint](https://huggingface.co/UofTCSSLab/Maia3-5M) is the initial CPU-oriented model.
- [Lichess API](https://lichess-org.github.io/api/) documents request limits and authentication.

The optional integration requires a container rebuild and a downloaded checkpoint. Verify the status and a sample position after setup.
