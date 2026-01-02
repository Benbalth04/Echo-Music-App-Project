FROM python:3.11
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt leaderboard_schedule.py prompt_schedule.py scheduler_service.py ./
RUN pip install --upgrade pip && pip install -r requirements.txt

CMD ["python", "scheduler_service.py"]

