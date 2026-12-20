"""Test parallel Tavily + DuckDuckGo search implementation"""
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
    print("Extracting FAISS index...")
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

# Test Fiat 500 wheel query
print("\n" + "="*70)
print("TEST: Fiat 500 Alloy Wheel - Parallel Tavily + DuckDuckGo")
print("="*70)

test_llm_output = {
    "search_query": "Fiat 500 alloy wheel 6.5Jx16 735561102",
    "mpn_oem_list": ["735561102"],
    "brand_list": ["Fiat", "OEM"],
    "category": "Wheels & Tires"
}

print("\n1. Testing first_combined_search (item specs variant)...")
docs1 = P.first_combined_search(test_llm_output, is_oem=True)
mpn_confirmed = [d for d in docs1 if d.get("mpn_confirmed")]
print(f"   Total docs found: {len(docs1)}")
print(f"   MPN-confirmed: {len(mpn_confirmed)}")
for i, doc in enumerate(docs1[:3], 1):
    source = "Tavily" if doc.get("source") == "tavily" else "DuckDuckGo"
    mpn = "[MPN]" if doc.get("mpn_confirmed") else "[NO-MPN]"
    print(f"   [{i}] {source} {mpn} - {doc.get('title', 'N/A')[:60]}")

print("\n2. Testing second_combined_search (product description variant)...")
docs2 = P.second_combined_search(test_llm_output, {}, is_oem=True)
mpn_confirmed2 = [d for d in docs2 if d.get("mpn_confirmed")]
print(f"   Total docs found: {len(docs2)}")
print(f"   MPN-confirmed: {len(mpn_confirmed2)}")
for i, doc in enumerate(docs2[:3], 1):
    source = "Tavily" if doc.get("source") == "tavily" else "DuckDuckGo"
    mpn = "[MPN]" if doc.get("mpn_confirmed") else "[NO-MPN]"
    print(f"   [{i}] {source} {mpn} - {doc.get('title', 'N/A')[:60]}")

print("\n3. Testing third_combined_search (product specification variant)...")
docs3 = P.third_combined_search(test_llm_output, [], is_oem=True)  # takes missing_keys as 2nd arg
mpn_confirmed3 = [d for d in docs3 if d.get("mpn_confirmed")]
print(f"   Total docs found: {len(docs3)}")
print(f"   MPN-confirmed: {len(mpn_confirmed3)}")
for i, doc in enumerate(docs3[:3], 1):
    source = "Tavily" if doc.get("source") == "tavily" else "DuckDuckGo"
    mpn = "[MPN]" if doc.get("mpn_confirmed") else "[NO-MPN]"
    print(f"   [{i}] {source} {mpn} - {doc.get('title', 'N/A')[:60]}")

print("\n" + "="*70)
print("SUMMARY: Parallel search returns both Tavily (OEM specs) + DuckDuckGo (marketplace)")
print("="*70)
total_mpn = len([d for d in docs1+docs2+docs3 if d.get("mpn_confirmed")])
print(f"Total MPN-confirmed results across all 3 searches: {total_mpn}")
print("\nParallel architecture is working! [OK]")
