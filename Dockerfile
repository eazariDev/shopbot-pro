FROM python:3.12-slim
WORKDIR /app
COPY . .
ENV DATABASE_PATH=/data/shop.db
RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 8080
# Core is stdlib-only; no pip install needed.
CMD ["python", "-m", "app.main", "polling"]
