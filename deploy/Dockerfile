FROM python:3.15-slim-bookworm AS install
WORKDIR /app
RUN python -m venv --without-pip /app/.venv
COPY site-packages /tmp/payments-site-packages/
RUN site=$(/app/.venv/bin/python -I -c 'import sysconfig; print(sysconfig.get_path("purelib"))') \
    && cp -a /tmp/payments-site-packages/. "$site/" \
    && rm -rf /tmp/payments-site-packages
FROM python:3.15-slim-bookworm
WORKDIR /app
COPY --from=install /app/.venv /app/.venv
ARG GIT_SHA
LABEL org.opencontainers.image.revision=$GIT_SHA
ENV PATH=/app/.venv/bin:$PATH GIT_SHA=$GIT_SHA SERVICE_NAME=payments-service PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
CMD ["/app/.venv/bin/python", "-I", "-B", "-m", "payments_service.main"]
