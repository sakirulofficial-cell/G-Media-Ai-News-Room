# G Media AI Newsroom — dashboard + worker image
FROM python:3.12-slim

# libraqm/fribidi/harfbuzz: correct Bengali text shaping in posters
RUN apt-get update \
    && apt-get install -y --no-install-recommends libraqm0 libfribidi0 libharfbuzz0b libfreetype6 curl \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/app/data

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN useradd --create-home --uid 1000 newsroom && mkdir -p /app/data && chown -R newsroom:newsroom /app/data
USER newsroom

EXPOSE 8501
HEALTHCHECK --interval=60s --timeout=5s CMD curl -fs http://localhost:8501/_stcore/health || exit 1
CMD ["streamlit", "run", "app/main.py", "--server.port=8501", "--server.address=0.0.0.0"]
