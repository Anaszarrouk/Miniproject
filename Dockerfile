# SmartHealth 2026 — image multi-étapes
#   docker build -t smarthealth .                      -> image d'exécution (dernière étape = défaut)
#   docker build --target test -t smarthealth-test .   -> image qui lance les 30 tests
FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements-runtime.txt .
# Le secret 'cabundle' est optionnel (réseau avec proxy TLS d'entreprise) :
#   docker build --secret id=cabundle,src=/chemin/ca.pem .
RUN --mount=type=secret,id=cabundle,required=false \
    sh -c 'if [ -f /run/secrets/cabundle ]; then export PIP_CERT=/run/secrets/cabundle; fi; pip install -r requirements-runtime.txt'
COPY smarthealth ./smarthealth
RUN useradd --system --uid 10001 app && chown -R app /app

FROM base AS test
RUN --mount=type=secret,id=cabundle,required=false \
    sh -c 'if [ -f /run/secrets/cabundle ]; then export PIP_CERT=/run/secrets/cabundle; fi; pip install pytest httpx'
COPY tests ./tests
USER app
ENV PYTHONPYCACHEPREFIX=/tmp/pycache
CMD ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]

FROM base AS runtime
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=3 \
  CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health')" || exit 1
CMD ["uvicorn", "smarthealth.app:app", "--host", "0.0.0.0", "--port", "8000"]
