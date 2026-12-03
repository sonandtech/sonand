# Imagem única de produção: API FastAPI servindo também o frontend compilado.
# Funciona igual em Cloud Run (GCP), App Runner / ECS Fargate (AWS) ou qualquer host de containers.

FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS api
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    APP_ENV=production DEV_LOGIN=false STATIC_DIR=/app/static PORT=8000
WORKDIR /app
COPY backend/pyproject.toml ./
RUN pip install --no-cache-dir uv && uv pip install --system --no-cache -r pyproject.toml \
 && useradd --system --uid 10001 sonand
COPY backend/ ./
COPY --from=web /web/dist ./static
USER sonand
EXPOSE 8000
# Migrations são um passo separado do deploy (job/task):
#   alembic upgrade head   (com MIGRATIONS_DATABASE_URL apontando para o papel dono)
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*'"]
