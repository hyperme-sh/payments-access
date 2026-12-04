FROM python:3.15-slim-bookworm
WORKDIR /app
RUN python -m venv --without-pip /app/.venv
COPY site-packages /app/.venv/lib/python3.13/site-packages/
ARG GIT_SHA
LABEL org.opencontainers.image.revision=$GIT_SHA
ENV PATH=/app/.venv/bin:$PATH GIT_SHA=$GIT_SHA SERVICE_NAME=payments-service PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
CMD ["/app/.venv/bin/python", "-I", "-B", "-m", "payments_service.main"]
