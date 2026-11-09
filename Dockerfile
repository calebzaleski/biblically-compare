# syntax=docker/dockerfile:1
FROM python:3.15-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Runs on every build. Coolify passes env vars marked "Available at buildtime" as build args.
ARG ESV_KEY
ARG API_KEY
RUN python -m pytest

ENV DATA_DIR=/app/data
ENV PORT=8005
EXPOSE 8005

CMD ["fastapi", "run", "app/main.py", "--host", "0.0.0.0", "--port", "8005"]