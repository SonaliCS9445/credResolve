FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CRED_DATABASE=/data/cases.sqlite
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home --uid 10001 credresolve \
    && mkdir /data && chown credresolve /data
COPY *.py ./
COPY web/ web/
USER credresolve
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/auth/status', timeout=3)"]
CMD ["python","-m","uvicorn","backend:create_app","--factory","--host","0.0.0.0","--port","8000","--no-proxy-headers"]
