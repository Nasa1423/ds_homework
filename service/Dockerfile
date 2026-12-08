FROM python:3.12-slim

ARG GIT_COMMIT=unknown
LABEL org.opencontainers.image.title="ds_hw2" \
      org.opencontainers.image.revision="${GIT_COMMIT}"

ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY application.py webserver.py docker-entrypoint.sh /app/

# The upstream web server binds to loopback; in Kubernetes it must listen
# on all interfaces so the Service can reach it.
RUN sed -i 's/("127.0.0.1", 38080)/("0.0.0.0", 38080)/' /app/webserver.py \
    && chmod +x /app/docker-entrypoint.sh \
    && mkdir -p /data

WORKDIR /data
EXPOSE 38080

CMD ["/app/docker-entrypoint.sh"]
