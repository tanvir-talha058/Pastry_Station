FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /bin/uv
ENV PYTHONUNBUFFERED=1 UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PATH="/app/.venv/bin:$PATH" \
    DJANGO_SETTINGS_MODULE=config.settings.prod
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
# Only for building. The real values come from deploy/.env when it runs.
RUN export SECRET_KEY=build DATABASE_URL=postgres://x/x CACHE_URL=locmemcache:// \
    && python manage.py tailwind build && python manage.py collectstatic --noinput
RUN useradd --uid 1000 shop && mkdir -p media run && chown shop media run
USER shop
EXPOSE 8000
CMD ["gunicorn", "config.wsgi", "--bind=0.0.0.0:8000", "--workers=3", "--timeout=60"]
