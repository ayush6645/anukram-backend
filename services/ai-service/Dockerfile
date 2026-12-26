# The package that Google Cloud runs. It needs no .env: Google gives the settings.
FROM python:3.13-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY get_model.py .
RUN python get_model.py
COPY src src
USER nobody
CMD exec uvicorn main:app --app-dir src --host 0.0.0.0 --port $PORT
