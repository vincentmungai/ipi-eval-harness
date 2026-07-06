FROM mcr.microsoft.com/playwright/python:v1.45.0-jammy

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY harness ./harness
COPY scenarios ./scenarios

RUN mkdir -p /app/reports && chown -R pwuser:pwuser /app
USER pwuser

CMD ["python", "-m", "harness.cli", "--agent", "mock-hardened", "--rollouts", "3", "--out", "/app/reports"]
