# linux/amd64 image for Scaleway Serverless Containers (I0). Build from tools/bench_server/sse_stub:
#   docker build --platform linux/amd64 -t sse-stub .
FROM --platform=linux/amd64 python:3.13-slim
ENV PYTHONUNBUFFERED=1 PORT=8080
RUN pip install --no-cache-dir "starlette>=1.7,<2" "uvicorn>=0.53,<0.54"
WORKDIR /srv
COPY app.py .
EXPOSE 8080
USER nobody
CMD ["python", "app.py"]
