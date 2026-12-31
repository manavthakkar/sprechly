FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.7 /uv /usr/local/bin/uv

# Local voice and translation tools installed from Settings use OpenMP.
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home sprechly \
    && install -d -o sprechly -g sprechly /data

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project --no-dev --no-cache
COPY sprechly/ sprechly/
COPY static/ static/
COPY assets/ assets/
COPY LICENSE index.html server.py ./

USER sprechly
ENV SPRECHLY_DATA_DIR=/data PYTHONUNBUFFERED=1
EXPOSE 8000
CMD [".venv/bin/python", "server.py", "--host", "0.0.0.0", "--no-browser"]
