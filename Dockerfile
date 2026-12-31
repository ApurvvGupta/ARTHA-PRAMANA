FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    ARTHA_PRAMANA_ROOT=/app \
    PORT=7860

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY pyproject.toml README.md ./
COPY src ./src
COPY data ./data

RUN chmod -R a+rwX /app/data/processed

EXPOSE 7860

CMD ["sh", "-c", "uvicorn artha_pramana.api:app --host 0.0.0.0 --port ${PORT:-7860}"]
