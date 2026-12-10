FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev

COPY app ./app

EXPOSE 3000

CMD ["uv", "run", "--no-sync", "uvicorn", "app.infrastructure.fastapi.main:app", "--host", "0.0.0.0", "--port", "3000"]
