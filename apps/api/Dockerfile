FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
# IndicTransToolkit has no Linux ARM wheel, so it compiles from source.
RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch>=2.6,<2.9" "torchaudio>=2.6,<2.9" \
    && pip install --no-cache-dir -r requirements.txt
COPY app.py download_models.py ./
ENV HF_HOME=/models
EXPOSE 8000
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8000"]
