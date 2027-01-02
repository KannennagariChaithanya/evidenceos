FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements-optional.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
 && pip install --no-cache-dir qdrant-client neo4j
# Sentence Transformers (torch) is heavy; enable at build time if wanted:
#   docker compose build --build-arg INSTALL_ST=1
ARG INSTALL_ST=0
RUN if [ "$INSTALL_ST" = "1" ]; then pip install --no-cache-dir \
      torch --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir sentence-transformers; fi
COPY . .
EXPOSE 8000
CMD ["uvicorn", "evidenceos.api:app", "--host", "0.0.0.0", "--port", "8000"]
