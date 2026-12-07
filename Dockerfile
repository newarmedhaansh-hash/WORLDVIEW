FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# The database lives on a persistent disk when WORLDVIEW_DB points at one (see render.yaml).
ENV PORT=8000
EXPOSE 8000
CMD ["python", "serve.py"]
