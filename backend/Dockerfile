FROM python:3.11-slim
WORKDIR /app
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/routers ./routers
COPY backend/services ./services
COPY backend/schemas ./schemas
COPY backend/main.py ./main.py
COPY backend/config.py ./config.py
COPY ml /ml
ENV PYTHONUNBUFFERED=1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

