FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/app
COPY requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-ops.txt && useradd -u 10001 -M twin
COPY *.py schema.sql ./
COPY migrations ./migrations
COPY web ./web
RUN install -d -m 0700 -o 10001 /var/lib/twin
USER 10001
EXPOSE 8000
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8000","--no-access-log"]
