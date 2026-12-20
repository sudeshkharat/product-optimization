"""
Run ONCE to build the FAISS index using bge-small-en-v1.5 (130 MB).
Downloads to E drive — no C drive space needed.

Usage:  python rebuild_index.py
"""
import os
import sys

# ── Must be set BEFORE any HuggingFace import ────────────────────────────────
os.environ["HF_HOME"]            = r"E:\.cache\huggingface"
os.environ["TRANSFORMERS_CACHE"] = r"E:\.cache\huggingface"
os.environ["HF_DATASETS_CACHE"]  = r"E:\.cache\huggingface"

from pathlib import Path
Path(r"E:\.cache\huggingface").mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(Path(__file__).parent))

import pandas as pd
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings

DATA_DIR       = Path("data")
CAT_DF_PATH    = DATA_DIR / "cat_df.parquet"
NEW_INDEX_PATH = DATA_DIR / "ebay_category_index_small"

print("Loading categories from cat_df.parquet ...")
cat_df     = pd.read_parquet(CAT_DF_PATH)
categories = cat_df["Final Category"].dropna().unique().tolist()
print(f"  {len(categories)} unique categories found")

print("Loading bge-small-en-v1.5 (~130 MB) → downloading to E drive ...")
embeddings = HuggingFaceEmbeddings(
    model_name="BAAI/bge-small-en-v1.5",
    model_kwargs={"device": "cpu"},
    encode_kwargs={"normalize_embeddings": True},
)

print("Building FAISS index ...")
vector_store = FAISS.from_texts(categories, embeddings)

NEW_INDEX_PATH.mkdir(parents=True, exist_ok=True)
vector_store.save_local(str(NEW_INDEX_PATH))
print(f"\nDone! Index saved to: {NEW_INDEX_PATH}")
print("Now run: uvicorn app.main:app --reload --port 8000")
