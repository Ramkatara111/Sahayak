# ---- 1. build the React app
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web/ ./
RUN npm run build

# ---- 2. API that also serves the built app
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
COPY requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY *.py ./
COPY api ./api
COPY i18n ./i18n
COPY locales ./locales
COPY data ./data
COPY --from=web /web/dist ./web/dist
RUN useradd --create-home app && chown -R app /app
USER app
EXPOSE 8000
CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers"]
