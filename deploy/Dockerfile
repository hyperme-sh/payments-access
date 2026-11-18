FROM python:3.13-slim-bookworm@sha256:281d39ff02e3b389401586134ff9e6572954687822a58055ec07a60ded4e0b7f
WORKDIR /app
RUN python -m venv --without-pip /app/.venv
COPY site-packages /app/.venv/lib/python3.13/site-packages/
ARG GIT_SHA
LABEL org.opencontainers.image.revision=$GIT_SHA
ENV PATH=/app/.venv/bin:$PATH GIT_SHA=$GIT_SHA SERVICE_NAME=payments-service PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 65532:65532
CMD ["/app/.venv/bin/python", "-I", "-B", "-m", "payments_service.main"]
