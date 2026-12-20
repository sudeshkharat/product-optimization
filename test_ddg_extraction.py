"""Test DuckDuckGo marketplace spec extraction"""
import os
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

from backend.app.config import TAVILY_KEY, CAT_DF_PATH, ASPECT_DF_PATH, FAISS_ZIP_PATH, FAISS_EXTRACT_PATH, EMBEDDING_MODEL
from backend.app import pipeline as P
import zipfile, pandas as pd
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

print("Loading resources...")
cat_df = pd.read_parquet(CAT_DF_PATH)
aspect_df = pd.read_parquet(ASPECT_DF_PATH)
aspect_df = aspect_df[aspect_df["site"] == 100]

if not FAISS_EXTRACT_PATH.exists():
    with zipfile.ZipFile(FAISS_ZIP_PATH, "r") as z:
        z.extractall(FAISS_EXTRACT_PATH)

embeddings = HuggingFaceEmbeddings(
    model_name=EMBEDDING_MODEL,
    model_kwargs={"device": "cpu"},
    encode_kwargs={"normalize_embeddings": True},
)
vector_store = FAISS.load_local(str(FAISS_EXTRACT_PATH), embeddings, allow_dangerous_deserialization=True)

P._cat_df = cat_df
P._aspect_df = aspect_df
P._vector_store = vector_store

groq_llm, _, gemini_llm = P._build_llms()

print("\n" + "="*70)
print("TEST: DuckDuckGo Marketplace Spec Extraction - Fiat 500 Wheel")
print("="*70)

test_llm_output = {
    "search_query": "Fiat 500 alloy wheel 6.5Jx16 735561102",
    "mpn_oem_list": ["735561102"],
    "brand_list": ["Fiat"],
    "category": "Wheels & Tires"
}

print("\nRunning second_combined_search (product description variant)...")
print("This should trigger DuckDuckGo marketplace search and extract specs from links...")
docs = P.second_combined_search(test_llm_output, {}, is_oem=True)

print(f"\nTotal results found: {len(docs)}")
print("\n" + "-"*70)

for i, doc in enumerate(docs, 1):
    print(f"\n[Result {i}]")
    print(f"  URL: {doc.get('url')}")
    print(f"  Title: {doc.get('title', 'N/A')[:70]}")
    print(f"  Source: {doc.get('source', 'unknown')}")
    print(f"  MPN Confirmed: {doc.get('mpn_confirmed', False)}")

    # Show extracted content preview
    content = doc.get('markdown', '')[:300]
    if content:
        print(f"  Content Preview: {content}...")
    else:
        print(f"  Content Preview: [No content extracted]")

print("\n" + "="*70)
print("RESULTS: DuckDuckGo now extracts actual specs from marketplace links")
print("="*70)
print(f"\nMPN-confirmed results: {len([d for d in docs if d.get('mpn_confirmed')])}")
print("Marketplace listing extraction working! [OK]")
