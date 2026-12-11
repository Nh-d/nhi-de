FROM debian:bookworm-slim

ARG PYTHON_VERSION=3.14t

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    PATH="/app/envs/bin:${PATH}"

WORKDIR /app

# System dependencies for scientific C extensions
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv and download Free-Threaded (no-GIL) Python 3.14t
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
RUN uv python install ${PYTHON_VERSION} && \
    uv venv /app/envs --python ${PYTHON_VERSION}

COPY pyproject.toml requirements.txt ./
RUN uv pip install --python /app/envs/bin/python -r requirements.txt

COPY . .

RUN mkdir -p /app/artifacts/models /app/uploads

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
