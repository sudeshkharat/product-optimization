import os
from pathlib import Path
from dotenv import load_dotenv

# Tell HuggingFace transformers to use PyTorch only — prevents tf_keras import error
os.environ.setdefault("TRANSFORMERS_NO_ADVISORY_WARNINGS", "1")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
# Disable TF backend in transformers (uses PyTorch instead)
os.environ.setdefault("USE_TF", "0")

BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"

load_dotenv(BASE_DIR / ".env")

# ── Redirect HuggingFace cache to E drive (avoids filling C drive) ────────────
# Set HF_HOME=E:/.cache/huggingface in your .env file
_hf_home = os.getenv("HF_HOME")
if _hf_home:
    os.environ["HF_HOME"]             = _hf_home
    os.environ["TRANSFORMERS_CACHE"]  = _hf_home
    os.environ["HF_DATASETS_CACHE"]   = _hf_home
    Path(_hf_home).mkdir(parents=True, exist_ok=True)

SERPAPI_KEY   = os.getenv("SERPAPI_API_KEY")
GROQ_KEY      = os.getenv("GROQ_API_KEY")
SAMBANOVA_KEY = os.getenv("SAMBANOVA_API_KEY")
GOOGLE_KEY    = os.getenv("GOOGLE_API_KEY")
TAVILY_KEY    = os.getenv("TAVILY_API_KEY")
JWT_SECRET      = os.getenv("JWT_SECRET", "change-me-before-deploying")

# ── Admin account (created automatically on first startup) ────────────────────
ADMIN_EMAIL    = os.getenv("ADMIN_EMAIL",    "sudeshkharat26@gmail.com")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "")

CAT_DF_PATH        = DATA_DIR / "cat_df.parquet"
ASPECT_DF_PATH     = DATA_DIR / "fitnext_recommended_only.parquet"
FAISS_ZIP_PATH     = DATA_DIR / "ebay_category_index.zip"
FAISS_EXTRACT_PATH = DATA_DIR / "ebay_category_index_small"
EMBEDDING_MODEL    = "BAAI/bge-small-en-v1.5"   # 130 MB, downloads to E drive via HF_HOME

# ── Knowledge base files (used by chatbot RAG) ────────────────────────────────
KB_ROOT          = BASE_DIR.parent          # E:/prouct optimization/
KB_GUIDE_PDF     = KB_ROOT / "Final_Cleaned_Guide.pdf"
KB_EBAY_TXT      = KB_ROOT / "ebay_knowledge_base (2).txt"
KB_FAISS_CACHE   = DATA_DIR / "kb_faiss_cache"   # persisted KB index — skip rebuild on restart
