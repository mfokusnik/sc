FROM node:22-bookworm-slim AS ui-build
WORKDIR /frontend
COPY frontend/package*.json ./
# Registry access is required at build time only. Use npm ci once a lockfile exists.
RUN if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi
COPY frontend/ .
COPY app/static/staff-guide.md /app/static/staff-guide.md
RUN npm run build

FROM python:3.13-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
ARG SC_WITH_OCR=1
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client-17 && if [ "$SC_WITH_OCR" = 1 ]; then apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-rus fonts-dejavu-core; fi && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && if [ "$SC_WITH_OCR" = 1 ]; then pip install --no-cache-dir --only-binary=:all: zxing-cpp==3.0.0; fi && useradd --create-home --uid 10001 appuser
COPY app app
COPY --from=ui-build /frontend/dist app/ui
COPY migrations migrations
COPY alembic.ini .
USER appuser
EXPOSE 9232
CMD ["sh","-c","alembic upgrade head && python -m app.bootstrap && exec uvicorn app.main:app --host 0.0.0.0 --port 9232 --no-proxy-headers"]
