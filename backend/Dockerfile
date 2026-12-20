FROM python:3.10-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app code
COPY app/ ./app/

# Copy data files (parquet + FAISS index)
COPY data/cat_df.parquet               ./data/cat_df.parquet
COPY data/fitnext_recommended_only.parquet ./data/fitnext_recommended_only.parquet
COPY data/ebay_category_index_google/  ./data/ebay_category_index_google/

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
