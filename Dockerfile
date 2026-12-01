FROM python:3.12-slim

WORKDIR /app

# Install uv for fast dependency installation
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

# Copy dependency files first for layer caching
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Copy application source and sample files
COPY src/ ./src/
COPY sample_files/ ./sample_files/

# Default remote deployment environment
ENV MCP_TRANSPORT=streamable-http \
    HOST=0.0.0.0 \
    PORT=8000 \
    ALLOWED_ROOTS=/app/sample_files \
    MAX_FILE_SIZE_MB=0 \
    MAX_SEARCH_RESULTS=100000 \
    ENABLE_HIDDEN_FILES=false \
    LOG_LEVEL=INFO

EXPOSE 8000

CMD ["uv", "run", "--no-dev", "python", "-m", "file_reader.server"]
