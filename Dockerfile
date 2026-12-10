FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TAD_ROOT=/app PYDANTIC_AI_NO_BANNER=1
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src
COPY configs ./configs
RUN pip install --no-cache-dir ".[service]" && useradd --uid 10001 --no-create-home app
USER 10001
EXPOSE 8080
CMD ["uvicorn", "tad.service.app:app", "--host", "0.0.0.0", "--port", "8080"]
