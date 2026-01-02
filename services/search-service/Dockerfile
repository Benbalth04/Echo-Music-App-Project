FROM python:3.11
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt search_service.py ./
RUN pip install --upgrade pip && pip install -r requirements.txt

EXPOSE 5003
CMD ["uvicorn", "search_service:app", "--host", "0.0.0.0", "--port", "5003", "--reload"]
