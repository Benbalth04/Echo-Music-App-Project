FROM python:3.11
WORKDIR /app

# Installing system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt firebaseServiceAccountKey.json auth_service.py ./
RUN pip install --upgrade pip && pip install -r requirements.txt

EXPOSE 5000
CMD ["uvicorn", "auth_service:app", "--host", "0.0.0.0", "--port", "5000", "--reload"]
