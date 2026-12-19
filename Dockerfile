# Release build: shared service performers, Russian grid localization and private client/order tags (migration 0043).
FROM node:22-bookworm-slim AS device-data
ARG SC_WITH_DEVICE_LIBRARY=1
RUN mkdir -p /device-data && if [ "$SC_WITH_DEVICE_LIBRARY" = 1 ]; then \
    cd /tmp && npm pack --ignore-scripts --fetch-retries=1 --fetch-timeout=30000 @devicefarmer/stf-device-db@2.0.2 && \
    tar -xzf devicefarmer-stf-device-db-2.0.2.tgz -C /device-data --strip-components=2 package/dist/devices.json package/dist/LICENSE && \
    tar -xzf devicefarmer-stf-device-db-2.0.2.tgz -C /device-data --strip-components=1 package/NOTICE; fi

FROM python:3.13-slim-trixie AS tech-data
ARG SC_WITH_DEVICE_LIBRARY=1
COPY app/device_techapi.py /build/device_techapi.py
RUN mkdir -p /tech-data && if [ "$SC_WITH_DEVICE_LIBRARY" = 1 ]; then python /build/device_techapi.py /tech-data; fi

FROM node:22-bookworm-slim AS ui-build
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
COPY app/static/staff-guide.md /app/static/staff-guide.md
RUN npm run build

FROM python:3.13-slim-trixie
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
ARG SC_WITH_OCR=1
ARG SC_WITH_DEVICE_LIBRARY=1
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client-17 && if [ "$SC_WITH_OCR" = 1 ]; then apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng tesseract-ocr-rus fonts-dejavu-core; fi && if [ "$SC_WITH_DEVICE_LIBRARY" = 1 ]; then apt-get install -y --no-install-recommends foomatic-db; fi && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && if [ "$SC_WITH_OCR" = 1 ]; then pip install --no-cache-dir --only-binary=:all: zxing-cpp==3.0.0; fi && useradd --create-home --uid 10001 appuser
COPY app app
COPY --from=device-data /device-data /opt/sc-device-data
COPY --from=tech-data /tech-data /opt/sc-device-data
COPY --from=ui-build /frontend/dist app/ui
COPY migrations migrations
COPY alembic.ini .
RUN python -m compileall -q app migrations && python -c "from app.main import app; from app.public_site import app as customer_app"
RUN mkdir -p /app/backups && chown appuser:appuser /app/backups && chmod 700 /app/backups
USER appuser
EXPOSE 9232
CMD ["sh","-c","alembic upgrade head && python -m app.bootstrap && python -m app.site_role && exec uvicorn app.main:app --host 0.0.0.0 --port 9232 --no-proxy-headers"]
