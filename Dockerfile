FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY frontend frontend
COPY docs docs
ENV RESTAURANT_DB=/data/restaurant.sqlite3
VOLUME ["/data"]
EXPOSE 8000
CMD ["python", "-m", "backend.server", "--host", "0.0.0.0"]
