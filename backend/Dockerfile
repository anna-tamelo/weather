FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY ./routers ./routers
COPY ./services ./services
COPY ./schemas ./schemas
COPY ./main.py ./main.py
COPY ./config.py ./config.py
ENV PYTHONUNBUFFERED=1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]

