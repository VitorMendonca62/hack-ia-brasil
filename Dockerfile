FROM ghcr.io/astral-sh/uv:0.13.10 AS uv
FROM python:3.12-slim

ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy PYTHONDONTWRITEBYTECODE=1
WORKDIR /app/backend

COPY --from=uv /uv /usr/local/bin/uv
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache

COPY backend/app ./app
COPY backend/prompts ./prompts
COPY backend/start.sh ./start.sh
COPY data/enfermeiros.json /app/data/enfermeiros.json
COPY data/pacientes/*.json /app/pacientes-iniciais/

CMD ["sh", "./start.sh"]
