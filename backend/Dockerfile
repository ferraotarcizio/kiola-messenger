FROM python:3.12-slim

WORKDIR /app

# CPU-only PyTorch. The default wheel pulls about 2 GB of CUDA libraries that no server of
# this project uses. Installed first so that sentence-transformers finds it already satisfied.
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
