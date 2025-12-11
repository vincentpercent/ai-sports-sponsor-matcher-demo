FROM python:3.11-slim

ENV PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential curl libxml2-dev libxslt1-dev libjpeg62-turbo-dev zlib1g-dev \
    libffi-dev libssl-dev libmagic1 poppler-utils \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# контекст сборки = ./backend, поэтому тут просто requirements.txt
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

# и тут — просто app/
COPY app /app/app

EXPOSE 8080
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
