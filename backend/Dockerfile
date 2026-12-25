FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
RUN apt-get update && apt-get install -y --no-install-recommends stockfish && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG GAMBIT_MAIA=0
RUN if [ "$GAMBIT_MAIA" = "1" ]; then \
      apt-get update && apt-get install -y --no-install-recommends git && \
      pip install --no-cache-dir torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu && \
      pip install --no-cache-dir "maia3 @ git+https://github.com/CSSLab/maia3.git@1e13597c42d4858b7cfd7cfdae01e297263364b2" && \
      rm -rf /var/lib/apt/lists/*; \
    fi
COPY backend/ .
COPY ml/ ./ml/
