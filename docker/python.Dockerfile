# Runner image for Python submissions.
# Build from the repo root:
#   docker build -f docker/python.Dockerfile -t mocklc-runner-python:3.12 .
FROM python:3.12-slim

# Remove tooling user code has no business using at runtime.
RUN pip uninstall -y pip setuptools wheel 2>/dev/null || true \
 && rm -rf /root/.cache /usr/local/lib/python3.12/ensurepip \
 && groupadd --gid 10001 runner \
 && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin runner \
 && mkdir /sandbox

COPY backend/app/sandbox/languages/python/harness.py /sandbox/harness.py
RUN chmod 0444 /sandbox/harness.py && chmod 0555 /sandbox

USER 10001:10001
WORKDIR /tmp
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENTRYPOINT []
CMD ["python", "-I", "/sandbox/harness.py"]
