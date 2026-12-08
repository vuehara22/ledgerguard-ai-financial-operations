FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt \
    && useradd --system --create-home ledgerguard \
    && install -d -o ledgerguard -g ledgerguard /app/data
COPY --chown=ledgerguard:ledgerguard backend backend
COPY --chown=ledgerguard:ledgerguard fixtures fixtures
USER ledgerguard
WORKDIR /app/backend
EXPOSE 8008
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8008"]
