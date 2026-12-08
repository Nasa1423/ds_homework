FROM python:3.12-slim

ARG GIT_COMMIT=unknown
LABEL org.opencontainers.image.title="ds_hw2" \
      org.opencontainers.image.revision="${GIT_COMMIT}"

ENV PYTHONUNBUFFERED=1 \
    WEB_HOST=0.0.0.0 \
    WEB_PORT=38080 \
    APP_HOST=127.0.0.1 \
    APP_PORT=38081

WORKDIR /app
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY application.py webserver.py docker-entrypoint.sh /app/

# The bind address comes from WEB_HOST/WEB_PORT at run time. The defaults
# in webserver.py target local runs; in the container it listens on all
# interfaces so the Kubernetes Service can reach it.
RUN chmod +x /app/docker-entrypoint.sh \
    && mkdir -p /data

WORKDIR /data
EXPOSE 38080

CMD ["/app/docker-entrypoint.sh"]
