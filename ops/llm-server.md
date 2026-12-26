# Shared llama.cpp server override

This optional Compose override targets an existing `llm-server` service. It uses a 24,576-token context, four slots, Flash Attention and unified KV storage. The model path is inside the server container. Set `GAMBIT_LLM_MODEL_PATH` and `GAMBIT_LLM_MODEL_ALIAS` to match your model and backend configuration if needed.

From WSL, set `ML_ENV_DIR` to the directory containing the shared Compose file and `GAMBIT_DIR` to the Gambit checkout:

```bash
docker compose -p ml_env --project-directory "$ML_ENV_DIR" -f "$ML_ENV_DIR/compose.yaml" -f "$GAMBIT_DIR/ops/llm-server.override.yaml" up -d --no-deps --force-recreate llm-server
```

To restore the shared service's original configuration:

```bash
docker compose -p ml_env --project-directory "$ML_ENV_DIR" -f "$ML_ENV_DIR/compose.yaml" up -d --no-deps --force-recreate llm-server
```

Restarting interrupts requests. Check GPU memory and service health after deployment. The 24K trial improved the measured four-request workload, but throughput varies with GPU power and other workloads. Larger context alone does not make decoding faster.
