FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml ./
COPY etl_ynab ./etl_ynab
RUN pip install --no-cache-dir .
USER 10001
ENTRYPOINT ["python", "-m", "etl_ynab"]
CMD ["sync"]
