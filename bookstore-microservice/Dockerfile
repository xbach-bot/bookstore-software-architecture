# File: Dockerfile
FROM python:3.9-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app

# Cài thư viện từ requirements.txt
COPY requirements.txt /requirements.txt
RUN pip install --no-cache-dir -r /requirements.txt

# Code sẽ được mount qua volume trong docker-compose
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
