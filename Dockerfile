FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN groupadd --system gringotes && useradd --system --gid gringotes --home-dir /app gringotes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN mkdir -p /app/data /app/backups && chown -R gringotes:gringotes /app
USER gringotes
CMD ["python", "bot.py"]
