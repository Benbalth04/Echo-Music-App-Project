FROM python:3.11
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt broadcast_service.py ./
RUN pip install --upgrade pip && pip install -r requirements.txt

EXPOSE 5005
CMD ["uvicorn", "broadcast_service:app", "--host", "0.0.0.0", "--port", "5005"]

