FROM node:24-bookworm-slim AS node
FROM python:3.14-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CRED_DATABASE=/data/cases.sqlite
WORKDIR /app
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
COPY requirements.txt .
RUN node /usr/local/lib/node_modules/npm/bin/npm-cli.js install --global @openai/codex \
    && python -m pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 credresolve \
    && mkdir /data /home/credresolve/.codex \
    && chown credresolve /data /home/credresolve/.codex
COPY credresolve/ credresolve/
COPY scripts/ scripts/
USER credresolve
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/auth/status', timeout=3)"]
CMD ["python","-m","uvicorn","credresolve.backend:create_app","--factory","--host","0.0.0.0","--port","8000","--no-proxy-headers"]
