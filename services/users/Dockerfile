FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY common ./common
COPY services ./services
EXPOSE 8080
CMD ["sh", "-c", "uvicorn services.users.main:app --host 0.0.0.0 --port ${PORT}"]
