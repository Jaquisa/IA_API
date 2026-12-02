FROM python:3.12-slim
WORKDIR /app
# Streamlit ejecuta rag/app.py con rag/ como carpeta base; esto permite "from rag import ...".
ENV PYTHONPATH=/app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY rag ./rag
COPY eval ./eval
