# Backend (Flask, Python 3.12)
ARG PYTHON_VERSION=3.12
FROM python:${PYTHON_VERSION}-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# gunicorn no lugar do "flask run", que é só para desenvolvimento
COPY requirements.txt .
RUN pip install -r requirements.txt gunicorn==23.0.0

COPY run.py ./
COPY guess/ guess/
COPY repository/ repository/
COPY docker/backend-healthcheck.py /opt/healthcheck.py

RUN useradd --system --uid 10001 --no-create-home app
USER app

EXPOSE 5000

HEALTHCHECK --interval=10s --timeout=8s --start-period=20s --retries=3 \
    CMD ["python", "/opt/healthcheck.py"]

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "1", "--threads", "4", \
     "--access-logfile", "-", "run:app"]
