FROM python:3.12-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY . .

# Create volume mount point for SQLite database
VOLUME ["/app/data"]

ENV DATABASE_URL=/app/data/prayer_bot.db

CMD ["python", "bot.py"]
