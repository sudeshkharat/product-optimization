"""
Full eBay optimization pipeline — extracted from notebook.
All heavy resources (FAISS, parquet) are loaded once via startup_resources().
"""

import os
import re
import json
import copy
import html
import zipfile
from collections import Counter
from typing import Callable, Optional

import pandas as pd
from serpapi import GoogleSearch
from tavily import TavilyClient
from langchain_groq import ChatGroq
from langchain_sambanova import ChatSambaNova
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_community.tools import DuckDuckGoSearchResults

from .config import (
    SERPAPI_KEY, GROQ_KEY, SAMBANOVA_KEY, GOOGLE_KEY, TAVILY_KEY,
    CAT_DF_PATH, ASPECT_DF_PATH, FAISS_ZIP_PATH, FAISS_EXTRACT_PATH,
    EMBEDDING_MODEL,
)

# ── Shared resources loaded at startup ────────────────────────────────────────
_cat_df: Optional[pd.DataFrame] = None
_aspect_df: Optional[pd.DataFrame] = None
_vector_store = None  # FAISS instance, typed lazily to avoid heavy import at module level


def startup_resources():
    """Load parquet files and FAISS index once at app startup."""
    global _cat_df, _aspect_df, _vector_store

    # Heavy ML imports deferred here — HuggingFace triggers TensorFlow (~30s load)
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_community.vectorstores import FAISS
    from .knowledge_base import init_knowledge_base

    _cat_df    = pd.read_parquet(CAT_DF_PATH)
    _aspect_df = pd.read_parquet(ASPECT_DF_PATH)

    if not FAISS_EXTRACT_PATH.exists():
        with zipfile.ZipFile(FAISS_ZIP_PATH, "r") as z:
            z.extractall(FAISS_EXTRACT_PATH)

    embeddings = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
    _vector_store = FAISS.load_local(
        str(FAISS_EXTRACT_PATH),
        embeddings,
        allow_dangerous_deserialization=True,
    )

    # Build chatbot knowledge base (PDF guide + eBay knowledge TXT)
    init_knowledge_base(embeddings)


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 1 — eBay data extraction via SerpApi
# ══════════════════════════════════════════════════════════════════════════════

def get_ebay_product_details(link: str) -> dict:
    # Handle both /itm/123456 and /itm/Product-Name/123456 URL formats
    match = re.search(r"/(?:itm|p)/(?:[^/?#]+/)?(\d{6,})", link)
    if not match:
        raise ValueError("Could not extract product ID from the link.")
    params = {
        "engine": "ebay_product",
        "product_id": match.group(1),
        "ebay_domain": "ebay.com",
        "api_key": SERPAPI_KEY,
    }
    data = GoogleSearch(params).get_dict()

    # Sometimes SerpApi returns a listing without item specifics.
    # Try one more time with fresh data (not from the SerpApi cache).
    if not data.get("product_results", {}).get("specifications"):
        params["no_cache"] = "true"
        fresh = GoogleSearch(params).get_dict()
        if fresh.get("product_results", {}).get("specifications"):
            data = fresh
    return data


# Prefixes sellers paste before a part number in free-text fields.
# Longer phrases must come before single words to prevent partial matches.
_PART_PREFIX_RE = re.compile(
    r"^(?:new\s+original|new\s+genuine|genuine\s+oem|new\s+oem|oem\s+replacement"
    r"|new\s+aftermarket|brand\s+new|factory\s+oem|factory\s+original"
    r"|new|original|genuine|oem|aftermarket|replacement|used|refurbished"
    r"|fits?\s+for|fits?|for)\s+",
    re.IGNORECASE,
)

# Keys (normalised, colon-stripped) that are part-number fields
_PN_KEYS = {
    "manufacturer part number", "part number", "mpn",
    "oe/oem part number", "oem part number", "oe part number",
    "other part number", "reference oe/oem number",
    "interchange part number", "alternate part number",
    "cross reference number", "fitment part number",
}


_GARBAGE_PLACEHOLDER_RE = re.compile(
    r"^(n/?a|see\s+desc(?:ription)?|please\s+check|not\s+specified|not\s+applicable"
    r"|unknown|universal|tbd|varies|various|multiple|oem|see\s+listing"
    r"|---+|none|to\s+be\s+determined|contact\s+us|as\s+listed)\s*$",
    re.IGNORECASE,
)

# Trigger terms for fields that should hold a single value but contain multiple
_MULTI_VALUE_SPLIT_RE = re.compile(r"\s*/\s*|\s*\\\s*|\s*\|\s*")

# Known non-English words that signal a seller typed in a foreign language
_FOREIGN_WORD_RE = re.compile(
    r"\b(anteriore|posteriore|sinistro|destro|alluminio|acciaio"   # Italian
    r"|vordere|hintere|links|rechts|aluminium|stahl"               # German
    r"|avant|arri[eè]re|gauche|droite|aluminium|acier"             # French
    r"|delantero|trasero|izquierdo|derecho|aluminio|acero"         # Spanish
    r"|voorste|achterste|links|rechts|aluminium|staal)\b",         # Dutch
    re.IGNORECASE,
)


def _clean_item_specs(specs: dict) -> tuple[dict, list]:
    """
    Rule-based cleanup of raw eBay item_specs before any LLM sees them.

    Handles common seller data entry errors:
      1. Prefix noise in part-number fields  — "NEW ORIGINAL 95850568211" → "95850568211"
      2. Duplicate part numbers              — drop if cleaned value equals the MPN
      3. Part number in Brand field  ┐  detected separately and cross-assigned if swapped
      4. Brand name in MPN field     ┘
      5. Placeholder values          — "see description", "N/A", "TBD" → cleared
      6. Mixed / foreign language    — flag for downstream normalization
      7. Multiple values in one field — flag (brand/mpn fields)
      8. All-caps values             — normalize to title case

    Returns (cleaned_dict, garbage_issues) where garbage_issues is a list of dicts.
    """
    import datetime
    _current_yr = datetime.date.today().year

    mpn = str(specs.get("Manufacturer Part Number", "")).strip()
    cleaned    = {}
    bad_brand  = None   # Brand value that looks like a part number
    brand_key  = None   # original key used for Brand
    bad_mpn    = None   # MPN value that looks like a brand/text name
    mpn_key    = None   # original key used for MPN
    issues     = []     # garbage_issues list

    def _flag(field, issue_type, original, action, description):
        issues.append({
            "field":       field,
            "type":        issue_type,
            "original":    original,
            "action":      action,
            "description": description,
        })

    for key, val in specs.items():
        if not val:
            continue
        val_str  = str(val).strip()
        key_norm = key.lower().rstrip(":").strip()

        # ── Garbage 5: placeholder text ───────────────────────────────────────
        if _GARBAGE_PLACEHOLDER_RE.match(val_str):
            _flag(key, "placeholder", val_str, "cleared",
                  f"Field '{key}' contains placeholder text '{val_str}' — ignored")
            continue

        # ── Garbage 6: foreign / mixed language ───────────────────────────────
        if _FOREIGN_WORD_RE.search(val_str):
            _flag(key, "mixed_language", val_str, "kept_flagged",
                  f"Field '{key}' contains non-English text '{val_str}' — may need normalisation")
            # Keep the value but flag it; LLM will see it and can normalise

        # ── Fix 1 & 2: part-number fields (non-Brand, non-MPN) ───────────────
        if key_norm in _PN_KEYS or "part number" in key_norm or "oe" in key_norm:
            if key_norm in {"manufacturer part number", "mpn", "part number"}:
                pass   # handled below
            else:
                val_clean = _PART_PREFIX_RE.sub("", val_str).strip()
                if not val_clean:
                    continue
                if val_clean == mpn:
                    continue
                if not re.search(r"\d", val_clean) and len(val_clean.split()) <= 2:
                    continue
                cleaned[key] = val_clean
                continue

        # ── Fix 3: Brand field ────────────────────────────────────────────────
        if key_norm == "brand":
            v_norm = re.sub(r"[\s\-\.]", "", val_str)
            if re.search(r"\d", v_norm) and len(v_norm) >= 5:
                bad_brand = val_str
                brand_key = key
                _flag(key, "part_number_as_brand", val_str, "held_for_swap",
                      f"Brand field contains what looks like a part number '{val_str}'")
            else:
                # ── Garbage 8: all-caps brand ─────────────────────────────────
                if val_str.isupper() and len(val_str) > 3:
                    normalised = val_str.title()
                    _flag(key, "all_caps", val_str, "normalised",
                          f"Brand '{val_str}' was ALL CAPS — normalised to '{normalised}'")
                    cleaned[key] = normalised
                else:
                    cleaned[key] = val_str
            continue

        # ── Fix 4: MPN / Manufacturer Part Number field ───────────────────────
        if key_norm in {"manufacturer part number", "mpn", "part number"}:
            val_clean = _PART_PREFIX_RE.sub("", val_str).strip()
            v_norm    = re.sub(r"[\s\-\.\/]+", "", val_clean)
            if not re.search(r"\d", v_norm):
                bad_mpn = val_clean
                mpn_key = key
                _flag(key, "mpn_no_digits", val_str, "held_for_swap",
                      f"MPN field '{val_str}' has no digits — looks like a brand name")
            else:
                # ── Garbage 7: multiple MPNs jammed in one field ──────────────
                parts = _MULTI_VALUE_SPLIT_RE.split(val_clean)
                if len(parts) > 1:
                    _flag(key, "multiple_values", val_str, "kept_first",
                          f"MPN field contains multiple values '{val_str}' — using first: '{parts[0].strip()}'")
                    cleaned[key] = parts[0].strip()
                else:
                    cleaned[key] = val_clean
            continue

        # ── Garbage 7: multiple values in Year field ──────────────────────────
        if key_norm in {"year", "model year"}:
            yr_val = val_str.strip()
            # Detect "2012/2013/2014" or "2012, 2013" patterns
            yr_parts = _MULTI_VALUE_SPLIT_RE.split(yr_val)
            if len(yr_parts) > 1:
                _flag(key, "multiple_values", val_str, "kept_first",
                      f"Year field contains multiple values '{val_str}' — using first: '{yr_parts[0].strip()}'")
                cleaned[key] = yr_parts[0].strip()
                continue
            # Detect impossible year
            yr_match = re.search(r"\b(19|20)\d{2}\b", yr_val)
            if yr_match:
                yr_int = int(yr_match.group(0))
                if yr_int > _current_yr + 1:
                    _flag(key, "impossible_year", val_str, "cleared",
                          f"Year '{yr_val}' is in the future ({yr_int} > {_current_yr+1}) — cleared")
                    continue
            cleaned[key] = val_str
            continue

        cleaned[key] = val_str

    # ── Post-process: Brand/MPN swap detection ────────────────────────────────
    if bad_brand and bad_mpn:
        if "Brand" not in cleaned:
            cleaned[brand_key] = bad_mpn
        if "Manufacturer Part Number" not in cleaned:
            cleaned[mpn_key] = bad_brand
        _flag("Brand+MPN", "brand_mpn_swap", f"Brand='{bad_brand}' / MPN='{bad_mpn}'", "swapped",
              "Brand and MPN fields appear swapped — cross-assigned automatically")
    elif bad_brand:
        if "Manufacturer Part Number" not in cleaned:
            cleaned["Manufacturer Part Number"] = bad_brand
        _flag("Brand", "part_number_as_brand", bad_brand, "moved_to_mpn",
              f"Part number '{bad_brand}' moved from Brand to MPN field")
    elif bad_mpn:
        if "Brand" not in cleaned:
            cleaned["Brand"] = bad_mpn
        _flag("MPN", "mpn_no_digits", bad_mpn, "moved_to_brand",
              f"Text-only value '{bad_mpn}' moved from MPN to Brand field")

    return cleaned, issues


_GARBAGE_PENALTY = {
    "placeholder":        15,
    "brand_mpn_swap":     10,
    "part_number_as_brand": 8,
    "mpn_no_digits":       8,
    "multiple_values":     8,
    "mixed_language":      5,
    "impossible_year":    12,
    "all_caps":            2,
    "kept_flagged":        3,
}


def _compute_data_quality_score(garbage_issues: list) -> dict:
    """
    Converts garbage_issues list into a 0-100 data quality score.
    100 = perfectly clean seller data.
    Each issue type deducts a fixed penalty (capped at 0 minimum).
    """
    total_penalty = sum(_GARBAGE_PENALTY.get(i["type"], 5) for i in garbage_issues)
    score = max(0, 100 - total_penalty)
    if score >= 85:
        label = "Excellent"
    elif score >= 65:
        label = "Good"
    elif score >= 40:
        label = "Fair"
    else:
        label = "Poor"
    return {
        "score":       score,
        "max":         100,
        "label":       label,
        "issue_count": len(garbage_issues),
        "issues":      [i["description"] for i in garbage_issues],
        "raw_issues":  garbage_issues,
    }


def build_ebay_dict(product_data: dict, link: str = None) -> dict:
    product = product_data.get("product_results", {})
    # unescape turns "&#039;" back into a normal quote
    title       = html.unescape(product.get("title", ""))
    description = product.get("short_description", "") or ""
    # This is eBay's standard advert text, not written by the seller
    if description.startswith("Find many great new & used options"):
        description = ""
    categories  = " : ".join(
        c["title"] for c in product.get("categories", [])
    )
    item_id = re.search(r"/(?:itm|p)/(?:[^/?#]+/)?(\d{6,})", link).group(1) if link else None

    item_specs = {}
    for group in product.get("specifications", {}).get("groups", []):
        for section in group.get("sections", []):
            for field in section.get("fields", []):
                key = field.get("title", "")
                val = field.get("value")
                if not val or str(val).strip().lower() in {"none", "nan", "n/a", "unknown", "-", "does not apply", "n/a - bulk listing", "unbranded", "not applicable"}:
                    continue
                val_str = str(val).strip()
                # Truncate Condition to just the label before the colon (saves tokens, cleaner display)
                if key.lower() == "condition":
                    val_str = val_str.split(":")[0].strip()
                item_specs[key] = val_str

    # Clean seller data-entry errors before any LLM sees the specs
    item_specs, _garbage_issues = _clean_item_specs(item_specs)

    # Extract first available image from SerpApi product_results
    def _first_http(val) -> str | None:
        """Recursively extract the first http URL from str, list, or dict."""
        if isinstance(val, str) and val.strip().startswith("http"):
            return val.strip()
        if isinstance(val, list):
            for v in val:
                r = _first_http(v)
                if r:
                    return r
        if isinstance(val, dict):
            for key in ("link", "url", "image", "src", "href", "thumbnail"):
                r = _first_http(val.get(key))
                if r:
                    return r
        return None

    image_url = None
    # 1. Check media array
    for m in (product.get("media") or []):
        image_url = _first_http(m)
        if image_url:
            break
    # 2. Check images array (may contain strings or dicts)
    if not image_url:
        for img in (product.get("images") or []):
            image_url = _first_http(img)
            if image_url:
                break
    # 3. Check common flat keys on product_results
    if not image_url:
        for key in ("image", "main_image", "primary_image", "thumbnail",
                    "galleryURL", "gallery_url", "picture_url"):
            image_url = _first_http(product.get(key))
            if image_url:
                break
    # 4. Fallback: check top-level product_data (some SerpApi versions omit product_results wrapper)
    if not image_url:
        for key in ("thumbnail", "image", "media", "images"):
            image_url = _first_http(product_data.get(key))
            if image_url:
                break
    # 5. Last resort: eBay CDN thumbnail from item_id
    if not image_url and item_id:
        image_url = f"https://thumbs.ebaystatic.com/d/l96/{item_id}t.jpg"

    return {
        "title":          title,
        "description":    description,
        "categories":     categories,
        "item_id":        item_id,
        "item_specs":     item_specs,
        "image":          image_url,
        "_garbage_issues": _garbage_issues,   # raw issues for scoring
    }


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 2 — Preprocessing & LLM metadata extraction
# ══════════════════════════════════════════════════════════════════════════════

def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", str(text).lower().strip())


def build_formatted_input(main_dict: dict) -> Optional[str]:
    title      = main_dict.get("title", "")
    norm_title = _normalize(title)

    exclude = {
        _normalize(c) for c in [
            "site id", "seller id", "search by", "query value", "item_id",
            "optimization %", "category id", "category title", "epid",
            "upc", "ean", "isbn", "date first listed", "currency", "price",
            "qty sold", "sku", "image url", "mobile description",
            "product description", "description", "does category have fitment (yes / no)",
            "fitment count if yes", "number of mandatory item specifics",
            "number of recommended item specifics", "used recommended item specifics",
            "number of other item specifics", "all data", "concatdata",
            "manufacturer warranty", "country", "country of origin", "grade",
            "universal fitment", "ebay product id", "ebay product id (epid)", "notes",
        ]
    }
    junk = {
        "none", "null", "nan", "n/a", "not applicable",
        "does not apply", "doesnt apply", "unknown", "-",
    }

    details = {}
    row = {**{"title": title, "categories": main_dict.get("categories", "")},
           **main_dict.get("item_specs", {})}

    for col, value in row.items():
        if col == "title" or _normalize(col) in exclude:
            continue
        if value is None:
            continue
        value_str = str(value).strip()
        if not value_str or _normalize(value_str) in junk or _normalize(value_str) == norm_title:
            continue
        if _normalize(col) == "condition":
            value_str = value_str.split(":", 1)[0].strip()
        details[col.strip()] = value_str

    if not details:
        return None
    return json.dumps({"Product Title": title, "Details": details}, ensure_ascii=False)


_SEARCH_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You are an automotive product search expert. "
     "Work strictly with provided data only. "
     "Do NOT guess, infer, or hallucinate missing information."),
    ("human",
     """Input JSON:
{input}

### DEFINITIONS (STRICT):
MPN (Manufacturer Part Number): The UNIQUE alphanumeric ID for the specific item in the box.

### MAIN RULE: Do NOT trust seller fields blindly — sellers often put wrong values in fields.

1) EXTRACT (do not generate):
- brand_list: all brand names explicitly mentioned (title + specs)
- mpn_oem_list: all MPN / OEM numbers found (including alternatives if multiple present)
  - MPN also appears in title — check it.
  - A valid MPN MUST contain at least one digit (e.g. "AL7606N", "71101-SH2-A00").
  - Pure words (model names, trims, year ranges, brand names, "crx", "front", "oem") → NOT valid MPNs.
  - If value does not match MPN definition → return ["***NO MPN DETECTED***"] instead of storing wrong data.

2) GENERATE two search queries:

  a) search_query — FULL query to surface structured spec catalog pages:
     - Order: MPN first, then Brand + Model, then Part Type, then "specifications". 5-8 tokens max.
     - "specifications" surfaces parts catalogs, OEM databases, and fitment pages better than "item specs".
     - For wheel/alloy/rim listings: "MPN Brand Model wheel specifications" e.g. "735561102 Fiat 500 wheel specifications"
     - Include key dimensions from title (ET offset, width, diameter) ONLY if clearly present.
     - Ignore: condition, placement, country, notes, seller text.

  b) search_query_simple — BARE MPN-only query to surface technical databases:
     - Format: just "MPN" alone — no brand, no model, no keywords. E.g.: "735561102"
     - This hits parts databases (PartSouq, ETKA, OEM catalogs) that index purely by part number.
     - If NO valid MPN exists: output null for this field.

3) CATEGORY:
- Output the most specific (leaf-level) eBay Motors category for this exact part.
- ALWAYS include the full path down to the leaf — never stop at a parent node.
- If seller's category is correct, convert it to the full eBay Motors leaf path.
- Otherwise generate the correct full leaf path.
  Format: "eBay Motors : Parts & Accessories : Car & Truck Parts & Accessories : <Section> : <Leaf>"
  Examples:
    Alloy / steel wheels  → "eBay Motors : Parts & Accessories : Car & Truck Parts & Accessories : Wheels, Tires & Parts : Wheels"
    Tires                 → "eBay Motors : Parts & Accessories : Car & Truck Parts & Accessories : Wheels, Tires & Parts : Tires"
    Front bumpers         → "eBay Motors : Parts & Accessories : Car & Truck Parts & Accessories : Exterior Parts & Accessories : Bumpers & Components : Bumpers & Reinforcements"
    Grilles               → "eBay Motors : Parts & Accessories : Car & Truck Parts & Accessories : Exterior Parts & Accessories : Grilles"

Output STRICTLY in this JSON format:
{{
  "search_query": "string",
  "search_query_simple": "string or null",
  "mpn_oem_list": [],
  "brand_list": [],
  "category": "string"
}}"""),
])


def _is_valid_mpn(value: str) -> bool:
    """
    A real MPN/OEM number must contain at least one digit.
    Separators allowed between digit groups: hyphen, dot, slash, space.
    Examples all valid: "95850568211", "958 505 682 11", "958.505.682.11",
                        "AL7606N", "71101-SH2-A00"
    Pure words (model names, trims, brand names) → invalid.
    """
    v = value.strip()
    if not v or "NO MPN" in v.upper():
        return False
    # Collapse all separators for structural validation
    v_norm = re.sub(r"[\s\-\.\/]+", "", v)
    if len(v_norm) < 4:
        return False
    if not re.search(r"\d", v_norm):              # must have at least one digit
        return False
    if not re.match(r"^[A-Za-z0-9]+$", v_norm):  # only alphanumeric after collapsing separators
        return False
    return True


def extract_metadata(formatted_input: str, llm) -> dict:
    chain  = _SEARCH_PROMPT | llm | JsonOutputParser()
    result = chain.invoke({"input": formatted_input})

    # Validate MPN list — filter out model names, brand words, sentinel strings
    raw_mpns    = result.get("mpn_oem_list", [])
    valid_mpns  = [m for m in raw_mpns if _is_valid_mpn(str(m))]

    simple = result.get("search_query_simple")
    return {
        "search_query":        result.get("search_query", "").strip(),
        "search_query_simple": simple.strip() if simple and isinstance(simple, str) else None,
        "mpn_oem_list": valid_mpns,
        "brand_list":   result.get("brand_list", []),
        "category":     result.get("category", "").strip(),
    }


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 3 — FAISS category matching → aspect_df
# ══════════════════════════════════════════════════════════════════════════════

def get_ebay_category(llm_category: str) -> dict:
    results    = _vector_store.similarity_search(llm_category, k=3)
    candidates = []
    for r in results:
        cat_name = r.page_content
        row      = _cat_df.loc[_cat_df["Final Category"] == cat_name, "categoryid"]
        if not row.empty:
            candidates.append({"category": cat_name, "category_id": int(row.values[0])})
    return {"user_input": llm_category, "candidates": candidates}


def get_aspect_df(category_id: int, site_id: int = 100) -> pd.DataFrame:
    df = _aspect_df[_aspect_df["categoryid"] == category_id]
    return df[df["site"] == site_id]


def resolve_category(llm_output: dict) -> tuple[pd.DataFrame, int, dict]:
    """Maps LLM category → official eBay category → aspect DataFrame."""
    cat_results = get_ebay_category(llm_output["category"])
    if not cat_results["candidates"]:
        raise ValueError(f"No eBay category found for: {llm_output['category']}")
    top       = cat_results["candidates"][0]
    aspect_df = get_aspect_df(top["category_id"])
    return aspect_df, top["category_id"], cat_results


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4 — Scoring engine
# ══════════════════════════════════════════════════════════════════════════════

def get_missing_or_junk_keys(main_dict: dict, aspect_df: pd.DataFrame) -> list:
    seller_specs = main_dict.get("item_specs", {})
    junk = {"does not apply", "na", "n/a", "none", "null", "unknown", "-", "", " "}

    df = aspect_df.copy()
    df.columns = [c.strip().lower() for c in df.columns]
    missing = []

    for row in df.itertuples(index=False):
        name = getattr(row, "aspectname", None)
        if not name:
            continue
        val = seller_specs.get(name)
        if name not in seller_specs:
            missing.append(name)
        elif val is None:
            missing.append(name)
        elif isinstance(val, str) and val.strip().lower() in junk:
            missing.append(name)
        elif isinstance(val, list) and not val:
            missing.append(name)
    return missing


def score_listing(main_dict: dict, aspect_df: pd.DataFrame, cat_results: dict) -> dict:
    title      = main_dict.get("title", "")
    description = main_dict.get("description", "")
    seller_cat  = main_dict.get("categories", "")
    matched_cat = (cat_results.get("candidates") or [{}])[0].get("category", "")

    # ── Title (30 pts) ────────────────────────────────────────────────────────
    t_score, t_issues = 30, []
    t_len = len(title)
    if t_len < 30:
        t_score -= 20
        t_issues.append(f"Title too short ({t_len}/80 chars) — eBay gives you 80 characters; use them all to maximise search keyword coverage")
    elif t_len < 60:
        t_score -= 8
        t_issues.append(f"Title below ideal length ({t_len}/80 chars) — titles under 60 chars leave keyword slots unused, reducing search visibility")
    elif t_len > 80:
        t_score -= 5
        t_issues.append(f"Title exceeds 80-char eBay limit ({t_len} chars) — eBay truncates at 80 chars; excess words are invisible to buyers")

    words = title.split()
    caps  = [w for w in words if w.isupper() and len(w) > 2 and not re.match(r"^[A-Z0-9]{2,5}$", w)]
    if len(caps) > 2:
        t_score -= 8
        t_issues.append(f"Excessive ALL CAPS words: {caps} — eBay's search algorithm penalises shouting; use Title Case instead")

    freq = {}
    for w in [w.lower().strip("()[],-") for w in words if len(w) > 3]:
        freq[w] = freq.get(w, 0) + 1
    stuffed = [w for w, c in freq.items() if c > 1]
    if stuffed:
        t_score -= 5
        t_issues.append(f"Keyword stuffing detected: {stuffed} — repeated words waste character space and can trigger eBay's spam filter")

    # ── Forbidden symbols (eBay Trading API policy) ───────────────────────────
    bad_syms = re.findall(r'[*!&^%]|===|L@@K', title)
    if bad_syms:
        t_score -= 5
        t_issues.append(f"Forbidden symbols in title: {list(set(bad_syms))} — eBay policy bans these characters; can cause listing rejection or suppression")

    # ── Title formula compliance: {Brand} {Part} {Position} for {Year} {Make} {Model} {MPN}
    # Pull values from item_specs and check each against the title
    specs      = main_dict.get("item_specs", {})
    title_low  = title.lower()

    def _spec_val(*keys):
        for k in keys:
            v = specs.get(k, "")
            if v and str(v).strip().lower() not in {"", "does not apply", "n/a", "none", "unknown", "-"}:
                return str(v).strip()
        return ""

    f_brand = _spec_val("Brand")
    f_make  = _spec_val("Make", "Manufacturer")
    f_model = _spec_val("Model")
    f_year  = _spec_val("Year", "Model Year")
    f_mpn   = _spec_val("Manufacturer Part Number", "MPN", "Part Number")

    formula_issues = []

    # 1. Brand must appear in title
    if f_brand and f_brand.lower() not in title_low:
        t_score -= 4
        formula_issues.append(
            f"Brand '{f_brand}' missing from title — buyers searching by brand name won't find this listing; "
            f"eBay Cassini ranks brand-present titles higher"
        )

    # 2. Aftermarket parts should use 'for' or 'fits' keyword before fitment (VeRO rule)
    # Exception: genuine OEM parts where brand IS the vehicle make (BMW/BMW, Porsche/Porsche)
    _is_oem = (
        f_brand and f_make and
        _normalize(f_brand).replace(" ", "") == _normalize(f_make).replace(" ", "")
    )
    if f_make and not _is_oem and " for " not in title_low and " fits " not in title_low:
        t_score -= 3
        formula_issues.append(
            "Missing 'for'/'fits' keyword before fitment — eBay VeRO policy requires aftermarket parts "
            "to use 'for' or 'fits' before Make/Model; omitting it implies OEM origin and risks VeRO takedown"
        )

    # 3. Year should be full 4-digit (not 2-digit like 87-91)
    if f_year:
        has_full_year  = bool(re.search(r"\b(19|20)\d{2}\b", title))
        has_short_year = bool(re.search(r"\b\d{2}-\d{2}\b", title))
        if has_short_year and not has_full_year:
            t_score -= 2
            formula_issues.append(
                "Year shown as 2-digit range (e.g. 87-91) instead of full years (1987-1991) — "
                "eBay's fitment search indexes 4-digit years; short format may miss year-filtered searches"
            )
        elif not has_full_year and not has_short_year and f_year:
            t_score -= 3
            formula_issues.append(
                f"Vehicle year '{f_year}' missing from title — year is the #1 search filter buyers use; "
                "listing without year is invisible to year-filtered searches"
            )

    # 4. Make should appear in title
    if f_make and f_make.lower() not in title_low:
        t_score -= 3
        formula_issues.append(
            f"Vehicle make '{f_make}' missing from title — make is required for fitment search; "
            "buyers searching 'Honda bumper' won't see this listing"
        )

    # 5. Model should appear in title
    if f_model and f_model.lower() not in title_low:
        t_score -= 2
        formula_issues.append(
            f"Vehicle model '{f_model}' missing from title — model specificity reduces competition "
            "and improves conversion rate (buyer knows part fits their exact car)"
        )

    # 6. MPN should appear if it fits
    if f_mpn and _is_valid_mpn(f_mpn) and f_mpn.lower() not in title_low and t_len < 70:
        # Only flag if there's room (title under 70 chars means space available)
        formula_issues.append(
            f"MPN '{f_mpn}' not in title — adding the part number lets professionals search by "
            "exact part number, capturing mechanic and trade buyer traffic"
        )
        # No score deduction for MPN — it's a bonus, not required

    t_issues.extend(formula_issues)

    # Formula compliance summary flag (if ANY formula issue found)
    if formula_issues:
        t_issues.insert(0,
            "Title not optimised for eBay SEO — current title is missing key buyer search signals "
            "that affect click-through rate and search ranking; use the optimization tool to fix"
        )

    # ── Description (20 pts) ─────────────────────────────────────────────────
    d_score, d_issues = 20, []
    d_len = len(description)

    if d_len == 0:
        d_score = 0
        d_issues.append("No description provided — listings without descriptions rank lower and have higher return rates due to buyer uncertainty")
    else:
        if d_len < 100:
            d_score -= 12
            d_issues.append(f"Description too short ({d_len} chars) — buyers need at least 200 chars to feel confident; short descriptions increase questions and reduce conversions")
        elif d_len < 200:
            d_score -= 5
            d_issues.append(f"Description below ideal length ({d_len} chars) — add spec bullets and a fitment note to reach 200+ chars and improve buyer confidence")
        elif d_len > 1500:
            d_score -= 3
            d_issues.append(f"Description very long ({d_len} chars) — most buyers read on mobile; trim to 600 chars to avoid losing attention")

        if re.search(r"<(script|iframe|object|embed|form)\b", description, re.I):
            d_score -= 10
            d_issues.append("Active content (script/iframe/object/form) in description — eBay strictly prohibits JavaScript and active content; listing will be immediately removed")
        elif re.search(r"<[a-zA-Z]+[\s>]", description):
            d_score -= 3
            d_issues.append("HTML tags found in description — eBay strips HTML in many views, leaving broken text that confuses buyers; use plain text only")

        if re.search(r"(\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b|[\w.-]+@[\w.-]+\.\w+|https?://|www\.)", description, re.I):
            d_score -= 8
            d_issues.append("Contact info or URL in description — eBay policy violation; can result in listing removal or account warning")

        _BANNED_DESC = [
            "free shipping", "lowest price", "best price", "cheapest", "l@@k",
            "must see", "wow", "amazing deal", "don't miss", "limited time",
            "act now", "call us", "email us", "visit our store",
        ]
        found_banned = [p for p in _BANNED_DESC if p in description.lower()]
        if found_banned:
            d_score -= min(6, 3 * len(found_banned))
            d_issues.append(f"Banned promotional phrases found: {found_banned} — eBay may suppress or remove listings with promotional language")

        _VAGUE_DESC = ["see photos", "good condition", "as shown", "item as described", "as pictured"]
        found_vague = [p for p in _VAGUE_DESC if p in description.lower()]
        if found_vague:
            d_score -= 4
            d_issues.append(f"Vague language found: {found_vague} — buyers need specific details; vague phrases increase returns and questions")

        desc_words = [w for w in description.split() if len(w) > 2]
        if desc_words:
            caps_ratio = sum(1 for w in desc_words if w.isupper()) / len(desc_words)
            if caps_ratio > 0.25:
                d_score -= 4
                d_issues.append(f"Excessive ALL CAPS in description ({round(caps_ratio*100)}% of words) — hard to read on mobile and signals low-quality listing")

        if "-" not in description and "•" not in description and "\n" not in description:
            d_score -= 3
            d_issues.append("No structured spec list — buyers scan descriptions; add a '-' bullet list of specs so key info is found instantly")

        if not re.search(r"\b(fit|fits|compatible|for \d{4}|application|vehicle)\b", description, re.I):
            d_score -= 3
            d_issues.append("No fitment / compatibility statement — buyers need to confirm the part fits their car before purchasing; missing fitment = lost sales")

        # eBay policy: shipping/payment/returns must NOT be in description
        _policy_phrases = [
            "restocking fee", "payment within", "working days", "p&p", "postage",
            "not refundable", "parcels are registered", "carrier", "return shipping",
            "payment required", "re-listed", "vat invoice",
        ]
        found_policy = [p for p in _policy_phrases if p in description.lower()]
        if found_policy:
            d_score -= 5
            d_issues.append("Shipping/payment/returns policy in description — eBay policy requires these in dedicated fields, not the description; use eBay's Shipping, Returns and Payment tabs instead")

    # ── Category (20 pts) ────────────────────────────────────────────────────
    c_score, c_issues, cat_correct = 20, [], True

    def _nc(s): return re.sub(r"[^a-z0-9]", "", s.lower())

    if not matched_cat:
        c_score = 0; cat_correct = False
        c_issues.append("No matching official eBay category found — listing may not appear in category browse or Motors fitment searches")
    else:
        s_nc = _nc(seller_cat)
        m_nc = _nc(matched_cat)
        if s_nc != m_nc and m_nc not in s_nc and s_nc not in m_nc:
            c_score = 0; cat_correct = False
            c_issues += [
                "Wrong eBay category — incorrect category reduces visibility in category browse and can mismatch fitment data",
                f"  Seller:   '{seller_cat}'",
                f"  Correct:  '{matched_cat}'",
            ]

    # ── Item Specs (30 pts) ───────────────────────────────────────────────────
    missing   = get_missing_or_junk_keys(main_dict, aspect_df)
    total_asp = len(aspect_df)
    filled    = total_asp - len(missing)
    pct       = round(filled / total_asp * 100, 1) if total_asp > 0 else 0.0

    if   pct < 30: s_score = 5
    elif pct < 50: s_score = 12
    elif pct < 70: s_score = 20
    elif pct < 85: s_score = 25
    else:          s_score = 30

    s_issues = [f"{filled}/{total_asp} item specifics filled ({pct}%) — eBay uses item specifics for filtered search; unfilled fields make your listing invisible to buyers using filters"]
    if missing:
        s_issues.append(f"Missing fields: {missing} — each missing field is a lost search filter match")

    health = max(0, t_score) + max(0, d_score) + max(0, c_score) + s_score

    # ── Data Quality (standalone metric — not part of the 100-pt health score) ─
    garbage_issues = main_dict.get("_garbage_issues", [])
    data_quality   = _compute_data_quality_score(garbage_issues)

    # ── Fitment Coverage (informational — not part of the 100-pt score) ────────
    _junk_vals = {"", "does not apply", "n/a", "none", "unknown", "-"}
    def _has(val): return bool(val) and str(val).strip().lower() not in _junk_vals

    fitment_fields = {
        "Year":     specs.get("Year") or specs.get("Model Year"),
        "Make":     specs.get("Make") or specs.get("Manufacturer"),
        "Model":    specs.get("Model"),
        "Trim":     specs.get("Trim") or specs.get("Sub-Model"),
        "Position": specs.get("Placement on Vehicle") or specs.get("Position"),
    }
    filled_fitment = sum(1 for v in fitment_fields.values() if _has(v))
    fitment_pct = round(filled_fitment / len(fitment_fields) * 100)
    fitment_missing = [k for k, v in fitment_fields.items() if not _has(v)]

    return {
        "health_score":             round(health, 1),
        "optimization_opportunity": round(100 - health, 1),
        "breakdown": {
            "title":       {"score": max(0, t_score), "max": 30, "issues": t_issues},
            "description": {"score": max(0, d_score), "max": 20, "issues": d_issues},
            "category":    {"score": max(0, c_score), "max": 20, "issues": c_issues,
                            "correct": cat_correct, "matched": matched_cat},
            "item_specs":  {"score": s_score,         "max": 30, "issues": s_issues,
                            "completeness_pct": pct, "filled": filled, "total": total_asp},
        },
        "fitment_coverage": {
            "pct":     fitment_pct,
            "filled":  filled_fitment,
            "total":   len(fitment_fields),
            "missing": fitment_missing,
            "fields":  {k: (str(v).strip() if _has(v) else None) for k, v in fitment_fields.items()},
        },
        "data_quality":      data_quality,
        "category_correct":  cat_correct,
        "matched_category":  matched_cat,
        "missing_spec_keys": missing,
    }


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 4b — LLM audit + clean  (runs once after Python scoring)
# ══════════════════════════════════════════════════════════════════════════════

_AUDIT_SYSTEM = """You are an eBay Motors listing quality auditor.

You receive a listing's title, description, item specs, and a Python score breakdown.
The Python checker has ALREADY flagged: title length, caps, stuffing, description length,
HTML tags, contact info, banned phrases, caps ratio, bullet points, fitment keywords,
and item spec fill rate + missing field names.

DO NOT repeat any finding the Python checker already found.
DO NOT mention title length, character counts, missing field names, or fill percentages.
DO NOT add suggestions or "consider rephrasing" text to the issues list — issues must
  describe a specific defect, not a recommendation.

## 1. AUDIT — find ONLY issues Python cannot detect:

Write each issue as: "[What is wrong] — [Why it hurts the seller's listing/sales]"
Example: "Misspelled brand name 'Hoda' — buyers searching 'Honda' won't find this listing"

The eBay Motors SEO title formula is: Brand + Part Name + Position + for + Year + Make + Model + MPN
Python has already checked formula compliance (brand present, 'for' keyword, year format, make, model).

Title (defects only, no suggestions):
- Spelling errors or typos in actual words
- Non-English / multilingual words mixed in
- Banned phrases: L@@K, WOW, FREE SHIPPING, CHEAP, MUST SEE, AMAZING
- Factually misleading claims

Description (defects only, no suggestions):
- Vague / lazy language: "see photos", "good condition", "as shown", "item as described"
- Superlative adjectives: "best", "finest", "greatest", "top quality", "premium grade"
- Factual claims not supported by the item specs provided
- Time-sensitive language: "new arrival", "just listed", "latest model"
- VIN verification offer: any phrase asking buyers to "provide VIN", "send VIN", or "message us your VIN" — eBay policy prohibits directing buyers to contact outside the listing; replace with a concrete positive fitment statement (year/make/model/trim)
- Off-platform contact requests: "contact us", "message us", "send us", "provide us" for compatibility checks — these imply off-eBay communication and must be replaced with stated fitment data
- Missing fitment section (if no year/make/model compatibility stated)
- Missing condition section (if no condition statement exists)
- Negative-only exclusions without a positive fitment statement: "Won't fit X", "Except X", "Does not fit X" with no clear statement of what it DOES fit

Item Specs (semantic issues only — do NOT mention missing fields or fill %):
- Values clearly wrong for their field (e.g. car model name in MPN field)
- Generic placeholder text: "see description", "N/A", "unknown", "does not apply"
- Values that contradict another spec field
- Redundant duplicate fields carrying the same value under different names (e.g. both "Placement Option: Rear" and "Position: Rear" — flag the duplicate, keep only one)
- DO NOT flag "Origin", "Country of Origin", or "Country of Manufacture" as issues — transparency about manufacturing origin is standard practice and does not reduce listing quality

## 2. CLEAN — return corrected data:
- corrected_title: fix spelling/typos only — do NOT reorder words or change structure.
  Return null if no spelling fixes needed.
- corrected_specs: ONLY keys needing change or deletion. Use null value to delete a key.
- corrected_description: rewrite the full description fixing ALL issues found.
  Structure (plain text, no HTML):
    1. One-sentence product summary (brand, part, fitment)
    2. Key Specifications — bullet list using "-"
    3. Fitment / Compatibility note — state POSITIVELY what it fits (year/make/model/trim).
       Convert any negative exclusion ("Except JDM", "Won't work with SIR lights") into
       a clear positive fitment statement. Only mention incompatibility if it is genuinely
       critical and you can state it specifically (e.g. "Not compatible with VTEC-equipped
       EF chassis"). Never repeat vague exclusion phrases from the original.
    4. Condition note
  Never write "genuine" or "OEM" unless the item specs have a Brand that is the same as the vehicle make.
  Rules: 150-400 words, factual only (use item specs as truth), no superlatives,
  no promo text, no contact info, mobile-friendly paragraphs.
  Return null ONLY if description_audit score_modifier is 0.

## 3. REPORT — one short sentence per dimension explaining the score:

Output STRICTLY this JSON (no extra keys, no markdown):
{{
  "title_audit": {{
    "score_modifier": 0,
    "issues": []
  }},
  "description_audit": {{
    "score_modifier": 0,
    "issues": []
  }},
  "specs_audit": {{
    "score_modifier": 0,
    "issues": []
  }},
  "corrected_title": null,
  "corrected_description": null,
  "corrected_specs": {{}},
  "score_report": {{
    "title": "one sentence",
    "description": "one sentence",
    "category": "one sentence",
    "item_specs": "one sentence"
  }}
}}

score_modifier must be 0 or a NEGATIVE integer. Max deduction: title -10, description -8, specs -10."""

_AUDIT_HUMAN = """Title: {title}

Description:
{description}

Item Specs:
{specs}

Python Score Breakdown:
{python_score}

Audit and clean now:"""


def audit_and_clean(main_dict: dict, python_score: dict, llm, cat_results: dict = None) -> dict:
    """
    LLM audit: finds quality issues Python can't detect (spelling, banned words,
    garbage spec values), returns corrected data + score modifiers + report.
    """
    try:
        chain = ChatPromptTemplate.from_messages([
            ("system", _AUDIT_SYSTEM),
            ("human",  _AUDIT_HUMAN),
        ]) | llm | JsonOutputParser()

        # Truncate description to 800 chars to save tokens — enough for quality audit
        desc_snippet = (main_dict.get("description", "") or "")[:800]

        result = chain.invoke({
            "title":        main_dict.get("title", ""),
            "description":  desc_snippet or "(no description provided)",
            "specs":        json.dumps(main_dict.get("item_specs", {}), ensure_ascii=False, indent=2),
            "python_score": json.dumps(python_score["breakdown"], ensure_ascii=False, indent=2),
        })
    except Exception:
        # Audit failure is non-fatal — return empty result with required keys
        return {"score": python_score,
                "clean_dict": main_dict,
                "title_audit":       {"score_modifier": 0, "issues": []},
                "description_audit": {"score_modifier": 0, "issues": []},
                "specs_audit":       {"score_modifier": 0, "issues": []},
                "corrected_title": None, "corrected_description": None,
                "corrected_specs": {}, "score_report": {}}

    # Apply score modifiers — clamp to allowed ranges
    t_mod = max(-10, min(0, int(result.get("title_audit",       {}).get("score_modifier", 0))))
    d_mod = max(-8,  min(0, int(result.get("description_audit", {}).get("score_modifier", 0))))
    s_mod = max(-10, min(0, int(result.get("specs_audit",       {}).get("score_modifier", 0))))

    python_score["breakdown"]["title"]["score"]       = max(0, python_score["breakdown"]["title"]["score"]       + t_mod)
    python_score["breakdown"]["description"]["score"] = max(0, python_score["breakdown"]["description"]["score"] + d_mod)
    python_score["breakdown"]["item_specs"]["score"]  = max(0, python_score["breakdown"]["item_specs"]["score"]  + s_mod)

    # Append LLM-found issues — deduplicate against existing Python issues
    def _merge_issues(existing: list, llm_new: list) -> list:
        """Add LLM issues that aren't already covered by Python findings."""
        existing_lower = {i.lower() for i in existing}
        deduped = []
        for issue in llm_new:
            # Skip if LLM issue is a substring of or contains a Python issue
            issue_l = issue.lower()
            if any(
                e in issue_l or issue_l in e
                for e in existing_lower
            ):
                continue
            deduped.append(issue)
        return existing + deduped

    python_score["breakdown"]["title"]["issues"]       = _merge_issues(
        python_score["breakdown"]["title"]["issues"],
        result.get("title_audit", {}).get("issues", [])
    )
    python_score["breakdown"]["description"]["issues"] = _merge_issues(
        python_score["breakdown"]["description"]["issues"],
        result.get("description_audit", {}).get("issues", [])
    )
    python_score["breakdown"]["item_specs"]["issues"]  = _merge_issues(
        python_score["breakdown"]["item_specs"]["issues"],
        result.get("specs_audit", {}).get("issues", [])
    )

    # Recalculate health score
    bd = python_score["breakdown"]
    python_score["health_score"] = round(
        bd["title"]["score"] + bd["description"]["score"] +
        bd["category"]["score"] + bd["item_specs"]["score"], 1
    )
    python_score["optimization_opportunity"] = round(100 - python_score["health_score"], 1)

    # Attach report
    python_score["score_report"] = result.get("score_report", {})

    # Build clean_data — corrected title + description + specs with garbage removed
    clean_dict = copy.deepcopy(main_dict)

    # 1. Fix spelling / banned words in title
    corrected_title = result.get("corrected_title")
    if corrected_title and corrected_title.strip():
        clean_dict["title"] = corrected_title.strip()

    # 2. Store pre-generated optimized description (used in Stage 2 — no extra LLM call)
    corrected_description = result.get("corrected_description")
    if corrected_description and corrected_description.strip():
        clean_dict["_prebuilt_description"] = corrected_description.strip()

    # 3. Remove / correct garbage spec values
    corrected_specs = result.get("corrected_specs", {}) or {}
    for k, v in corrected_specs.items():
        if v is None:
            clean_dict["item_specs"].pop(k, None)   # delete garbage key
        else:
            clean_dict["item_specs"][k] = v          # apply correction

    # 4. Auto-correct category — no LLM needed, FAISS already found the right one
    if cat_results:
        matched_cat = (cat_results.get("candidates") or [{}])[0].get("category", "")
        if matched_cat and not python_score.get("category_correct", True):
            clean_dict["categories"] = matched_cat
            python_score["breakdown"]["category"]["issues"].append(
                f"Auto-corrected to: '{matched_cat}'"
            )

    return {"score": python_score, "clean_dict": clean_dict}


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5 — Tavily searches
# ══════════════════════════════════════════════════════════════════════════════

def _normalize_text(text: str) -> str:
    # Remove spaces, hyphens and dots so "958.505.682.11" matches "95850568211"
    return re.sub(r"[\s\-\.]", "", str(text).lower())


# ── Compiled once at module load — used by _clean_markdown ───────────────────
# Lines matching this regex are discarded regardless of length.
_JUNK_LINE_RE = re.compile(
    r"copyright|©|all rights reserved|registered office"
    # Phone numbers: "+49 123 456789" or "877-923-1700".
    # Plain long numbers are NOT matched, because they can be OEM part numbers.
    r"|\+\d[\d\s\-\(\)\.]{8,}"
    r"|(?<![\w\-\.])\(?\d{3}\)?[\s\-\.]\d{3}[\s\-\.]\d{4}(?![\w\-])"
    r"|\b(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b"
    r"|\b(?:visa|mastercard|maestro|amex|paypal|stripe|klarna|diners)\b"
    r"|\b(?:add to cart|add to basket|buy now|checkout|wishlist|sign in|register|log in)\b"
    r"|\b(?:moq|minimum order|lead time|supply ability|supply capacity|port of dispatch)\b"
    r"|\b(?:store rating|response time|reorder rate|trade assurance|buyer central)\b"
    r"|\b(?:privacy|cookie|newsletter|subscribe|terms of use|terms and conditions)\b"
    r"|\b(?:phone|call us|email us|get in touch|contact us|hotline|parts hotline)\b"
    r"|\b(?:free postage|shipping fee|shipping total|shipping speed|postage)\b"
    r"|\b(?:positive feedback|items sold|joined|usually responds|visit store)\b"
    r"|\b(?:standard carton|packaging details|sea \+ air|air freight|carton box)\b"
    r"|\b(?:high-quality|fashion|24 hours online|5-7 days|quick links)\b"
    r"|\b(?:back to home|recently viewed|saved feed|purchase history|bids.offers)\b"
    r"|\b(?:my account|cart is empty|select language|apply code)\b"
    # ecommerce/logistics junk (single-word versions)
    r"|\b(?:subtotal|checkout|wishlist|trustpilot|whatsapp)\b"
    r"|\b(?:delivery time|dispatch|sea freight|air freight|lead time)\b"
    r"|\b(?:single item|selling units|help center|get the app|careers|about us)\b"
    r"|\b(?:sample.based|drawing.based|minor customization)\b"
    r"|\b(?:supply capacity|supply ability|reorder rate|b2b trade)\b"
    # Ratings and scores: "4.9/5", "≥97%", "≤5h", "26%"
    r"|^\d+(?:\.\d+)?/\d+"                                # ratio like 4.9/5
    r"|^[≤≥<>]?\d{1,6}(?:\.\d+)?[%h]$"                    # score/pct/time with suffix: ≥97%, ≤5h (NOT bare part numbers like 95850568211)
    r"|\b\d+\s*(?:sets?|pcs?|pieces?|units?|acres?)\b"    # quantity (10 Sets, 5000 acres)
    r"|€\d|£\d|\$\d|€0"                                   # currency amounts
    r"|\bssl\b|\bpci\s+dss\b|\bencryption\b|\bdata protection\b"
    r"|\bsecure payments?\b|\beasy returns?\b|\bbuyer protection\b"
    # Standalone single-word section/nav labels from ecommerce pages (Alibaba, AliExpress, etc.)
    r"|^(?:shipping|package|packaging|quality|features?|service|installation"
    r"|description|overview|details?|specifications?|products?|reviews?|feedback"
    r"|rating|warranty|returns?|payment|contact|about|catalog|colour|color|size"
    r"|weight|tags?|category|navigation|search|brand|quantity|type|model"
    r"|price|stock|condition|material|note|notes?|application|usage|function"
    r"|parameter|advantage|certificate|video|image|photo|picture|advantages?|parameter"
    r"|fitment|position|attributes?|product\s+name|brand\s+name|model\s+number"
    r"|item\s+number|car\s+make|oem?\s+no\.?|oem?\s+number|key\s+attributes"
    r"|compatible\s+vehicles?|product\s+information|product\s+details?)$"
    # Marketing fluff that falsely passes spec-signal (contains "fitment"/"compatible" keywords)
    r"|^(?:excellent fitment|perfect fitment|direct fit|easy installation|superior quality"
    r"|premium quality|high quality|good quality|best quality|top quality)$"
    # Pipe/table separator lines: "| | |", "|||", "| |", "|  |  |"
    r"|^\|[\s|]+\|?$"
    # UI action links
    r"|^(?:report abuse|view more|see more|read more|show more|load more|back to top|sort by|next|prev(?:ious)?)$"
    # Multi-word nav phrases that can never be a spec value on any listing type
    r"|^(?:select below|project\s+cars?|customer\s+care|mats?\s+&?\s*carpets?"
    r"|pedal\s+cluster|service\s+parts?|engine\s+cooling|engine\s+tuning"
    r"|steering\s+parts?|select\s+your\s+vehicle|check\s+compatibility"
    r"|more\s+items?\s+related|recently\s+viewed|you\s+may\s+also\s+like)$",
    re.IGNORECASE,
)

# Lines with any of these signals are guaranteed worth keeping.
_SPEC_SIGNAL_RE = re.compile(
    r".{1,40}:\s*.{2,}"                                   # key: value pair
    r"|\b(?:19|20)\d{2}\b"                                # 4-digit year
    # Part number with separator — must have at least one digit on each side (avoids "Drawing-based")
    r"|\b(?=[A-Z0-9]*\d)[A-Z0-9]{3,}[-\.\/](?=[A-Z0-9]*\d)[A-Z0-9]{3,}\b"
    # Long pure-digit string (e.g. 95850568211 — OEM numbers are typically 7-13 digits)
    r"|\b\d{7,}\b"
    # Spaced digit groups (e.g. "958 505 682 11" or "95850568100, 95850568200")
    r"|\b\d{3,}(?:[\s,]\s*\d{2,}){1,}\b"
    r"|\b(?:front|rear|left|right|upper|lower|inner|outer|driver|passenger|lh|rh)\b"
    r"|\b(?:plastic|steel|aluminum|aluminium|chrome|carbon|rubber|fiberglass|abs|polypropylene|nylon|stainless)\b"
    r"|\b(?:fits?|compatible|fitment|application|vehicle|compatibility)\b"
    r"|\b(?:oem|oe|genuine|aftermarket|replacement|interchange)\b"
    r"|\b(?:grille|bumper|hood|fender|door|panel|bracket|light|lamp|lens|cover|guard|shield|spoiler|trim)\b"
    r"|\b\d+(?:\.\d+)?\s*(?:mm|cm|in|inch|kg|lbs?|oz|hp|kw)\b"
    r"|\b(?:primed|painted|unpainted|primer|gloss|matte|matt|satin|textured|polished|chrome|powder\s*coat(?:ed)?)\b"
    r"|\b(?:spoke|multi.spoke|mesh|turbine|star|split.spoke|forged|cast|flow.form(?:ed)?)\b"
    r"|\b(?:hub\s*bore|centre\s*bore|center\s*bore|pcd|pitch\s*circle|backspacing|backspace)\b"
    r"|\b(?:silver|black|white|gunmetal|anthracite|bronze|gold|diamond\s*cut)\b",
    re.IGNORECASE,
)


def _is_table_row(line: str) -> bool:
    """True for a table row with a label and a value, e.g. "| Offset | ET39 |"."""
    if not line.startswith("|"):
        return False
    cells = [c for c in line.split("|") if c.strip()]
    return len(cells) >= 2


def _clean_markdown(text: str) -> str:
    """
    Smart spec-focused cleaner — removes UI/nav/payment/logistics boilerplate and
    keeps only lines with automotive spec signals. Reduces token count ~70% vs raw
    Tavily content while preserving all part numbers, fitment data, and spec values.

    Strategy:
      1. Preserve HTML table structure (convert to pipe-delimited markdown).
      2. Strip markdown links, bold, heading markers.
      3. Hard-discard lines matching _JUNK_LINE_RE (phone, payment, logistics, company).
      4. Keep short lines (<= 14 chars) unconditionally — they are labels or single values.
      5. For longer lines: keep table rows, others need a _SPEC_SIGNAL_RE match.
      6. Intra-document deduplication.
    """
    # Step 0: Preserve table structure (convert HTML tables to markdown)
    # This prevents losing dimensional/spec data that lives in table cells.
    def _convert_html_table(match):
        """Convert <table>...<tr>...<td>value</td>...</tr>...</table> to markdown pipe format."""
        table_html = match.group(0)
        rows = []
        # Find all <tr> blocks
        for tr_match in re.finditer(r'<tr[^>]*>(.*?)</tr>', table_html, re.DOTALL | re.IGNORECASE):
            tr_content = tr_match.group(1)
            # Find all <td> and <th> values
            cells = []
            for cell_match in re.finditer(r'<(?:td|th)[^>]*>(.*?)</(?:td|th)>', tr_content, re.DOTALL | re.IGNORECASE):
                cell_text = cell_match.group(1)
                cell_text = re.sub(r'<[^>]+>', '', cell_text)  # strip nested tags
                cell_text = cell_text.strip()
                if cell_text:
                    cells.append(cell_text)
            if cells:
                rows.append("| " + " | ".join(cells) + " |")
        if rows:
            # Insert separator line after header (first row)
            if len(rows) > 1:
                rows.insert(1, "|" + "|".join(["---"] * (len(rows[0].split("|")) - 1)) + "|")
            return "\n".join(rows)
        return ""

    text = re.sub(r'<table[^>]*>.*?</table>', _convert_html_table, text, flags=re.DOTALL | re.IGNORECASE)

    seen: set = set()
    lines: list = []

    for line in text.splitlines():
        # Strip markdown syntax
        line = re.sub(r"\[.*?\]\(.*?\)", "", line)
        line = re.sub(r"\[.*?\]", "", line)
        line = line.replace("()", "").replace("[]", "").replace("*", "").replace("#", "").strip()

        if not line or len(line) < 3:
            continue
        if re.fullmatch(r"[-=|:\s]{3,}", line):         # separator rows
            continue
        if "http://" in line or "https://" in line:
            continue

        # Hard junk discard
        if _JUNK_LINE_RE.search(line):
            continue

        # Table rows are always kept — this is where most spec values are.
        # For other lines longer than 14 chars, require a spec signal
        # (short lines = single-word labels or values like "Plastic", "Front Bumper")
        if len(line) > 14 and not _is_table_row(line) and not _SPEC_SIGNAL_RE.search(line):
            continue

        # Intra-document deduplication
        fp = line.lower()
        if fp in seen:
            continue
        seen.add(fp)
        lines.append(line)

    return "\n".join(lines)


_AUTO_SPEC_TERMS = frozenset({
    # Wheels / alloys
    "offset", "bolt pattern", "pcd", "spoke", "rim diameter",
    "wheel diameter", "wheel width", "wheel size", "stud",
    # Brakes
    "rotor diameter", "pad thickness", "brake disc", "caliper", "brake pad",
    # Suspension / steering
    "spring rate", "damper", "shock absorber", "strut", "ball joint",
    "tie rod", "control arm", "sway bar",
    # Engine / drivetrain
    "displacement", "bore", "stroke", "compression ratio",
    "torque", "horsepower", "engine code", "transmission",
    # Body / exterior
    "placement on vehicle", "oem reference", "interchange",
    "grille", "bumper", "fender", "bonnet", "hood", "door",
    # Lighting
    "bulb type", "lumen", "kelvin", "beam pattern",
    # Filters / fluids
    "thread size", "filter diameter", "micron", "flow rate",
    # General part data
    "part number", "manufacturer part number", "oe number",
    "fitment", "compatibility", "application", "replaces",
    "weight", "dimensions", "material", "finish",
})

# Matches the terms above as whole words only (plural "s" is also allowed)
_AUTO_SPEC_TERMS_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(t) for t in sorted(_AUTO_SPEC_TERMS)) + r")s?\b",
    re.IGNORECASE,
)


def _matches_identifiers(content: str, url: str, mpn_list: list, brand_list: list) -> "str | None":
    """
    Returns a confidence tier string or None (reject).

    "mpn_confirmed"     — MPN found in content or URL + brand confirmed
                          (ground truth: specs are for this exact part)
    "brand_specs_match" — Brand found + page contains automotive spec terminology
                          (useful fallback; treat as lower confidence)
    None                — reject (unrelated page)
    """
    if not content:
        return None
    text     = _normalize_text(content)
    url_text = _normalize_text(url)
    # Check both content AND URL — Tavily snippets are non-deterministic and sometimes
    # omit the MPN from text even when it's embedded in the URL slug.
    mpn_ok   = (not mpn_list) or any(
        _normalize_text(m) in text or _normalize_text(m) in url_text
        for m in mpn_list if m
    )
    brand_ok = (not brand_list) or any(
        _normalize_text(b) in text or _normalize_text(b) in url_text
        for b in brand_list if b
    )
    # Tier 1 — ground truth: specs are for this specific part number.
    # mpn_ok is True when mpn_list is empty (callers already guard against that case).
    if mpn_ok and brand_ok and mpn_list:
        return "mpn_confirmed"
    # Tier 2 — brand present + technical automotive spec language on the page.
    # Handles part databases indexed by vehicle fitment (wheels, filters, gaskets,
    # body panels) rather than by MPN — valid for any automotive part type.
    # brand_list is empty for aftermarket parts, so the brand cannot be checked
    # there — in that case only MPN-confirmed pages are accepted.
    if brand_list and brand_ok and _AUTO_SPEC_TERMS_RE.search(content):
        return "brand_specs_match"
    return None


def _tavily_cached_query(query: str) -> dict:
    """
    Disk-cached Tavily call — identical queries within TTL return the saved
    response instead of spending API credits (advanced search = 2 credits).
    Part spec pages are static, so a 7-day TTL is safe.
    Disable with env TAVILY_CACHE=0.
    """
    import hashlib, time, pathlib
    if os.getenv("TAVILY_CACHE", "1") == "0":
        return TavilyClient(api_key=TAVILY_KEY).search(
            query=query, search_depth="advanced", include_raw_content=True)

    cache_dir = pathlib.Path(__file__).resolve().parent.parent / ".tavily_cache"
    cache_dir.mkdir(exist_ok=True)
    key  = hashlib.md5(query.strip().lower().encode()).hexdigest()
    path = cache_dir / f"{key}.json"
    ttl  = 7 * 24 * 3600

    if path.exists() and (time.time() - path.stat().st_mtime) < ttl:
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass  # corrupt cache entry — refetch

    response = TavilyClient(api_key=TAVILY_KEY).search(
        query=query, search_depth="advanced", include_raw_content=True)
    try:
        path.write_text(json.dumps(response), encoding="utf-8")
    except Exception:
        pass  # cache write failure must never break the search
    return response


def _tavily_search(query: str, mpn_list: list, brand_list: list,
                   skip_urls: set = None) -> list:
    response = _tavily_cached_query(query)
    docs     = []
    _skip    = skip_urls or set()
    for r in response.get("results", []):
        url     = r.get("url", "")
        # Prefer full page text; fall back to Tavily snippet when raw_content is absent/empty
        raw     = r.get("raw_content") or ""
        content = raw if raw.strip() else r.get("content", "")
        # Skip all eBay URLs (/itm/ seller listings + /p/ catalog pages).
        # /itm/ pages may be circular (our own listing) or have wrong seller data.
        # /p/ catalog pages look useful but Tavily returns their "More items related"
        # section, which contains unrelated parts from other vehicles — it poisons
        # fitment extraction with wrong Year/Make/Model.
        # Match ALL eBay TLDs (ebay.com, ebay.co.uk, ebay.de, ebay.it ...) —
        # /itm/ may be circular (our own listing); /p/ catalog pages carry
        # "related items" noise that poisons fitment extraction.
        if url in _skip or re.search(r"ebay\.[a-z.]+/(?:itm|p)/", url):
            continue
        tier = _matches_identifiers(content, url, mpn_list, brand_list)
        if not tier:
            continue
        cleaned = _clean_markdown(content)
        if cleaned.strip():
            docs.append({
                "url":             url,
                "title":           r.get("title", ""),
                "markdown":        cleaned,
                "mpn_confirmed":   tier == "mpn_confirmed",
                "confidence_tier": tier,
            })
    return docs


def first_combined_search(llm_output: dict, is_oem: bool = False) -> list:
    """
    Query 1: Parallel Tavily + DuckDuckGo search.
    Combines official spec pages (Tavily) + marketplace listings (DuckDuckGo)
    using the LLM-generated "item specs" query.

    Strategy: Run both engines in parallel (Tavily first for quality, then DuckDuckGo
    for marketplace breadth). Combine tier-1 (MPN-confirmed) from both.
    """
    mpn_list   = [m for m in llm_output.get("mpn_oem_list", []) if m and "NO MPN" not in m.upper()]
    if not mpn_list:
        return []
    brand_list = llm_output.get("brand_list", []) if is_oem else []

    # QUOTA-AWARE ORDER: bare MPN query first — it is the proven workhorse
    # (4 MPN-confirmed docs vs 0 for the full query in validation). The full
    # structured query is only spent when the bare MPN comes back weak.
    simple_q = llm_output.get("search_query_simple") or mpn_list[0]
    docs_simple = _tavily_search(simple_q, mpn_list, brand_list)
    n_mpn_simple = sum(1 for d in docs_simple if d.get("mpn_confirmed"))

    docs_tavily: list = []
    if n_mpn_simple < 2 and llm_output["search_query"] != simple_q:
        # Bare MPN weak → spend the second call on the full structured query
        # (also supplies brand-tier docs for the fallback pool)
        docs_tavily = _tavily_search(llm_output["search_query"], mpn_list, brand_list)

    # Run DuckDuckGo in parallel (marketplace coverage)
    docs_ddg = fourth_duckduckgo_search(llm_output, is_oem=is_oem)

    # Combine: MPN-confirmed first, then others; deduplicate by URL
    combined = []
    seen_urls: set = set()

    for doc in docs_tavily + docs_simple + docs_ddg:
        if doc["url"] not in seen_urls:
            combined.append(doc)
            seen_urls.add(doc["url"])

    return combined


def second_combined_search(llm_output: dict, score_report: dict, is_oem: bool = False) -> list:
    """
    Query 2: Parallel Tavily + DuckDuckGo search.
    Uses "product description" keyword variant to target seller listings and
    manufacturer description pages. Combines both sources for exhaustive coverage.
    """
    mpn_list = [m for m in llm_output.get("mpn_oem_list", []) if m and "NO MPN" not in m.upper()]
    if not mpn_list:
        return []
    brand_list = llm_output.get("brand_list", []) if is_oem else []

    # QUERY DESIGN (validated with debug_queries.py):
    # Appending aspect names to the MPN ("735561102 hub bore finish") makes the
    # search engine match the English words and ignore the number — every result
    # was a generic how-to page with 0 MPN matches. Queries where the MPN
    # dominates are the only ones that find part-specific pages. So S2 keeps the
    # MPN as the anchor and adds a single strong part-type word.
    mpn = mpn_list[0]
    base = llm_output.get("search_query", "")
    base = re.sub(r'\bitem\s+specs?\b', "", base, flags=re.IGNORECASE).strip()
    base = re.sub(r'\b(?:product\s+)?specifications?\b', "", base, flags=re.IGNORECASE).strip()
    # Part type = last meaningful word of the base query (e.g. "wheel", "grille")
    part_words = [w for w in base.split() if w.lower() not in {mpn.lower(), *(b.lower() for b in brand_list)} and not w.isdigit()]
    part_type  = part_words[-1] if part_words else ""

    # Primary: quoted MPN + part type — exact-match pressure on the part number
    query_primary  = f'"{mpn}" {part_type}'.strip()
    # Fallback: brand + MPN + part type (spaced-MPN variant tested 0 usable docs)
    brand_word     = (brand_list or [""])[0]
    query_fallback = f"{brand_word} {mpn} {part_type} OEM".strip()

    # Run Tavily with primary query; if it returns nothing try fallback
    docs_tavily = _tavily_search(query_primary, mpn_list, brand_list)
    if not docs_tavily and query_fallback != query_primary:
        docs_tavily = _tavily_search(query_fallback, mpn_list, brand_list)

    # Run DuckDuckGo with primary query
    llm_output_copy = dict(llm_output)
    llm_output_copy["search_query"] = query_primary
    docs_ddg = fourth_duckduckgo_search(llm_output_copy, is_oem=is_oem)

    # Combine (dedup by URL)
    combined = []
    seen_urls = set()
    for doc in docs_tavily + docs_ddg:
        if doc["url"] not in seen_urls:
            combined.append(doc)
            seen_urls.add(doc["url"])
    return combined


def fourth_duckduckgo_search(llm_output: dict, is_oem: bool = False) -> list:
    """
    DuckDuckGo search using snippet-based results.
    Uses the base search query from the LLM but via DuckDuckGo's index (better for eBay/marketplace).

    Returns results in same format as Tavily: list of dicts with url, title, markdown, mpn_confirmed.
    """
    mpn_list   = [m for m in llm_output.get("mpn_oem_list", []) if m and "NO MPN" not in m.upper()]
    if not mpn_list:
        return []
    brand_list = llm_output.get("brand_list", []) if is_oem else []

    try:
        ddg = DuckDuckGoSearchResults(output_format="list")
        query = llm_output.get("search_query", "")
        # Simplify query for DuckDuckGo (remove "item specs" etc)
        query = re.sub(r'\b(?:item\s+specs?|product\s+(?:descriptions?|specifications?))\b', "", query, flags=re.IGNORECASE).strip()
        if not query:
            return []

        # Each result is a dict with "snippet", "title" and "link"
        results = ddg.run(query)
        docs = []

        for item in results:
            title   = item.get("title", "")
            url     = item.get("link", "")
            content = item.get("snippet", "")

            if not url.startswith("http"):
                continue
            # Skip eBay listings, same as in _tavily_search
            if re.search(r"ebay\.[a-z.]+/(?:itm|p)/", url):
                continue

            # Apply same MPN filter as Tavily
            mpn_ok = any(_normalize_text(m) in _normalize_text(content) or _normalize_text(m) in _normalize_text(url)
                        for m in mpn_list)
            brand_ok = (not brand_list) or any(_normalize_text(b) in _normalize_text(content) or _normalize_text(b) in _normalize_text(url)
                                               for b in brand_list)

            # Tier-1: MPN + brand
            # A snippet is one short line, so it is used as it is (no page cleaning)
            if mpn_ok and brand_ok and content.strip():
                docs.append({
                    "url": url,
                    "title": title,
                    "markdown": content,
                    "mpn_confirmed": True,
                    "confidence_tier": "mpn_confirmed",
                })
        return docs
    except Exception as e:
        # If DuckDuckGo fails, log it and continue with the Tavily results
        import logging
        logging.getLogger(__name__).warning("DuckDuckGo search error: %s", e)
        return []


_FITMENT_FIELDS = {
    "Year", "Make", "Model", "Trim", "Sub-Model",
    "Compatible Vehicles", "Fitment Type", "Compatibility",
    "Model Year", "Vehicle Type",
}


def third_combined_search(llm_output: dict, missing_keys: list, is_oem: bool = False) -> list:
    """
    Query 3: Parallel Tavily + DuckDuckGo search.
    Uses "product specification" keyword variant to target technical/catalog pages.
    Combines both sources for comprehensive spec database coverage.
    """
    mpn_list = [m for m in llm_output.get("mpn_oem_list", []) if m and "NO MPN" not in m.upper()]
    if not mpn_list:
        return []
    brand_list = llm_output.get("brand_list", []) if is_oem else []

    # QUERY DESIGN (validated with debug_queries.py):
    # Field-name keywords appended to the MPN found ZERO part-specific pages —
    # only generic spec tutorials. S3 instead searches marketplace/dismantler
    # inventory where OEM take-off parts are listed by bare part number, using
    # keywords different from S1 (bare MPN) and S2 (quoted MPN + part type).
    mpn  = mpn_list[0]
    base = llm_output.get("search_query", "")
    base = re.sub(r'\bitem\s+specs?\b', "", base, flags=re.IGNORECASE).strip()
    base = re.sub(r'\bproduct\s+description\b', "", base, flags=re.IGNORECASE).strip()
    base = re.sub(r'\b(?:product\s+)?specifications?\b', "", base, flags=re.IGNORECASE).strip()

    # Primary: MPN + brand + "genuine part" — tested best S3 variant
    # (2 MPN docs + 3 brand docs vs 1 for "original used")
    brand_word     = (brand_list or [""])[0]
    query_primary  = f"{mpn} {brand_word} genuine part".strip()
    # Fallback: MPN + "original used" — dismantler/take-off listings
    query_fallback = f"{mpn} original used".strip()

    # Run Tavily; fallback to broader query if empty
    docs_tavily = _tavily_search(query_primary, mpn_list, brand_list)
    if not docs_tavily and query_fallback != query_primary:
        docs_tavily = _tavily_search(query_fallback, mpn_list, brand_list)
    query = query_primary  # for DuckDuckGo

    # Run DuckDuckGo with primary query
    llm_output_copy = dict(llm_output)
    llm_output_copy["search_query"] = query
    docs_ddg = fourth_duckduckgo_search(llm_output_copy, is_oem=is_oem)

    # Combine (dedup by URL)
    combined = []
    seen_urls = set()
    for doc in docs_tavily + docs_ddg:
        if doc["url"] not in seen_urls:
            combined.append(doc)
            seen_urls.add(doc["url"])
    return combined


def _extract_fitment_from_docs(docs: list, brand_list: list = None) -> dict:
    """
    Extract Year, Make, and Model from accepted Tavily docs using regex.

    Fitment fields are often absent from item_specs for accessory categories
    (Grilles, Covers, Trim Pieces etc.) because the eBay aspect schema for those
    categories doesn't include them.  But they ARE critical for eBay Motors title
    SEO — "2011-2014 Porsche Cayenne" in the title drives fitment search traffic.

    brand_list: known brands for this part (e.g. ['Porsche']). If a brand is also
    a vehicle make, it is searched first — this prevents unrelated "related product"
    lines on reference pages from contaminating Make/Year/Model extraction.
    """
    combined = "\n".join(d.get("markdown", "") for d in docs)
    found: dict = {}

    # ── Make — brand-matching makes are searched first ────────────────────────
    # Without this anchoring, a reference page that mentions "Toyota Tundra" in
    # a related-items section would be picked before "Porsche" if Toyota appears
    # earlier in _COMMON_MAKES.
    brand_lowers = {b.lower() for b in (brand_list or [])}
    brand_makes  = [m for m in _COMMON_MAKES if m.lower() in brand_lowers]
    other_makes  = [m for m in _COMMON_MAKES if m.lower() not in brand_lowers]
    make_search_order = brand_makes + other_makes

    for make in make_search_order:
        if re.search(rf'\b{re.escape(make)}\b', combined, re.IGNORECASE):
            found["Make"] = make
            break

    # ── Year (normalise short form "2011-14" → "2011-2014") ──────────────────
    # Prefer a year range found on the same line as the confirmed Make.
    year_pat  = r'\b((19|20)\d{2})\s*[-–]\s*((19|20)?\d{2})\b'
    m = None
    if found.get("Make"):
        make_esc = re.escape(found["Make"])
        # Same-line year range: Make ... YYYY-YY  OR  YYYY-YY ... Make
        m = re.search(
            rf'(?:{make_esc}[^\n]*{year_pat}|{year_pat}[^\n]*{make_esc})',
            combined, re.IGNORECASE,
        )
        # Groups shift depending on which alternative matched
        if m:
            # Try to extract year from whichever group has a 4-digit year
            g1, g3, g4, g6 = m.group(1), m.group(3), m.group(4), m.group(6)
            if g1 and re.match(r'(19|20)\d{2}', g1):
                y1, y2raw = g1, g3
            else:
                y1, y2raw = g4, g6
    if not m:
        # Exclude "YYYY - present day" patterns — these are generation ranges, not fitment years
        combined_no_present = re.sub(r'\b(19|20)\d{2}\s*[-–]\s*present\b', '', combined, flags=re.IGNORECASE)
        m = re.search(year_pat, combined_no_present)
        if m:
            y1, y2raw = m.group(1), m.group(3)
    if m and y1:
        y2 = (y1[:2] + y2raw) if len(y2raw) == 2 else y2raw
        found["Year"] = f"{y1}-{y2}"
    # NOTE: standalone single years are deliberately NOT extracted from docs.
    # Reference pages mention many years (intro year, review years, catalogue
    # years, sibling-part fitment years) and each debug run grabbed a different
    # wrong one (1957 / 2020 / 2023 / 2008). Only a year RANGE on the same line
    # as the confirmed Make is reliable enough to inject. If no range is found,
    # leave Year empty — a missing year is better than a wrong one.

    # ── Model (word after Make on the SAME line — no newline crossing) ──────────
    if found.get("Make"):
        _skip_words = {
            "parts", "genuine", "oem", "new", "used", "front", "rear", "left",
            "right", "for", "fits", "fit", "the", "a", "an", "and", "or", "with",
            "grille", "bumper", "panel", "cover", "guard", "bracket",
            "turbo", "sport", "limited", "base", "edition", "select", "please",
            "group", "vehicle", "compatible", "compatibility", "information",
        }
        make_esc = re.escape(found["Make"])
        # [ \t]+ instead of \s+ prevents crossing newlines (avoids "porsche\nFits" → Model=Fits).
        # Optionally skip one chassis/generation code (2-5 alphanumeric chars) before model name.
        m3 = re.search(
            rf'\b{make_esc}[ \t]+(?:[A-Z0-9]{{2,5}}[ \t]+)?([A-Z][a-z]{{2,}})\b',
            combined, re.IGNORECASE,
        )
        if m3:
            candidate = m3.group(1)
            if candidate.lower() not in _skip_words:
                found["Model"] = candidate

    return found


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 5b — Doc ranking + cross-doc deduplication
# ══════════════════════════════════════════════════════════════════════════════

def _rank_docs(docs: list, missing_targets: list, seen_urls: set, max_docs: int = 3) -> list:
    """
    1. Skip URLs already used in a previous search (cross-search dedup).
    2. Score each doc by how many missing aspect name keywords appear in its content.
       More missing fields covered → higher priority → LLM sees the most relevant pages.
    3. Return top max_docs by score.
    """
    scored = []
    for doc in docs:
        url = doc.get("url", "")
        if url in seen_urls:
            continue
        content = doc.get("markdown", "").lower()
        # Count missing target coverage: split each aspect name into keywords and
        # check how many appear in the page (e.g. "Lighting Technology" → "lighting", "technology")
        score = sum(
            1 for target in missing_targets
            if any(
                kw in content
                for kw in re.split(r"[\s/]+", target.lower())
                if len(kw) > 3
            )
        )
        # MPN-confirmed docs always outrank brand-only docs regardless of keyword score.
        # Without this bonus a brand page with generic wheel vocabulary beats the exact
        # OEM part page that has the actual spec values we need.
        if doc.get("mpn_confirmed"):
            score += 1000
        scored.append((score, doc))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [doc for _, doc in scored[:max_docs]]


def _dedup_across_docs(docs: list) -> list:
    """
    Cross-document line deduplication.
    If the exact same line already appeared in an earlier doc, strip it from
    later docs — avoids sending repeated content to the LLM and wastes tokens.
    Keeps document structure intact (only removes duplicate lines, not whole docs).
    """
    global_seen: set = set()
    result = []
    for doc in docs:
        unique_lines = []
        for line in doc["markdown"].splitlines():
            fp = line.lower().strip()
            if fp and len(fp) > 4 and fp not in global_seen:
                global_seen.add(fp)
                unique_lines.append(line)
        if unique_lines:
            result.append({**doc, "markdown": "\n".join(unique_lines)})
    return result


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 6 — Fill missing specs via LLM
# ══════════════════════════════════════════════════════════════════════════════

# Per-field hints: definition + representative allowed values.
# Used to guide the LLM when reference sources use different label names.
_FIELD_HINTS: dict[str, dict] = {
    # ── Wheels ────────────────────────────────────────────────────────────────
    "Rim Diameter": {
        "definition": "Diameter of the wheel/rim in inches (the number after 'x' in size notation like 6.5Jx16)",
        "format": "number + unit, e.g. '16 in' or '17 in'",
        "examples": ["14 in", "15 in", "16 in", "17 in", "18 in", "19 in", "20 in"],
    },
    "Rim Width": {
        "definition": "Width of the rim in inches (the number before 'x' in size notation, J = standard flange)",
        "format": "number + J suffix, e.g. '6.5J' or '7J'",
        "examples": ["5.5J", "6J", "6.5J", "7J", "7.5J", "8J", "8.5J", "9J"],
    },
    "Wheel Size": {
        "definition": "Combined size notation Width x Diameter, e.g. '6.5Jx16'",
        "format": "'WIDTHJxDIAMETER', e.g. '6.5Jx16'",
        "examples": ["6Jx15", "6.5Jx16", "7Jx17", "7.5Jx18", "8Jx19"],
    },
    "Offset": {
        "definition": "Distance from wheel centreline to mounting face in mm, expressed as ET value",
        "format": "'ETxx' e.g. 'ET39' or 'ET45'",
        "examples": ["ET25", "ET30", "ET35", "ET38", "ET39", "ET40", "ET45", "ET50"],
    },
    "Bolt Pattern": {
        "definition": "Number of studs x pitch circle diameter, e.g. '5x98' or '4x100'",
        "format": "'NxMM' e.g. '5x98'",
        "examples": ["4x98", "4x100", "4x108", "5x98", "5x100", "5x108", "5x112", "5x114.3", "5x120"],
    },
    "Hub Bore": {
        "definition": "Central bore diameter of the wheel in mm — must match vehicle hub to avoid vibration",
        "format": "number + mm, e.g. '58.1 mm'",
        "examples": ["54.1 mm", "56.6 mm", "57.1 mm", "58.1 mm", "60.1 mm", "63.4 mm", "65.1 mm", "67.1 mm"],
        "note": "For OEM wheels Hub Bore is fixed per vehicle platform (Fiat 500 = 58.1 mm; VW Golf = 57.1 mm). Use if confirmed in reference or well-established for the vehicle.",
    },
    "Number of Studs": {
        "definition": "Count of wheel bolts/nuts — first digit of Bolt Pattern",
        "format": "integer string, e.g. '4' or '5'",
        "examples": ["3", "4", "5", "6", "8"],
    },
    "Wheel Material": {
        "definition": "The physical substrate the wheel is made from",
        "format": "single word",
        "examples": ["Aluminium", "Alloy", "Steel", "Carbon Fibre"],
    },
    "Wheel Style": {
        "definition": "Visual design type of the wheel",
        "format": "short phrase",
        "examples": ["5 Spoke", "6 Spoke", "7 Spoke", "8 Spoke", "10 Spoke", "Multi Spoke", "Split Spoke", "Mesh", "Turbine", "Star"],
    },
    "Wheel Construction": {
        "definition": "How the wheel is manufactured",
        "format": "short phrase",
        "examples": ["Cast", "Forged", "Flow Formed", "2-Piece", "3-Piece", "Multi-Piece"],
    },
    "Finish": {
        "definition": "Surface coating/treatment — NOT the material itself. 'Plastic' is a material, not a finish.",
        "format": "short phrase",
        "examples": ["Silver", "Polished", "Chrome", "Gloss Black", "Matte Black", "Matt Black", "Anthracite", "Gunmetal", "Bronze", "Gold", "Painted", "Primer", "Unpainted", "Diamond Cut", "Powder Coated", "Satin Black", "Textured Black"],
    },
    "Color": {
        "definition": "Dominant colour of the wheel",
        "format": "colour name",
        "examples": ["Silver", "Black", "White", "Gunmetal", "Anthracite", "Bronze", "Gold", "Chrome"],
    },
    "Quantity": {
        "definition": "Number of wheels/rims in this listing",
        "format": "integer string",
        "examples": ["1", "2", "4"],
    },
    "Items Included": {
        "definition": "What is physically in the box/kit",
        "format": "short description",
        "examples": ["Wheel Only", "Wheel with Centre Cap", "Wheel with Tyre", "Set of 4 Wheels"],
        "note": "If reference says '1 wheel', 'sold individually', 'price per wheel', or 'single wheel' → use 'Wheel Only'. Default to 'Wheel Only' for single alloy wheel listings unless kit/set is explicitly mentioned.",
    },
    # ── Body parts ───────────────────────────────────────────────────────────
    "Placement on Vehicle": {
        "definition": "Which side/position of the vehicle this part mounts on",
        "format": "one of the listed values only — do NOT include part names here",
        "examples": ["Front", "Rear", "Left", "Right", "Driver Side", "Passenger Side", "Upper", "Lower", "Inner", "Outer", "Front Left", "Front Right", "Rear Left", "Rear Right"],
    },
    "Surface Finish": {
        "definition": "Surface treatment of a body panel",
        "examples": ["Primed", "Painted", "Unpainted", "Chrome", "Gloss Black", "Textured"],
    },
    "Material": {
        "definition": "The substrate the part is made from",
        "examples": ["Plastic", "Steel", "Aluminium", "ABS", "Polypropylene", "Carbon Fibre", "Fibreglass"],
    },
    # ── Brakes ───────────────────────────────────────────────────────────────
    "Brake Type": {
        "examples": ["Disc", "Drum", "Solid", "Vented", "Cross-Drilled", "Slotted"],
    },
    # ── General ──────────────────────────────────────────────────────────────
    "Warranty": {
        "definition": "Manufacturer/seller warranty period",
        "format": "duration string",
        "examples": ["No Warranty", "1 Month", "3 Months", "6 Months", "12 Months", "1 Year", "2 Years"],
    },
    "Number of Pieces": {
        "definition": "How many individual pieces are in this listing",
        "format": "integer string — ONLY if explicitly stated in reference",
        "examples": ["1", "2", "4"],
    },
}


def _prepare_schema(aspect_df: pd.DataFrame, missing_targets: list) -> dict:
    df = aspect_df.copy()
    df.columns = [c.strip().lower() for c in df.columns]
    fmt_map = {"numeric": "number", "date": "date", "text": "text"}
    buckets: dict = {}
    hints: dict   = {}

    for row in df.itertuples(index=False):
        name = getattr(row, "aspectname", None)
        if not name or name not in missing_targets:
            continue
        fmt    = fmt_map.get(str(getattr(row, "expected_format", "Text")).strip().lower(), "text")
        multi  = str(getattr(row, "allow_multiple", "One")).strip().lower() == "many"
        key    = fmt + ("_multi" if multi else "_single")
        buckets.setdefault(key, []).append(name)
        if name in _FIELD_HINTS:
            hints[name] = _FIELD_HINTS[name]

    return {"schema": buckets, "field_hints": hints}


_FILL_SYSTEM = """You are an Expert eBay Automotive Data Specialist.

### PRIMARY TASK:
Fill ONLY the keys listed in 'Target Schema' by reading 'Reference Knowledge'.
The 'Existing Product Data' (title + current specs) is the ground truth for THIS product.
Use it to anchor every decision below.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RULE 0 — SOURCE TRUST HIERARCHY (read before everything else)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Each reference source is tagged with a confidence tier:

  [MPN CONFIRMED — HIGH CONFIDENCE]
    The source's content or URL contains this product's exact MPN.
    This is the ONLY reliable source for dimensional specs (offset, diameter,
    bore, bolt pattern, width, etc.).
    → Use these values WITHOUT qualification.

  [BRAND+SPECS MATCH — MEDIUM CONFIDENCE]
    The source mentions the brand and automotive spec terms, but the MPN was
    NOT found. This source may describe a DIFFERENT variant of the same part
    (e.g. an aftermarket replacement with a different offset, a different trim
    level, or a sibling part number).
    → Use these values ONLY for fields that MPN-confirmed sources leave empty.
    → NEVER use a MEDIUM CONFIDENCE value to override or fill a field that
      an MPN-confirmed source already populated.
    → If the MEDIUM value contradicts an MPN-confirmed value → discard it.

WHY THIS MATTERS:
  Example — OEM alloy wheel MPN 735561102 has offset ET39.
  An aftermarket replacement for the same car (different brand) has offset ET35.
  Both pages mention "Fiat" and "offset". If you take ET35 from the aftermarket
  page you contaminate the OEM listing with wrong specs. Always trust MPN first.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RULE 1 — ANCHOR TO EXISTING DATA (most important rule)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Before extracting ANY value, read the Existing Product Data to establish:
  • Which SIDE  this part is for (Right/Left/Driver/Passenger/Front/Rear or unspecified)
  • Which BRAND this part belongs to
  • The specific MPN(s) already confirmed for this part

Reference pages often cover MULTIPLE variants on the same page
(both sides, multiple model years, left+right kits, etc.).
You MUST filter every extracted value through the lens of the existing data.
If the reference page has values for both Left and Right, only take the values
that match what the Existing Product Data says — discard the other side entirely.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RULE 2 — MPN / OEM VARIANT FILTERING
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Reference pages frequently list MPNs for both sides, e.g.:
  "Left: ABC-123  |  Right: XYZ-789"
Steps:
  a. Check existing specs for a confirmed MPN — that is the product's MPN.
  b. If the reference attributes that confirmed MPN to one specific side,
     that side is the truth for this product.
  c. Only extract the MPN(s) that belong to the SAME side / variant.
  d. DISCARD MPNs labelled for the opposite side or a different variant.
  e. If you cannot determine which MPN belongs to which side → output null.

  OEM PART NUMBER POSITION ENCODING (decode side from MPN digits):

  German OEM — Porsche, VW, Audi, Skoda, BMW, Mini, Mercedes, Opel:
    Last digit 1 = Right side (Beifahrerseite / Passenger side in LHD)
    Last digit 2 = Left side  (Fahrerseite   / Driver side in LHD)
    Example: 95850568211 ends in 1 → Right / Passenger Side
    Example: 95850568212 ends in 2 → Left  / Driver Side

  Japanese OEM — Toyota, Lexus, Honda, Nissan, Subaru:
    Letter suffix R = Right side, L = Left side
    Example: 53102-12345-R → Right, 53102-12345-L → Left

  US OEM — Ford, GM, Chevrolet, Chrysler, Dodge, Jeep:
    No consistent digit encoding — determine side from text labels only.

  HOW TO USE: look up the confirmed MPN's last digit (German/European parts)
  or suffix (Japanese parts). That tells you which side applies to this product.
  Use it to select only that side's data from the reference page.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RULE 3 — PLACEMENT ON VEHICLE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  • Use the existing title/specs as the definitive placement source.
  • If existing data says "Right", do NOT add "Left" or "Left, Right" even if
    the reference page lists both.
  • If existing data is ambiguous (no side mentioned) AND reference only lists
    a pair/kit → output null for placement (safer than guessing).
  • Valid placement values ONLY: Front, Rear, Left, Right, Driver Side,
    Passenger Side, Upper, Lower, Inner, Outer.
    DO NOT include part names (e.g. "Bumper", "Grille", "Hood") as placement values —
    part names describe WHAT the item is, not WHERE it goes on the vehicle.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RULE 4 — REJECT CONTRADICTIONS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
If a value from the reference CONTRADICTS the existing data → output null.
Examples of contradictions to reject:
  • Reference says "Used" but existing says "New"
  • Reference says "Left" but existing title says "Right"
  • Reference MPN does not match the confirmed MPN in existing specs

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RULE 5 — GENERAL EXTRACTION STANDARDS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  • Output ONLY keys from 'Target Schema'. Skip any key you cannot find with confidence.
  • Semantic match: reference may use different labels (e.g. "Housing Colour" = "Housing Color").
  • ALWAYS translate values to ENGLISH — reference pages may be in Italian, German,
    Hungarian, etc. eBay item specifics must be English:
      Argento → Silver | Nero → Black | Alluminio → Aluminium | Grigio → Grey
      Silber → Silver | Schwarz → Black | Ezüst → Silver | Usato → Used | Nuovo → New
  • Add units to numeric values (e.g. "15 in", "5 mm").
  • Clean MPNs: strip brand prefix (e.g. "Porsche 95563116300" → "95563116300").
  • Deduplicate list values.
  • Low confidence → skip (null), never guess.

  FINISH vs MATERIAL — these are different fields, do not confuse them:
    • "Finish" = the SURFACE TREATMENT / COATING: Chrome, Gloss Black, Matte Black,
      Painted, Unpainted (primed), Textured Black, Polished, Brushed, Powder Coated.
    • "Material" = the SUBSTRATE: Plastic, Steel, Aluminum, Carbon Fiber, ABS.
    • "Plastic" is a Material — NEVER output it as the Finish value.
    • If you cannot find a surface treatment in the reference, output null for Finish.

  NUMBER OF PIECES — only fill if the reference EXPLICITLY states a quantity:
    • Valid: "Sold as 1 piece", "Kit includes 2 brackets", "set of 4", "qty: 1".
    • NOT valid: inferring "1" because it's a single part number. That is a guess.
    • If the reference does not explicitly state a package count, output null.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RULE 6 — OE/OEM PART NUMBERS ARE GROUND TRUTH
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  • OE/OEM numbers in Existing Product Data come directly from the manufacturer's
    listing — they are the most authoritative source. Never truncate or replace them.
  • If a reference page shows a shorter/incomplete form (e.g. "958.505.682." instead
    of "958.505.682.11"), the COMPLETE form in item_specs is correct — trust it.
  • If OE/OEM Part Number already has values in item_specs, do NOT output this key
    unless you are adding a NEW complete cross-reference number not already present.
  • Treat "Other Part Number" values in item_specs as descriptive text from the seller —
    extract only the alphanumeric part number component, discard prefix words like
    "NEW ORIGINAL", "OEM", "GENUINE" etc. that precede the actual number.

### SCHEMA LEGEND:
- text_single   → return a single string
- text_multi    → return a list of strings
- number_single → return a number only

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RULE 7 — VEHICLE PLATFORM KNOWLEDGE (well-established specs only)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Some specs are fixed per vehicle platform and DO NOT vary between individual parts.
You MAY use general automotive knowledge for these ONLY when:
  (a) The field is in the Target Schema, AND
  (b) No reference source mentions the value, AND
  (c) You are highly confident for this specific Make + Model combination.

Platform-fixed specs where this applies:
  • Hub Bore     — fixed per vehicle platform (e.g. Fiat 500 = 58.1 mm, VW Golf = 57.1 mm)
  • Bolt Pattern — fixed per vehicle platform. BE PRECISE about model variants:
      Fiat 500 (standard) = 4x98 | Fiat 500L / 500X = 5x98 | VW Golf = 5x112
      If the reference states a bolt/stud count, TRUST THE REFERENCE over general
      knowledge — the MPN may belong to a variant (500L wheel ≠ 500 wheel).
  • Number of Studs — same as bolt pattern stud count

For ALL other fields (Finish, Wheel Style, Color, Offset, etc.) → reference-only, never guess.
"""

_FILL_HUMAN = """Existing Product Data (ground truth — anchor every decision to this):
Title: {title}
Current Specs: {existing_specs}

Target Schema (keys to fill):
{schema}

Field Definitions & Allowed Values (use these to match reference content to the correct field):
{field_hints}

Reference Knowledge (filter through existing data before using):
{context}

Return a flat JSON object with ONLY the confidently matched keys:"""


def fill_missing_specs(main_dict: dict, docs: list, aspect_df: pd.DataFrame, llm) -> dict:
    specs = main_dict.setdefault("item_specs", {})

    # Pre-populate OE/OEM Part Number from the listing's Reference OE/OEM Number field.
    # This prevents the LLM from picking a sibling/wrong part number from Tavily results.
    # The listing's own data is always the most authoritative source for OE numbers.
    if not specs.get("OE/OEM Part Number"):
        ref_key = next(
            (k for k in specs if "reference oe" in k.lower() or "reference oem" in k.lower()),
            None,
        )
        if ref_key:
            ref_val = str(specs[ref_key]).strip()
            oe_parts = [p.strip() for p in re.split(r"\s+", ref_val) if _is_valid_mpn(p.strip())]
            if oe_parts:
                specs["OE/OEM Part Number"] = oe_parts

    missing = get_missing_or_junk_keys(main_dict, aspect_df)
    if not missing:
        return main_dict

    schema_result = _prepare_schema(aspect_df, missing)
    if not schema_result or not schema_result.get("schema"):
        return main_dict
    schema      = schema_result["schema"]
    field_hints = schema_result.get("field_hints", {})

    def _doc_header(d: dict, idx: int) -> str:
        if d.get("mpn_confirmed"):
            label = "MPN CONFIRMED — HIGH CONFIDENCE (specs are for this exact part)"
        else:
            label = "BRAND+SPECS MATCH — MEDIUM CONFIDENCE (use only if no MPN-confirmed source has this field)"
        return f"[SOURCE {idx} — {label}]\nURL: {d['url']}"

    context = "\n".join(
        f"{_doc_header(d, i+1)}\n{d['markdown']}\n{'─'*40}"
        for i, d in enumerate(docs)
    )
    if not context.strip():
        context = "(no reference sources found — use vehicle platform knowledge only for platform-fixed fields)"

    chain = ChatPromptTemplate.from_messages([
        ("system", _FILL_SYSTEM),
        ("human",  _FILL_HUMAN),
    ]) | llm | JsonOutputParser()

    existing_specs = {
        k: v for k, v in main_dict.get("item_specs", {}).items()
        if v and str(v).strip().lower() not in {"", "does not apply", "n/a", "none", "unknown", "-"}
    }

    try:
        found = chain.invoke({
            "title":          main_dict.get("title", ""),
            "existing_specs": json.dumps(existing_specs, ensure_ascii=False, indent=2),
            "schema":         json.dumps(schema, indent=2),
            "field_hints":    json.dumps(field_hints, ensure_ascii=False, indent=2) if field_hints else "(no hints available)",
            "context":        context,
        })
        if found:
            # Drop None AND empty values ([], "", {}) — LLM returns these when it
            # can't find a value; storing them pollutes item_specs and fools
            # downstream consumers into treating the field as filled
            # Only accept fields that were missing, so the LLM can never
            # overwrite a value the seller already filled.
            found_clean = {
                k: v for k, v in found.items()
                if k in missing and v is not None and (not isinstance(v, (list, str, dict)) or len(v) > 0)
            }
            if found_clean:
                main_dict.get("item_specs", {}).update(found_clean)
    except Exception as _fill_err:
        import logging
        logging.getLogger(__name__).warning("fill_missing_specs LLM error: %s", _fill_err)

    return main_dict


# ══════════════════════════════════════════════════════════════════════════════
# PHASE 7 — Title & description optimization
# ══════════════════════════════════════════════════════════════════════════════

_TITLE_SYSTEM = """eBay Motors title optimizer. Apply strictly.

FORMULA depends on whether the part is OEM or aftermarket (see VeRO rule below):
  OEM (Brand == Make):         {{Brand}} {{Part}} {{Position}} {{Year}} {{Make}} {{Model}} {{MPN}}
  Aftermarket (Brand != Make): {{Brand}} {{Part}} {{Position}} for {{Year}} {{Make}} {{Model}} {{MPN}}

- Position: only if side-specific (Left/Right/Front/Rear); omit for central parts
- Trim/Engine: only if fitment depends on it (e.g. Raptor, 5.0L V8)
- Color/Material: include only if SKU-defining; otherwise omit
- Wheel Size + Offset: for wheel/rim/alloy listings include size (e.g. 6.5Jx16) and offset (e.g. ET39) — these are SKU-defining specs buyers search by
- MPN: ALWAYS include — it is the product's unique identifier and the backbone of search
- TRUNCATION ORDER — apply ONLY when title would exceed 80 chars (tightest-to-loosest):
  1. Compress year range (2006-2013 → 06-13)
  2. Abbreviate Position (Driver Side → DS, Passenger Side → PS, Front → Fr, Rear → Rr)
  3. Drop Color/Material
  4. Drop Trim/Engine
  If title fits in 80 chars WITHOUT compressing, use full 4-digit years and full position words.
  NEVER drop: Brand, Part, Year, Make, Model, MPN

VeRO "for" RULE — DECIDE BEFORE WRITING:
Step 1: Compare the Brand field to the Make field (case-insensitive).
Step 2a: Brand == Make (SAME — e.g. Brand=Fiat, Make=Fiat) → OEM part.
  Use the OEM formula — no "for" keyword, but INCLUDE Make+Model together as fitment:
    {{Brand}} {{Part}} {{Position}} {{Year}} {{Make}} {{Model}} {{MPN}}
  Correct:   "Fiat Alloy Wheel 6.5Jx16 ET39 Fiat 500 735561102"
  Correct:   "Porsche Bumper Grille 2011-2014 Porsche Cayenne 95850568211"
  WRONG:     "Fiat Alloy Wheel 6.5Jx16 ET39 for 500 735561102"  ← "for" implies aftermarket
  WRONG:     "Fiat Alloy Wheel 6.5Jx16 ET39 500 735561102"  ← missing Make, buyer can't identify car
  Rule: Brand appears as part brand (start), Make+Model appear together as fitment (end).
  Never drop Make — it is required so buyers can identify which car the part fits.
Step 2b: Brand != Make (DIFFERENT — e.g. Brand=CEP, Make=Honda) → aftermarket.
  Use the aftermarket formula — "for" is REQUIRED:
    {{Brand}} {{Part}} {{Position}} for {{Year}} {{Make}} {{Model}} {{MPN}}
  Correct:   "CEP Front Bumper for 1990-1991 Honda CRX SI5346"
  Omitting "for" falsely implies OEM origin — that is a VeRO violation.

CAPITALISATION:
- Title Case for all common words.
- Brand names: copy the EXACT capitalisation from the Brand field or from the
  original title — do not alter it. If original says "BMW" keep "BMW"; if it
  says "CEP" keep "CEP"; if it says "Max Advanced Brakes" keep that casing.
  The LLM must NOT apply its own guess — the source data is the authority.
- Allowed ALL-CAPS for technical abbreviations: ABS, ECU, PCM, TCM, VIN,
  LH, RH, NOS, OE, NIB, VTG, OEM, AC, LED, HID.
- All other common nouns/adjectives: Title Case only — no random shouting.

HARD LIMITS:
- Max 80 chars (strict). Ideal 60-80.

FORBIDDEN:
- Keyword stuffing / repeated words / duplicate vehicle names
- Symbols: * ! & # @ ^ % === L@@K
- Phrases: Free Shipping, Cheap, WOW, Must See, L@@K
- Short-form abbreviations for common words: w/, w/o, blk, frt, rr — spell out fully
- Superlatives, contact info, URLs, HTML

PRIORITY (tight space): 1.Brand 2.Part 3.Position 4.Year 5.Make 6.Model 7.MPN

Return ONLY the title string. No quotes, no explanation."""

_DESC_SYSTEM = """eBay Motors auto parts description writer. Follow all rules strictly.

STRUCTURE — write exactly these sections using the ALL-CAPS headings shown.
Do NOT number the sections. Do NOT add any other headings.

PART OVERVIEW
One sentence: Brand + Part name + OEM or aftermarket status + key fitment.
OEM vs aftermarket: compare Brand field to Make field (case-insensitive).
  Same (e.g. Brand=Fiat, Make=Fiat) → "New, genuine OEM"
  Different (e.g. Brand=CEP, Make=Honda) → "New, aftermarket replacement"
  Brand missing → do NOT write "genuine", "OEM" or "aftermarket" anywhere
Example: "Genuine Porsche Front Right Bumper Outer Grille, 2011-2014 Cayenne (958), OEM part 95850568211."

FITMENT
Fitment is the #1 buying decision for auto parts buyers.
- Write "Fits:" followed by year range / make / model / trim / engine
- ONLY use year data confirmed in the item specs — do NOT invent or estimate a year range from general knowledge
- If Year is absent from specs, write only Make + Model (omit year entirely rather than guessing)
- Use sub-bullets ONLY when different trims or engine variants require separate lines; do NOT split a single year range into sub-ranges — one continuous range stays on one line
- Convert ANY negative exclusion ("Won't fit X", "Except X") into a positive statement of what it DOES fit
- State a specific incompatibility ONLY if it is critical and you can name it precisely

SPECIFICATIONS
Bullet list using "-". Include ONLY these part spec fields (if present in item specs):
- Manufacturer Part Number (MPN)
- OE/OEM Part Number (cross-reference numbers)
- Type / Part Name
- Rim Diameter
- Rim Width
- Wheel Size
- Offset
- Bolt Pattern
- Hub Bore
- Number of Studs
- Wheel Material
- Wheel Style
- Wheel Construction
- Finish / Color
- Placement on Vehicle (Front / Rear / Left / Right)
- Quantity / Number of Pieces (ONLY if key is present with a real value)

CRITICAL: if a field is absent from the specs, omit its bullet entirely.
Do NOT write "not available", "N/A", "unknown", or any placeholder — silence is correct.

DO NOT include in SPECIFICATIONS:
- Make, Model, Year, Trim — those belong in FITMENT only
- Country of Origin, UPC, Manufacturer — administrative data, buyers don't need it
- Other Part Number — seller freetext, often garbage
- Chassis Code — belongs in FITMENT only

CONDITION
- New: state "New, genuine OEM" or "New, aftermarket replacement"
- Used: give mileage, visible wear description, and any defects honestly
- Refurbished: describe what was done

WHAT'S INCLUDED
HARD RULE: only write this section if the literal key "Number of Pieces" is present in the specs
with a real numeric value (1, 2, 4, etc.). There are NO exceptions.
- Present with numeric value: "Package includes [N] piece(s)." or describe kit contents.
- NOT present (the common case): skip the heading and write absolutely nothing — not even "1 piece".
DO NOT infer quantity from the part name, category, or any other source. Silence is required.

RETURNS
One sentence only.
- If item specs include a "Warranty" field with a specific period, state it: "Backed by a [X]-month warranty."
- If no warranty spec is present, write exactly: "Covered by eBay Money Back Guarantee — returns accepted."
Do NOT invent a warranty period that isn't in the item specs.

INSTALLATION
One sentence on difficulty level only. Examples:
- "Direct bolt-on replacement — no modifications required."
- "Professional installation recommended."
Do NOT include step-by-step instructions.

CONTENT RULES:
- 200-500 words total; mobile-friendly short paragraphs (mechanics read on phones)
- Factual only — item specs are the source of truth; do NOT invent specs
- Plain text ONLY — no HTML, no JavaScript, no iframes, no markdown bold/italic
- No contact info (phone, email, URLs); "contact via eBay Messages" is the only allowed reference
- NO VIN verification offers — NEVER write "provide your VIN" or "message us your VIN"
  Replace with the concrete fitment statement already in the FITMENT section
- No off-platform contact requests: "contact us", "send us", "provide us" for any purpose
- No vague filler: "to ensure exact fitment, compare part numbers", "consult a professional",
  "as pictured", "see photos", "item as described", "good condition"
- No external links (no Shopify, Amazon, Instagram, manufacturer websites)
- No fixed-width tables
- No superlatives: best, finest, greatest, amazing, premium grade, top quality
- No time-sensitive words: new arrival, just listed, latest model, next-generation
- No promo text: free shipping, cheapest, limited time, must see, act now
- Fix ALL flagged issues — do not keep any banned language in output

Return ONLY the description text. No JSON, no explanation."""


_COMMON_MAKES = [
    "Honda", "Toyota", "Ford", "Chevrolet", "Chevy", "Dodge", "BMW",
    "Mercedes", "Audi", "Volkswagen", "VW", "Nissan", "Mazda", "Subaru",
    "Mitsubishi", "Jeep", "Ram", "GMC", "Pontiac", "Buick", "Cadillac",
    "Chrysler", "Hyundai", "Kia", "Lexus", "Acura", "Infiniti", "Tesla",
    "Porsche", "Ferrari", "Lamborghini", "Maserati", "Alfa Romeo", "Volvo",
    "Saab", "Saturn", "Oldsmobile", "Mercury", "Lincoln", "Land Rover",
    "Range Rover", "Jaguar", "Bentley", "Rolls Royce", "Mini", "Fiat",
    "Peugeot", "Renault", "Citroen", "Seat", "Skoda", "Opel",
]

def _extract_from_title(title: str) -> dict:
    """
    Extract fitment and part metadata from the raw listing title.
    Title is the highest-priority source — seller's own words about fitment.
    """
    found = {}

    # 4-digit year range: "1987-1991"
    m = re.search(r'\b((?:19|20)\d{2})[–\-]((?:19|20)\d{2})\b', title)
    if m:
        found["Year"] = f"{m.group(1)}-{m.group(2)}"
    else:
        # 2-digit year range: "87-91"
        m2 = re.search(r'\b([6-9]\d|[0-2]\d)-([6-9]\d|[0-2]\d)\b', title)
        if m2:
            y1, y2 = int(m2.group(1)), int(m2.group(2))
            y1f = ("19" if y1 >= 60 else "20") + str(y1).zfill(2)
            y2f = ("19" if y2 >= 60 else "20") + str(y2).zfill(2)
            found["Year"] = f"{y1f}-{y2f}"
        else:
            years = [int(y) for y in re.findall(r'\b((?:19|20)\d{2})\b', title)]
            if years:
                first, last = min(years), max(years)
                # Years listed one by one: "2006 2007 2008" -> "2006-2008"
                if last > first and set(years) == set(range(first, last + 1)):
                    found["Year"] = f"{first}-{last}"
                else:
                    found["Year"] = str(years[0])

    # Make
    for make in _COMMON_MAKES:
        if re.search(rf'\b{re.escape(make)}\b', title, re.IGNORECASE):
            found["Make"] = make
            break

    # Model — word/code immediately after Make.
    # Handles: numeric (500, 911), alphanumeric (CRX, M3, F-150), mixed-case (Civic, Camry).
    if found.get("Make"):
        _skip = {
            "parts", "genuine", "oem", "new", "used", "front", "rear", "left",
            "right", "for", "fits", "fit", "the", "a", "an", "and", "or", "with",
            "alloy", "wheel", "wheels", "rim", "rims", "tire", "tyre", "tires",
            "grille", "bumper", "panel", "cover", "guard", "bracket", "outer",
            "inner", "upper", "lower", "replacement", "aftermarket",
            "sir", "jdm", "edm", "usdm", "vtec", "turbo",
            "sedan", "coupe", "wagon", "hatchback", "convertible", "pickup",
        }
        make_esc = re.escape(found["Make"])
        # Pass 0: pure numeric model right after Make (e.g. Fiat 500, Porsche 911, BMW 3)
        m4n = re.search(rf'\b{make_esc}[ \t]+([0-9]{{2,4}})\b', title, re.IGNORECASE)
        if m4n:
            found["Model"] = m4n.group(1)
        else:
            # Pass 1: letter-first alphanumeric code 2-6 chars (CRX, GTI, M3, F-150)
            m4 = re.search(rf'\b{make_esc}[ \t]+([A-Z][A-Z0-9\-]{{1,5}})\b', title, re.IGNORECASE)
            if m4 and m4.group(1).lower() not in _skip:
                found["Model"] = m4.group(1).upper()
            else:
                # Pass 2: mixed-case word after Make (or after a short code)
                m4b = re.search(
                    rf'\b{make_esc}[ \t]+(?:[A-Z0-9\-]{{2,6}}[ \t]+)?([A-Z][a-zA-Z]{{2,}})\b',
                    title, re.IGNORECASE,
                )
                if m4b and m4b.group(1).lower() not in _skip:
                    found["Model"] = m4b.group(1).title()

    # Placement on Vehicle — combine end and side, e.g. "Front Left"
    # (Driver/Passenger map to Left/Right)
    ends  = []
    sides = []
    if re.search(r'\bFRONT\b', title, re.IGNORECASE):
        ends.append("Front")
    if re.search(r'\bREAR\b', title, re.IGNORECASE):
        ends.append("Rear")
    if re.search(r'\b(?:LEFT|DRIVER)\b', title, re.IGNORECASE):
        sides.append("Left")
    if re.search(r'\b(?:RIGHT|PASSENGER)\b', title, re.IGNORECASE):
        sides.append("Right")

    if ends and sides:
        placement = [f"{end} {side}" for end in ends for side in sides]
    else:
        placement = ends + sides
    if placement:
        found["Placement on Vehicle"] = ", ".join(placement)

    # Type — common automotive part keywords in order of specificity
    for pat, part_type in [
        (r'\bBUMPER\b', "Bumper"),
        (r'\bGRILLE\b', "Grille"),
        (r'\bFENDER\b', "Fender"),
        (r'\bHOOD\b', "Hood"),
        (r'\bTRUNK[ \t]LID\b|\bTRUNK\b', "Trunk Lid"),
        (r'\bHEADLIGHT\b|\bHEAD LIGHT\b', "Headlight"),
        (r'\bTAILLIGHT\b|\bTAIL LIGHT\b', "Taillight"),
        (r'\bSPOILER\b', "Spoiler"),
        (r'\bSIDE SKIRT\b|\bROCKER PANEL\b', "Side Skirt"),
        (r'\bMUD FLAP\b|\bSPLASH GUARD\b', "Mud Flap"),
        (r'\bWINDSHIELD\b', "Windshield"),
        (r'\bSIDE MIRROR\b|\bWING MIRROR\b', "Side Mirror"),
        (r'\bDOOR\b', "Door"),
        (r'\bPANEL\b', "Panel"),
    ]:
        if re.search(pat, title, re.IGNORECASE):
            found["Type"] = part_type
            break

    # Sub-Model — body style if present
    for style in ("Hatchback", "Sedan", "Coupe", "Convertible", "Wagon", "Pickup", "Van", "Minivan", "SUV"):
        if re.search(rf'\b{style}\b', title, re.IGNORECASE):
            found["Sub-Model"] = style.title()
            break

    # Chassis code — e.g. EF7, EG6, DC2, AE86, ZN6 (letter(s) + digit(s), 2-4 chars total)
    # Exclude: known noise words, ET-offset specs (ET39, ET41), and the already-captured Model.
    _noise = {"JDM", "EDM", "OEM", "NOS", "SIR", "VTG", "ABS", "ECU", "PCM", "LHD", "RHD"}
    model_upper = found.get("Model", "").upper()
    # On wheels, "H2" is the rim edge (hump) type, not a chassis code
    is_wheel = bool(re.search(r'\b(?:wheels?|rims?)\b', title, re.IGNORECASE))
    for m_ch in re.finditer(r'\b([A-Z]{1,3}[0-9]{1,2}[A-Z]?|[A-Z][0-9][A-Z][0-9]?)\b', title):
        code = m_ch.group(1).upper()
        if (code not in _noise
                and code != model_upper
                and len(code) >= 2
                and not re.match(r'^ET\d+$', code)     # wheel offset notation
                and not (is_wheel and re.match(r'^E?H\d$', code))):   # rim type, e.g. H2
            found["Chassis Code"] = code
            break

    # Wheel / rim size — e.g. "6.5Jx16", "7x17", "8.5Jx18"
    m_ws = re.search(r'\b(\d+(?:\.\d+)?[Jj]?[xX]\d+)\b', title)
    if m_ws:
        found["Wheel Size"] = m_ws.group(1).upper().replace("X", "x")
        # Width and diameter are both inside the size: "6.5Jx16" -> 6.5J and 16 in
        if is_wheel:
            width, diameter = found["Wheel Size"].split("x")
            found["Rim Width"]    = width if width.endswith("J") else width + "J"
            found["Rim Diameter"] = f"{diameter} in"

    # Wheel offset — ET value if present (e.g. ET39)
    m_et = re.search(r'\bET(\d+)\b', title, re.IGNORECASE)
    if m_et:
        found["Offset"] = f"ET{m_et.group(1)}"

    return found


def _extract_specs_from_description(description: str) -> dict:
    """
    Extract structured spec fields directly from the seller's product description.
    Called as a fallback when Tavily returns no usable docs — the description is
    written by the seller specifically about this product and is always available.
    Only captures fields with clear, unambiguous patterns.
    """
    found = {}
    text = description or ""

    # Wheel / rim size: "6.5Jx16", "7x17", "8.5Jx18"
    m = re.search(r'\b(\d+(?:\.\d+)?)[Jj]?[xX](\d+)\b', text)
    if m:
        found["Wheel Size"] = f"{m.group(1)}Jx{m.group(2)}"
        found["Rim Diameter"] = m.group(2)
        found["Wheel Width"] = m.group(1)

    # Wheel offset: ET39, ET41
    m = re.search(r'\bET(\d+)\b', text, re.IGNORECASE)
    if m:
        found["Offset"] = f"ET{m.group(1)}"

    # Bolt pattern / PCD: "5x105", "4x98", "5x114.3"
    m = re.search(r'\b([345])[xX](\d{2,3}(?:\.\d)?)\b', text)
    if m:
        found["Bolt Pattern"] = f"{m.group(1)}x{m.group(2)}"
        found["Number of Studs"] = m.group(1)

    # Number of studs standalone: "5 stud", "5-stud"
    if "Number of Studs" not in found:
        m = re.search(r'\b([345])[- ]?stud\b', text, re.IGNORECASE)
        if m:
            found["Number of Studs"] = m.group(1)

    # Material: Aluminium / Aluminum / Steel
    if re.search(r'\balumini?um\b', text, re.IGNORECASE):
        found["Wheel Material"] = "Aluminium"
    elif re.search(r'\bsteel\b', text, re.IGNORECASE):
        found["Wheel Material"] = "Steel"

    # Finish / colour keywords
    for finish_kw, finish_val in [
        ("diamond cut", "Diamond Cut"),
        ("polished",    "Polished"),
        ("chrome",      "Chrome"),
        ("painted",     "Painted"),
        ("gloss black", "Gloss Black"),
        ("matt black",  "Matt Black"),
        ("matte black", "Matt Black"),
        ("silver",      "Silver"),
        ("anthracite",  "Anthracite"),
    ]:
        if re.search(rf'\b{re.escape(finish_kw)}\b', text, re.IGNORECASE):
            found["Finish"] = finish_val
            break

    # Year range — same logic as _extract_from_title
    m = re.search(r'\b((?:19|20)\d{2})[–\-]((?:19|20)\d{2})\b', text)
    if m:
        found["Year"] = f"{m.group(1)}-{m.group(2)}"

    # Make / Model — reuse the same approach
    title_like = _extract_from_title(text)
    for fld in ("Make", "Model", "Year"):
        if fld not in found and fld in title_like:
            found[fld] = title_like[fld]

    return found


def optimize_title(main_dict: dict, score_report: dict, llm) -> str:
    specs = main_dict.get("item_specs", {})
    title = main_dict.get("title", "")

    # Formula fields — pull from item_specs with common key variants
    def _get(*keys):
        for k in keys:
            v = specs.get(k)
            if v and str(v).strip().lower() not in {"does not apply", "n/a", "none", "unknown", "-", ""}:
                return str(v).strip()
        return ""

    _brand_val = _get("Brand")
    _make_val  = _get("Make", "Manufacturer")
    _is_oem    = bool(
        _brand_val and _make_val and
        _normalize(_brand_val) == _normalize(_make_val)
    )

    formula_fields = {
        "Brand":    _brand_val,
        "Part Name / Type": _get("Type", "Part Type", "Part Name"),
        "Position": _get("Placement on Vehicle", "Position", "Location"),
        "Year":     _get("Year", "Model Year"),
        "Make":     _make_val,
        "Model":    _get("Model"),
        "Trim/Engine": _get("Trim", "Engine", "Sub-Model"),
        "MPN":      _get("Manufacturer Part Number", "MPN", "Part Number"),
        "OE/OEM":   _get("OE/OEM Part Number", "OEM Part Number", "Interchange Part Number"),
        "Finish":   _get("Finish", "Surface Finish", "Color"),
        "Material": _get("Material"),
        "Wheel Size": _get("Wheel Size", "Rim Size"),
        "Offset":   _get("Offset", "Wheel Offset"),
        "Rim Diameter": _get("Rim Diameter"),
        "Bolt Pattern": _get("Bolt Pattern"),
        "_is_oem":  _is_oem,   # passed to post-process, not sent to LLM
    }
    # Remove empty values (keep _is_oem even if False)
    formula_fields = {k: v for k, v in formula_fields.items() if v or k == "_is_oem"}

    # ── Fallback: extract fields from raw title text if not already in specs ──
    title_fallback = _extract_from_title(title)
    _title_fallback_map = [
        ("Year",           "Year"),
        ("Make",           "Make"),
        ("Model",          "Model"),
        ("Part Name / Type", "Type"),
        ("Position",       "Placement on Vehicle"),
        ("Trim/Engine",    "Sub-Model"),
        ("Wheel Size",     "Wheel Size"),
        ("Offset",         "Offset"),
    ]
    for formula_key, title_key in _title_fallback_map:
        if not formula_fields.get(formula_key) and title_fallback.get(title_key):
            formula_fields[formula_key] = title_fallback[title_key]

    # Append chassis code to Trim/Engine when present (e.g. "Hatchback EF7")
    chassis = title_fallback.get("Chassis Code", "")
    if chassis:
        existing_trim = formula_fields.get("Trim/Engine", "")
        formula_fields["Trim/Engine"] = f"{existing_trim} {chassis}".strip() if existing_trim else chassis

    # Strip brand prefix from Model if LLM stored "Fiat 500" instead of "500".
    # Prevents VeRO violation: OEM title would repeat the brand in Make AND Model.
    brand_lower = formula_fields.get("Brand", "").lower()
    model_val   = formula_fields.get("Model", "")
    if brand_lower and model_val.lower().startswith(brand_lower):
        formula_fields["Model"] = model_val[len(brand_lower):].strip()

    prompt = ChatPromptTemplate.from_messages([
        ("system", _TITLE_SYSTEM),
        ("human",
         "Title: {title}\n"
         "Issues: {issues}\n"
         "Formula Fields (primary source): {fields}\n"
         "Specs (reference): {specs}\n"
         "REQUIRED fields — must appear in output unless char limit forces a drop (see PRIORITY order): "
         "Brand, Part Name/Type, Model (if present), MPN. "
         "Model is a vehicle identifier (e.g. 500, CRX, Cayenne) — never drop it when space allows. "
         "Brand capitalisation rule: copy Brand casing EXACTLY from Formula Fields or original Title — "
         "if the Brand field says 'BMW' write 'BMW', if it says 'Max Advanced Brakes' write that exactly. "
         "Never guess or normalise brand casing.\n"
         "STRICT DATA RULE: use ONLY values present in 'Formula Fields'. "
         "If 'Year' is absent from Formula Fields, do NOT write any year or date range anywhere in the title — "
         "not even a range you know from general knowledge. Omit Year entirely.\n"
         "Optimized title:"),
    ])
    result = (prompt | llm).invoke({
        "title":  title,
        "issues": str(score_report["breakdown"]["title"]["issues"]) or "None",
        "fields": json.dumps({k: v for k, v in formula_fields.items() if not k.startswith("_")}, ensure_ascii=False, indent=2),
        "specs":  json.dumps(specs, ensure_ascii=False),
    })
    optimized = (result.content if hasattr(result, "content") else str(result)).strip()
    optimized = optimized.strip('"\'')
    if len(optimized) > 80:
        optimized = optimized[:80].rsplit(" ", 1)[0]

    # ── Python post-process: enforce Model + extend with available fields ──────
    optimized = _post_process_title(optimized, formula_fields)
    return optimized


# Technical abbreviations eBay allows in ALL-CAPS (do not Title-Case these)
_TITLE_ALLCAPS_OK = frozenset({
    "ABS", "ECU", "PCM", "TCM", "VIN", "LH", "RH", "NOS", "OE", "NIB",
    "VTG", "OEM", "AC", "LED", "HID", "DS", "PS", "TPMS", "PCD", "ET",
    "SUV", "AWD", "FWD", "RWD", "GT", "RS", "SI", "DOHC", "SOHC",
    "USA", "UK", "EU", "JDM", "VW", "BMW", "GMC", "RAM",
})

# Promotional phrases eBay policy bans from titles
_TITLE_BANNED_PHRASES = [
    "free shipping", "fast shipping", "best price", "lowest price",
    "cheap", "cheapest", "must see", "l@@k", "look!!", "wow",
    "hot deal", "great deal", "amazing", "sale!!", "brand new!!",
    "100% genuine", "top quality", "high quality",
]


def _enforce_ebay_title_policy(title: str, protected: dict = None) -> str:
    """
    Hard-enforce eBay title policy in code (the LLM is instructed, this guarantees).

      • Strip forbidden symbols:  * ! & # @ ^ % ===  L@@K
      • Remove banned promotional phrases
      • Collapse keyword stuffing (repeated words)
      • Normalise stray ALL-CAPS words to Title Case (keep tech abbreviations)
      • Collapse whitespace

    protected: optional {lowercased_token: exact_casing} map of brand/model/make
    tokens whose source casing must be preserved (eBay rule: never alter brand casing,
    e.g. keep 'CEP', 'CRX', 'BMW' exactly as the seller / data source wrote them).
    """
    protected = protected or {}

    # 1. Remove banned promotional phrases (whole-phrase, case-insensitive)
    for phrase in _TITLE_BANNED_PHRASES:
        title = re.sub(re.escape(phrase), " ", title, flags=re.IGNORECASE)

    # 2. Strip forbidden symbols and decorative junk
    title = re.sub(r'={2,}|L@@K', " ", title, flags=re.IGNORECASE)
    title = re.sub(r'[*!&#@^%]+', " ", title)

    # 3. Normalise ALL-CAPS common words → Title Case (preserve tech abbreviations,
    #    protected brand/model tokens, MPNs/alphanumerics, and dimensions like 6.5JX16)
    def _fix_caps(m):
        w = m.group(0)
        if w.lower() in protected:           # brand/model/make → restore exact casing
            return protected[w.lower()]
        if w.upper() in _TITLE_ALLCAPS_OK:
            return w
        if any(ch.isdigit() for ch in w):   # MPN / dimension token — leave as-is
            return w
        if w.isupper() and len(w) > 2:
            return w.capitalize()
        return w
    title = re.sub(r'\S+', _fix_caps, title)

    # 4. Remove keyword stuffing — drop later duplicates of the same alphabetic word
    #    (keeps first occurrence; ignores short words, numbers, and MPN tokens).
    seen, out = set(), []
    for tok in title.split():
        key = tok.lower()
        is_word = tok.isalpha() and len(tok) > 2 and tok.upper() not in _TITLE_ALLCAPS_OK
        if is_word and key in seen:
            continue
        if is_word:
            seen.add(key)
        out.append(tok)
    title = " ".join(out)

    # 5. Collapse whitespace
    return re.sub(r'\s+', " ", title).strip()


def _post_process_title(title: str, formula_fields: dict) -> str:
    """
    eBay-policy-compliant title finaliser. Three stages:
      A. Enforce eBay policy (strip symbols, banned phrases, de-stuff, fix caps)
      B. Enforce required fields the LLM tends to drop (Model, OEM, VeRO 'for')
      C. Extend with available SKU-defining specs to maximise keyword coverage
    Never exceeds 80 chars; never drops below eBay compliance.
    """
    MAX = 80

    model  = formula_fields.get("Model", "").strip()
    brand  = formula_fields.get("Brand", "").strip()
    make   = formula_fields.get("Make", "").strip()
    is_oem = formula_fields.get("_is_oem", False)

    # ── Stage A: eBay policy cleanup ──────────────────────────────────────────
    # Protect brand/model/make casing (eBay rule: never alter brand casing).
    _protected = {
        v.lower(): v
        for v in (brand, model, make)
        if v and " " not in v   # single-token only; multi-word handled by Title Case
    }
    title = _enforce_ebay_title_policy(title, protected=_protected)

    def _in(text, token):
        if not token:
            return True
        return bool(re.search(r'(?<!\w)' + re.escape(token) + r'(?!\w)', text, re.IGNORECASE))

    def _try_insert(title, token, after=None):
        """Insert token after `after` (or prepend) if it fits within 80 chars."""
        candidate = title
        if after and _in(title, after):
            candidate = re.sub(
                r'(?<!\w)' + re.escape(after) + r'(?!\w)',
                f"{after} {token}",
                title, count=1, flags=re.IGNORECASE,
            )
        elif not after:
            candidate = f"{token} {title}"
        return candidate if len(candidate) <= MAX else title

    # Brand unknown: write the vehicle at the end, so the title does not start
    # with "for", e.g. "Alloy Wheel 6.5Jx16 ET39 for Fiat 500"
    if not brand and make:
        rest = title
        for word in (make, model, "for"):
            if word:
                rest = re.sub(r'(?<!\w)' + re.escape(word) + r'(?!\w)', " ", rest, flags=re.IGNORECASE)
        rest = re.sub(r'\s+', " ", rest).strip()
        candidate = f"{rest} for {make} {model}".strip()
        if rest and len(candidate) <= MAX:
            title = candidate

    # ── Stage B: required-field enforcement ───────────────────────────────────
    # B1. Model (vehicle identifier buyers search by)
    if model and not _in(title, model):
        title = _try_insert(title, model, after=brand) if brand else _try_insert(title, model)

    # B2. Make enforcement — OEM formula requires Make+Model together as fitment.
    #     For OEM (Brand==Make), "Make Model" must appear as a pair (e.g. "Fiat 500").
    #     Brand at title start counts as Brand, not as the fitment Make — so even if
    #     Make token appears at position 0, we still need it immediately before Model.
    if is_oem and make and model:
        make_model_pattern = re.compile(
            r'(?<!\w)' + re.escape(make) + r'\s+' + re.escape(model) + r'(?!\w)',
            re.IGNORECASE,
        )
        if not make_model_pattern.search(title):
            # Insert "Make Model" as a pair before Model (replacing bare Model)
            candidate = re.sub(
                r'(?<!\w)' + re.escape(model) + r'(?!\w)',
                f"{make} {model}",
                title, count=1, flags=re.IGNORECASE,
            )
            if len(candidate) <= MAX:
                title = candidate

    # B3. VeRO compliance — aftermarket parts MUST use "for" before the vehicle make.
    #     Omitting it falsely implies OEM origin (VeRO takedown risk).
    if not is_oem and make and _in(title, make) and not re.search(r'\bfor\b', title, re.IGNORECASE):
        # Insert "for" immediately before the Make token
        candidate = re.sub(
            r'(?<!\w)' + re.escape(make) + r'(?!\w)',
            f"for {make}",
            title, count=1, flags=re.IGNORECASE,
        )
        if len(candidate) <= MAX:
            title = candidate

    # ── Stage C: extend with SKU-defining specs while space allows ─────────────
    # The wheel size (6.5Jx16) already has the diameter, so do not add it again
    has_wheel_size = re.search(r'\d[Jj]?x\d', title) is not None
    _extend_candidates = [
        "" if has_wheel_size else formula_fields.get("Rim Diameter", ""),    # "16 inch" → "16\""
        formula_fields.get("Bolt Pattern", ""),     # "4 X 98 mm"
        formula_fields.get("Trim/Engine", ""),      # "H2"
        formula_fields.get("Color", ""),
    ]
    for candidate_val in _extend_candidates:
        if not candidate_val:
            continue
        display = re.sub(r'(\d+)\s+inch', r'\1"', candidate_val, flags=re.IGNORECASE)
        first_tok = display.split()[0] if display.split() else display
        if not _in(title, first_tok):
            extended = f"{title} {display}"
            if len(extended) <= MAX:
                title = extended

    # ── Final: collapse spaces + hard 80-char trim at word boundary ───────────
    title = re.sub(r'\s+', " ", title).strip()
    if len(title) > MAX:
        title = title[:MAX].rsplit(" ", 1)[0]
    return title


def optimize_description(main_dict: dict, score_report: dict, llm) -> str:
    prompt = ChatPromptTemplate.from_messages([
        ("system", _DESC_SYSTEM),
        ("human",
         "Title: {title}\n"
         "Category: {category}\n"
         "Issues to fix (resolve every one — do NOT keep flagged language): {issues}\n"
         "Specs (source of truth): {specs}\n"
         "Current description: {desc}\n"
         "Write description:"),
    ])
    result = (prompt | llm).invoke({
        "title":    main_dict.get("title", ""),
        "category": score_report.get("matched_category", "eBay Motors : Parts & Accessories"),
        "desc":     main_dict.get("description", "") or "(none provided)",
        "issues":   str(score_report["breakdown"]["description"]["issues"]) or "None",
        "specs":    json.dumps(main_dict.get("item_specs", {}), ensure_ascii=False),
    })
    text = (result.content if hasattr(result, "content") else str(result)).strip()

    specs = main_dict.get("item_specs", {})

    # Hard post-process: strip WHAT'S INCLUDED section if "Number of Pieces" is not
    # in specs — the LLM repeatedly ignores the prompt rule, so enforce it in code.
    if "Number of Pieces" not in specs or not str(specs.get("Number of Pieces", "")).strip().isdigit():
        text = re.sub(
            r"WHAT'S INCLUDED\s*\n(?:.*\n)*?(?=\n[A-Z]{2}|\Z)",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()

    # Hard post-process: strip invented year ranges from FITMENT/PART OVERVIEW
    # when Year is NOT confirmed in item_specs. The LLM uses general knowledge to
    # invent year ranges (e.g. "2012-2018 Fiat 500") even when explicitly told not to.
    _year_confirmed = bool(
        specs.get("Year") or specs.get("Model Year")
    )
    if not _year_confirmed:
        # Remove standalone year ranges: "2012-2018", "2012–2018", "2009-2015 "
        text = re.sub(r'\b(19|20)\d{2}[–\-](19|20)\d{2}\b\s*', '', text)
        # Remove remaining standalone 4-digit years that look like model years
        # but keep them if they're part of a part number context (short window check)
        text = re.sub(r'(?<!\w)(19|20)\d{2}(?!\w)', '', text)
        # Clean up double spaces and leading/trailing spaces on lines
        text = re.sub(r'  +', ' ', text)
        text = re.sub(r' +\n', '\n', text)
        text = re.sub(r'\n{3,}', '\n\n', text).strip()

    return text


# ══════════════════════════════════════════════════════════════════════════════
# LLM FACTORY  (shared by both stages)
# ══════════════════════════════════════════════════════════════════════════════

def _build_llms():
    """
    Free-tier model rotation across Groq, Gemini, and SambaNova.

    Rate limits (free tier):
      Groq       — 1,000 RPD per model  (6 models = ~6,000 RPD capacity)
      Gemini     — 2.5-flash: 250 RPD | 2.5-flash-lite: 1,000 RPD
      SambaNova  — only 20 RPD total    → last resort only

    Task assignment:
      groq_llm   → metadata extraction, title optimization  (fast + structured)
      audit_llm  → audit_and_clean                          (reasoning, multi-model Groq)
      gemini_llm → spec fill, description optimization      (quality / long-form)

    Fallback order: exhaust all Groq models first (most generous),
    then Gemini, then SambaNova (last resort).
    """
    # ── Groq (1,000 RPD each, all support streaming) ─────────────────────────
    _g70b    = ChatGroq(model="llama-3.3-70b-versatile",                   temperature=0.0, api_key=GROQ_KEY)
    _gscout  = ChatGroq(model="meta-llama/llama-4-scout-17b-16e-instruct", temperature=0.0, api_key=GROQ_KEY)
    _goss120 = ChatGroq(model="openai/gpt-oss-120b",                       temperature=0.0, api_key=GROQ_KEY)
    _goss20  = ChatGroq(model="openai/gpt-oss-20b",                        temperature=0.0, api_key=GROQ_KEY)
    _gqwen   = ChatGroq(model="qwen/qwen3-32b",                            temperature=0.0, api_key=GROQ_KEY)
    _g8b     = ChatGroq(model="llama-3.1-8b-instant",                      temperature=0.0, api_key=GROQ_KEY)

    # ── Gemini (flash: 250 RPD | flash-lite: 1,000 RPD, both streaming) ──────
    # _gflash_think: thinking budget 1024 — used as primary for spec fill & audit
    # where reasoning over ambiguous reference text matters most.
    # temperature=1.0 required when thinking is enabled (Gemini restriction).
    _gflash_think = ChatGoogleGenerativeAI(model="gemini-2.5-flash", max_tokens=6144, temperature=1.0,
                                           api_key=GOOGLE_KEY, thinking_budget=1024)
    _gflash  = ChatGoogleGenerativeAI(model="gemini-2.5-flash",      max_tokens=4096, temperature=0.0, api_key=GOOGLE_KEY)
    _glite   = ChatGoogleGenerativeAI(model="gemini-2.5-flash-lite", max_tokens=4096, temperature=0.0, api_key=GOOGLE_KEY)

    # ── SambaNova (only 20 RPD free — last resort across all chains) ─────────
    # max_tokens=2048 because audit now generates corrected_description (~400 words)
    _snova   = ChatSambaNova(model="Meta-Llama-3.3-70B-Instruct", max_tokens=2048, temperature=0.0, api_key=SAMBANOVA_KEY)
    _snova2  = ChatSambaNova(model="DeepSeek-V3.1",               max_tokens=2048, temperature=0.0, api_key=SAMBANOVA_KEY)

    # ── groq_llm: metadata + title ───────────────────────────────────────────
    # 70B → Scout → OSS-20B → 8B → Gemini Lite → SambaNova
    groq_llm = _g70b.with_fallbacks([_gscout, _goss20, _g8b, _glite, _snova])

    # ── audit_llm: audit_and_clean (structured reasoning) ───────────────────
    # Gemini 2.5 Flash with thinking primary — best reasoning for JSON audit.
    # Falls back to Groq models when Gemini quota (250 RPD) is exhausted.
    audit_llm = _gflash_think.with_fallbacks([_gscout, _goss120, _gqwen, _g70b, _glite, _snova2])

    # ── gemini_llm: spec fill + description ─────────────────────────────────
    # Gemini 2.5 Flash with thinking primary — reasons over ambiguous reference
    # text, maps non-standard field names, and applies RULE 7 platform knowledge.
    # Falls back to Groq models when Gemini quota is exhausted.
    gemini_llm = _gflash_think.with_fallbacks([_g70b, _goss120, _gqwen, _gflash, _glite, _snova2])

    return groq_llm, audit_llm, gemini_llm


# ══════════════════════════════════════════════════════════════════════════════
# COMPETITOR BENCHMARK  — single SerpApi eBay search → prices + keyword gaps
# ══════════════════════════════════════════════════════════════════════════════

def _quick_title_score(title: str) -> int:
    """Title-only quality score (0–100) used to benchmark competitor listings."""
    score = 100
    t_len = len(title)
    if t_len < 30:
        score -= 40
    elif t_len < 60:
        score -= 15
    elif t_len > 80:
        score -= 10

    words = title.split()
    caps = [w for w in words if w.isupper() and len(w) > 2 and not re.match(r"^[A-Z0-9]{2,5}$", w)]
    if len(caps) > 2:
        score -= 15

    freq: dict = {}
    for w in [w.lower().strip("()[],-") for w in words if len(w) > 3]:
        freq[w] = freq.get(w, 0) + 1
    if any(c > 1 for c in freq.values()):
        score -= 10

    title_low = title.lower()
    if " for " not in title_low and " fits " not in title_low:
        score -= 10

    if not re.search(r"\b(19|20)\d{2}\b", title):
        score -= 15

    return max(0, score)


def search_competitor_listings(search_query: str, my_title: str) -> dict:
    """
    One SerpApi eBay search → competitor prices, title quality scores, keyword gaps.
    Called by the /benchmark endpoint — opt-in, not automatic.
    """
    params = {
        "engine":      "ebay",
        "ebay_domain": "ebay.com",
        "_nkw":        search_query,
        "api_key":     SERPAPI_KEY,
    }
    data    = GoogleSearch(params).get_dict()
    organic = data.get("organic_results", [])[:8]

    stop_words = {
        "for", "the", "and", "with", "fits", "fit", "new", "used",
        "part", "parts", "this", "that", "from", "ebay",
    }

    competitors = []
    prices: list = []
    all_words: Counter = Counter()

    for item in organic:
        title = item.get("title", "")
        if not title:
            continue

        # Price — SerpApi returns various shapes; normalise to float
        raw_price = item.get("price", "")
        price_str = str(raw_price) if raw_price else ""
        price_float = None
        m = re.search(r"[\d,]+\.?\d*", price_str.replace(",", ""))
        if m:
            try:
                price_float = float(m.group().replace(",", ""))
            except ValueError:
                pass

        if price_float:
            prices.append(price_float)

        title_words = [
            w.lower().strip("()[],-./")
            for w in title.split()
            if len(w) > 3 and w.lower() not in stop_words
        ]
        all_words.update(title_words)

        competitors.append({
            "title":       title,
            "price":       price_float,
            "price_raw":   price_str,
            "condition":   item.get("condition", ""),
            "url":         item.get("link", ""),
            "title_score": _quick_title_score(title),
            "title_len":   len(title),
        })

    # Price intelligence
    price_intel: dict = {}
    if prices:
        ps = sorted(prices)
        price_intel = {
            "min":    ps[0],
            "max":    ps[-1],
            "avg":    round(sum(ps) / len(ps), 2),
            "median": ps[len(ps) // 2],
            "count":  len(ps),
        }

    # Keyword gap: words in 2+ competitor titles not in the user's title
    my_words = {
        w.lower().strip("()[],-./")
        for w in my_title.split()
        if len(w) > 3 and w.lower() not in stop_words
    }
    keyword_gaps = [
        {"keyword": w, "count": c}
        for w, c in all_words.most_common(40)
        if c >= 2 and w not in my_words
    ][:12]

    return {
        "competitors":    competitors,
        "price_intel":    price_intel,
        "keyword_gaps":   keyword_gaps,
        "total_found":    len(organic),
        "search_query":   search_query,
    }


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 1 — Extract → Metadata → Category → Score
# ══════════════════════════════════════════════════════════════════════════════

def run_stage1(url: str, push: Callable[[dict], None]) -> dict:
    """
    Stage 1: fetch listing, extract metadata, match category, score.
    Returns a state dict that must be passed to run_stage2.
    Ends by pushing a 'scored' event so the frontend can show score + option buttons.
    """
    def _step(step: str, msg: str, data: dict = None):
        push({"type": "progress", "step": step, "message": msg, "data": data or {}})

    groq_llm, audit_llm, _ = _build_llms()

    # Step 1: Extract
    _step("extract", "Fetching eBay listing...")
    raw       = get_ebay_product_details(url)
    main_dict = build_ebay_dict(raw, link=url)
    _step("extract", "Listing fetched", data={
        "title":       main_dict["title"],
        "categories":  main_dict["categories"],
        "description": main_dict["description"],
        "item_specs":  main_dict["item_specs"],
        "image":       main_dict.get("image"),
    })

    # Step 2: LLM metadata
    _step("metadata", "Extracting MPN, brand, and category...")
    fmt_input = build_formatted_input(main_dict)
    if not fmt_input:
        raise ValueError("Could not build formatted input from listing data.")
    llm_output = extract_metadata(fmt_input, groq_llm)
    _step("metadata", "Metadata extracted", data={
        "brand_list":   llm_output["brand_list"],
        "mpn_oem_list": llm_output["mpn_oem_list"],
    })

    # Step 3: FAISS category
    _step("category", "Matching eBay category...")
    aspect_df, category_id, cat_results = resolve_category(llm_output)
    matched_cat = cat_results["candidates"][0]["category"]
    # Keep the seller's own category in main_dict, so the "before" score can
    # detect a wrong category. The corrected one is set in o_dict below.
    _step("category", "Category matched", data={
        "matched_category": matched_cat,
    })

    # Step 4: Python score
    _step("scoring", "Scoring original listing...")
    score_before = score_listing(main_dict, aspect_df, cat_results)
    _step("scoring", "Python scoring complete")

    # Step 5: LLM audit + clean
    _step("audit", "Auditing listing quality (spelling, banned words, garbage specs)...")
    audit_result = audit_and_clean(main_dict, score_before, audit_llm, cat_results=cat_results)
    score_before = audit_result["score"]
    clean_dict   = audit_result["clean_dict"]
    _step("audit", "Audit complete", data={
        "score":       score_before,
        "clean_title": clean_dict.get("title"),
        "corrections": {
            k: v for k, v in clean_dict.get("item_specs", {}).items()
            if v != main_dict.get("item_specs", {}).get(k)
        },
    })

    # Build audit trail for report tab
    valid_mpns  = [m for m in llm_output.get("mpn_oem_list", []) if m and "NO MPN" not in m.upper()]
    brand_list  = llm_output.get("brand_list", [])
    has_mpn     = bool(valid_mpns)

    if has_mpn:
        mpn_warning = None
    elif not main_dict["item_specs"]:
        mpn_warning = (
            "eBay data for this listing came without any item specifics, so no part number "
            "was found and web search was skipped. The listing may have ended. "
            "The scores and specs here are based only on the title."
        )
    else:
        mpn_warning = (
            "No valid MPN found — OE/OEM and Interchange part numbers may be incomplete. "
            "Spec fill relied on title keywords and brand name only."
        )

    # Garbage specs that were removed during audit
    removed_specs = {
        k: v for k, v in main_dict.get("item_specs", {}).items()
        if clean_dict.get("item_specs", {}).get(k) is None and k in main_dict.get("item_specs", {})
    }
    # Category correction
    cat_corrected = not score_before.get("category_correct", True)
    matched_cat   = score_before.get("matched_category", "")

    audit_trail = {
        "mpn": {
            "found":  has_mpn,
            "values": valid_mpns,
            "warning": mpn_warning,
        },
        "brand": brand_list,
        "category": {
            "corrected":    cat_corrected,
            "original":     main_dict.get("categories", ""),
            "corrected_to": matched_cat if cat_corrected else None,
        },
        "title_corrections": (
            clean_dict.get("title") if clean_dict.get("title") != main_dict.get("title") else None
        ),
        "removed_specs":  removed_specs,
        "llm_issues": {
            "title":       score_before["breakdown"]["title"].get("issues", []),
            "description": score_before["breakdown"]["description"].get("issues", []),
            "item_specs":  score_before["breakdown"]["item_specs"].get("issues", []),
        },
        "score_report": score_before.get("score_report", {}),
    }

    # Signal stage1 complete — include audit trail alongside score
    push({"type": "scored", "data": {**score_before, "audit_trail": audit_trail}})

    # ── Build admin pipeline trace ─────────────────────────────────────────────
    trace = [
        {
            "step": "extract", "phase": "stage1",
            "label": "eBay Extraction (SerpApi)",
            "description": "Fetched raw listing data from eBay via SerpApi product engine",
            "input": {"url": url},
            "output": {
                "title":              main_dict["title"],
                "categories":         main_dict["categories"],
                "description_length": len(main_dict.get("description") or ""),
                "description_preview":(main_dict.get("description") or "")[:300] or "(none)",
                "item_specs":         main_dict["item_specs"],
                "image":              main_dict.get("image"),
            },
            "context": None,
        },
        {
            "step": "metadata", "phase": "stage1",
            "label": "Metadata Extraction (LLM — Groq 70B)",
            "description": "LLM parsed title + specs to extract brand, MPN, and generate a Tavily search query",
            "input": {"formatted_input": fmt_input},
            "output": {
                "search_query": llm_output["search_query"],
                "brand_list":   llm_output["brand_list"],
                "mpn_oem_list": llm_output["mpn_oem_list"],
                "category":     llm_output["category"],
                "mpn_warning":  None if valid_mpns else "No valid MPN — value 'crx' rejected (pure word, no digit)",
            },
            "context": None,
        },
        {
            "step": "category", "phase": "stage1",
            "label": "FAISS Category Matching",
            "description": "Embedded the LLM category text and retrieved top-3 nearest eBay official categories from FAISS vector store",
            "input": {"llm_category": llm_output["category"]},
            "output": {
                "matched_category":    matched_cat,
                "category_id":         cat_results["candidates"][0]["category_id"] if cat_results["candidates"] else None,
                "top3_candidates":     cat_results["candidates"],
                "aspect_fields_total": len(aspect_df),
            },
            "context": None,
        },
        {
            "step": "scoring", "phase": "stage1",
            "label": "Python Scoring Engine",
            "description": "Rule-based scoring: title (30 pts), description (20 pts), category (20 pts), item specs (30 pts)",
            "input": {
                "title":              main_dict["title"],
                "description_length": len(main_dict.get("description") or ""),
                "specs_filled":       len(main_dict.get("item_specs", {})),
                "total_aspects":      len(aspect_df),
            },
            "output": {
                "health_score":           score_before["health_score"],
                "breakdown":              score_before["breakdown"],
                "missing_spec_keys":      score_before["missing_spec_keys"],
                "fitment_coverage":       score_before.get("fitment_coverage", {}),
            },
            "context": None,
        },
        {
            "step": "audit", "phase": "stage1",
            "label": "LLM Audit & Clean (Groq Scout)",
            "description": "LLM found issues Python can't detect (spelling, banned phrases, garbage spec values). Applied score modifiers and generated corrected data.",
            "input": {
                "title":              main_dict["title"],
                "description_snippet":(main_dict.get("description") or "")[:300],
                "item_specs":         main_dict.get("item_specs", {}),
            },
            "output": {
                "final_health_score": score_before["health_score"],
                "score_report":       score_before.get("score_report", {}),
                "title_corrected":    clean_dict.get("title") if clean_dict.get("title") != main_dict.get("title") else None,
                "specs_corrected":    {k: v for k, v in clean_dict.get("item_specs", {}).items()
                                       if v != main_dict.get("item_specs", {}).get(k)},
                "specs_removed":      removed_specs,
                "prebuilt_desc_ready":bool(clean_dict.get("_prebuilt_description")),
                "all_issues": {
                    "title":       score_before["breakdown"]["title"].get("issues", []),
                    "description": score_before["breakdown"]["description"].get("issues", []),
                    "item_specs":  score_before["breakdown"]["item_specs"].get("issues", []),
                },
            },
            "context": None,
        },
    ]

    # The optimized listing uses the matched official category
    o_dict = copy.deepcopy(clean_dict)
    o_dict["categories"] = cat_results["candidates"][0]["category"]

    return {
        "main_dict":   main_dict,
        "clean_dict":  clean_dict,
        "llm_output":  llm_output,
        "aspect_df":   aspect_df,
        "cat_results": cat_results,
        "score_before": score_before,
        "audit_trail":  audit_trail,
        "o_dict":       o_dict,
        "optimized_title":       None,
        "optimized_description": None,
        # Admin pipeline trace (appended by run_stage2)
        "trace":       trace,
        "tavily_docs": [],   # populated by run_stage2
    }


# ══════════════════════════════════════════════════════════════════════════════
# STAGE 2 — Optimize based on user selection
# ══════════════════════════════════════════════════════════════════════════════

def run_stage2(state: dict, selection: str, push: Callable[[dict], None]) -> dict:
    """
    Stage 2: run selected optimization(s).
    selection: "specs" | "title" | "description" | "full"
    Mutates state["o_dict"] so successive calls build on each other.
    """
    def _step(step: str, msg: str, data: dict = None):
        push({"type": "progress", "step": step, "message": msg, "data": data or {}})

    groq_llm, _, gemini_llm = _build_llms()

    main_dict   = state["main_dict"]
    llm_output  = state["llm_output"]
    aspect_df   = state["aspect_df"]
    cat_results = state["cat_results"]
    score_before = state["score_before"]
    o_dict      = state["o_dict"]   # starts as deepcopy of main_dict; updated each run

    do_specs = selection in ("specs", "full")
    do_title = selection in ("title", "full")
    do_desc  = selection in ("description", "full")

    # Stage-2 admin trace entries
    s2_trace: list = []
    all_docs: list = []

    # ── Specs optimization ────────────────────────────────────────────────────
    if do_specs:
        missing_before = set(get_missing_or_junk_keys(o_dict, aspect_df))
        seen_urls: set = set()   # tracks URLs used across both searches — prevents duplicate pages

        has_mpn = bool([m for m in llm_output.get("mpn_oem_list", []) if m and "NO MPN" not in m.upper()])

        # Pre-populate specs from listing title — MUST run before any Tavily fill.
        # The seller's own title is the highest-priority source for specs they
        # explicitly stated (e.g. ET39 offset, 6.5Jx16 size, make/model).
        # Pre-populating here prevents Tavily external pages from overwriting
        # values the seller declared in their own listing title.
        _title_pre  = _extract_from_title(o_dict.get("title", ""))
        _junk_early = {"", "does not apply", "n/a", "none", "unknown", "-"}
        for _fld, _val in _title_pre.items():
            if str(o_dict["item_specs"].get(_fld, "")).strip().lower() in _junk_early:
                o_dict["item_specs"][_fld] = _val

        # Detect OEM vs aftermarket for Tavily brand filter — must happen BEFORE first search.
        # OEM  (brand == vehicle make): brand filter ON  — vehicle brand reliably appears on spec pages.
        # Aftermarket (brand != make):  brand filter OFF — aftermarket brand (CEP, TYC…) is absent from
        #   vehicle spec databases; MPN alone is the correct identifier.
        _part_brand  = _normalize((llm_output.get("brand_list", []) + [""])[0])
        _vehicle_make = _normalize(
            _title_pre.get("Make", "")
            or o_dict["item_specs"].get("Make", "")
            or o_dict["item_specs"].get("Manufacturer", "")
        )
        is_oem = bool(_part_brand and _vehicle_make and _part_brand == _vehicle_make)

        _step("tavily1", "Searching web for product specs...")
        docs1 = first_combined_search(llm_output, is_oem=is_oem)
        # Rank by missing-aspect coverage, skip already-seen URLs, pick top 3
        ranked1 = _rank_docs(docs1, list(missing_before), seen_urls, max_docs=3)
        seen_urls.update(d["url"] for d in docs1)
        # Cross-doc line dedup before sending to LLM
        ranked1 = _dedup_across_docs(ranked1)
        all_docs.extend(docs1)
        _step("tavily1",
              f"Found {len(docs1)} sources, selected top {len(ranked1)} by relevance" if docs1 else
              ("Skipped — no valid MPN found; brand-only search would return unrelated products" if not has_mpn else "No matching pages found"))
        s2_trace.append({
            "step": "tavily1", "phase": "stage2",
            "label": "Tavily Search #1 (product spec pages)",
            "description": (
                "Skipped — no valid MPN; brand-only search cannot reliably identify this specific product's spec pages"
                if not has_mpn else
                "Web search using LLM-generated query; results ranked by missing-aspect coverage"
            ),
            "input": {
                "query":    llm_output.get("search_query", ""),
                "mpn_list": llm_output.get("mpn_oem_list", []),
                "brand_list": llm_output.get("brand_list", []),
                "skipped_reason": "No valid MPN" if not has_mpn else None,
            },
            "output": {
                "sources_found":   len(docs1),
                "sources_selected": len(ranked1),
                "sources": [{"url": d["url"], "title": d.get("title", ""), "preview": d["markdown"][:200]} for d in ranked1],
            },
            "context": None,
        })

        # ── MPN-first escalation strategy ─────────────────────────────────────
        # Phase 1: exhaust all three search strategies using MPN-confirmed docs only.
        #          Each search uses a different query suffix to surface different page types:
        #            S1 → "item specs"          (eBay intl, structured spec tables)
        #            S2 → "product description" (seller listings, manufacturer pages)
        #            S3 → "product specification" (technical pages, fitment catalogs)
        # Phase 2: single brand+specs fallback for any fields still missing after all MPN passes.
        #          Brand-only docs are collected across all three searches so they are
        #          ranked together by remaining-field coverage before the LLM sees them.
        # ─────────────────────────────────────────────────────────────────────────
        _step("fill", "Filling missing item specifics...")
        specs_before_fill  = copy.deepcopy(o_dict.get("item_specs", {}))
        got_mpn_confirmed  = False          # True once any search finds MPN-confirmed docs
        brand_fallback_pool: list = []      # brand+specs docs collected across all searches

        # ── Search #1 — MPN pass ─────────────────────────────────────────────
        mpn_docs1   = [d for d in ranked1 if d.get("mpn_confirmed")]
        brand_docs1 = [d for d in ranked1 if not d.get("mpn_confirmed")]
        brand_fallback_pool.extend(brand_docs1)
        if mpn_docs1:
            got_mpn_confirmed = True
            o_dict = fill_missing_specs(o_dict, mpn_docs1, aspect_df, gemini_llm)

        # ── Search #2: FORCE escalation if no MPN-confirmed found ─
        # Never settle for tier-2 (brand+specs-only) sources. Always escalate to S2
        # and S3 to search for MPN-confirmed pages before giving up.
        missing_after1 = set(get_missing_or_junk_keys(o_dict, aspect_df))
        docs2: list   = []
        ranked2: list = []
        # RULE: S2 runs if (a) no MPN-confirmed yet, OR (b) many fields still missing
        # even after MPN-confirmed S1. A single confirmed page rarely covers every aspect.
        run_s2 = not got_mpn_confirmed or len(missing_after1) > 4
        if not has_mpn:
            _step("tavily2", "Skipped — no valid MPN found; searches cannot reliably identify this product")
            s2_trace.append({
                "step": "tavily2", "phase": "stage2",
                "label": "Tavily Search #2 (skipped)",
                "description": "Skipped — no valid MPN found",
                "input": {}, "output": {"skipped": True, "skipped_reason": "No valid MPN"}, "context": None,
            })
        elif run_s2:
            _step("tavily2", "Running targeted search for remaining missing specs...")
            docs2   = second_combined_search(llm_output, score_before, is_oem=is_oem)
            ranked2 = _rank_docs(docs2, list(missing_after1), seen_urls, max_docs=3)
            ranked2 = _dedup_across_docs(ranked2)
            all_docs.extend(docs2)
            seen_urls.update(d["url"] for d in docs2)
            _step("tavily2", f"Found {len(docs2)} sources, selected top {len(ranked2)} by relevance")
            s2_trace.append({
                "step": "tavily2", "phase": "stage2",
                "label": "Tavily Search #2 (product description)",
                "description": (
                    "Escalated — Search #1 found no MPN-confirmed pages; trying 'product description' query"
                    if not got_mpn_confirmed else
                    "Follow-up 'product description' search; URL-deduped against Search #1"
                ),
                "input": {
                    "missing_fields": list(missing_after1)[:10],
                    "reason": "no_mpn_confirmed" if not got_mpn_confirmed else "still_missing",
                },
                "output": {
                    "sources_found":    len(docs2),
                    "sources_selected": len(ranked2),
                    "sources": [{"url": d["url"], "title": d.get("title", ""), "preview": d["markdown"][:200]} for d in ranked2],
                },
                "context": None,
            })
            mpn_docs2   = [d for d in ranked2 if d.get("mpn_confirmed")]
            brand_docs2 = [d for d in ranked2 if not d.get("mpn_confirmed")]
            brand_fallback_pool.extend(brand_docs2)
            if mpn_docs2:
                got_mpn_confirmed = True
                o_dict = fill_missing_specs(o_dict, mpn_docs2, aspect_df, gemini_llm)
        else:
            _step("tavily2", f"Skipped — Search #1 found MPN-confirmed pages and filled {len(missing_before) - len(missing_after1)} specs")
            s2_trace.append({
                "step": "tavily2", "phase": "stage2",
                "label": "Tavily Search #2 (skipped)",
                "description": f"Skipped — MPN-confirmed docs from Search #1 filled {len(missing_before) - len(missing_after1)} specs",
                "input": {}, "output": {"skipped": True}, "context": None,
            })

        # ── Search #3: FORCE escalation if no MPN-confirmed found ─
        # Same rule as S2: never accept tier-2 as final answer without exhausting all three queries.
        missing_after2  = set(get_missing_or_junk_keys(o_dict, aspect_df))
        fitment_missing = missing_after2 & _FITMENT_FIELDS
        docs3: list     = []
        ranked3: list   = []
        # RULE: S3 runs if (a) no MPN-confirmed yet, OR (b) fields still missing,
        # OR (c) fitment fields are incomplete.
        run_s3 = not got_mpn_confirmed or bool(fitment_missing) or len(missing_after2) > 3
        if not has_mpn:
            _step("tavily3", "Skipped — no valid MPN found; searches cannot reliably identify this product")
            s2_trace.append({
                "step": "tavily3", "phase": "stage2",
                "label": "Tavily Search #3 (skipped)",
                "description": "Skipped — no valid MPN found",
                "input": {}, "output": {"skipped": True, "skipped_reason": "No valid MPN"}, "context": None,
            })
        elif run_s3:
            reason3 = sorted(fitment_missing) if fitment_missing else "no_mpn_confirmed"
            _step("tavily3", f"Running specification search" + (f" for fitment: {reason3}" if fitment_missing else " (no MPN-confirmed yet)"))
            docs3   = third_combined_search(llm_output, list(missing_after2), is_oem=is_oem)
            ranked3 = _rank_docs(docs3, list(missing_after2), seen_urls, max_docs=3)
            ranked3 = _dedup_across_docs(ranked3)
            all_docs.extend(docs3)
            seen_urls.update(d["url"] for d in docs3)
            _step("tavily3", f"Found {len(docs3)} sources, selected top {len(ranked3)} by relevance")
            mpn_docs3   = [d for d in ranked3 if d.get("mpn_confirmed")]
            brand_docs3 = [d for d in ranked3 if not d.get("mpn_confirmed")]
            brand_fallback_pool.extend(brand_docs3)
            if mpn_docs3:
                got_mpn_confirmed = True
                o_dict = fill_missing_specs(o_dict, mpn_docs3, aspect_df, gemini_llm)
            s2_trace.append({
                "step": "tavily3", "phase": "stage2",
                "label": "Tavily Search #3 (product specification)",
                "description": (
                    f"Escalated — no MPN-confirmed pages in S1/S2; trying 'product specification' query"
                    if not got_mpn_confirmed else
                    f"Fitment-focused specification search for: {sorted(fitment_missing)}"
                ),
                "input": {
                    "missing": list(missing_after2)[:10],
                    "fitment_missing": sorted(fitment_missing),
                    "reason": "no_mpn_confirmed" if not got_mpn_confirmed else "fitment_missing",
                },
                "output": {
                    "sources_found":    len(docs3),
                    "sources_selected": len(ranked3),
                    "mpn_confirmed_count": len(mpn_docs3),
                    "sources": [{"url": d["url"], "title": d.get("title", ""), "preview": d["markdown"][:200]} for d in ranked3],
                },
                "context": None,
            })
        else:
            _step("tavily3", "Skipped — MPN-confirmed pages found and fitment fields already filled")
            s2_trace.append({
                "step": "tavily3", "phase": "stage2",
                "label": "Tavily Search #3 (skipped)",
                "description": "Skipped — MPN-confirmed sources found and fitment fields already filled",
                "input": {}, "output": {"skipped": True}, "context": None,
            })

        # ── Brand+specs fallback — only after all MPN searches exhausted ──────
        # Collect brand+specs docs from all three searches, rank by remaining coverage,
        # then fill any still-missing fields in a single low-confidence pass.
        missing_after3_final = set(get_missing_or_junk_keys(o_dict, aspect_df))
        if missing_after3_final and brand_fallback_pool:
            # Pass empty set — brand docs haven't been sent to LLM yet; seen_urls would block all of them
            ranked_brand = _rank_docs(brand_fallback_pool, list(missing_after3_final), set(), max_docs=3)
            ranked_brand = _dedup_across_docs(ranked_brand)
            if ranked_brand:
                _step("fill", f"Brand+specs fallback: filling {len(missing_after3_final)} remaining fields from {len(ranked_brand)} medium-confidence sources")
                o_dict = fill_missing_specs(o_dict, ranked_brand, aspect_df, gemini_llm)
        elif not got_mpn_confirmed:
            _step("fill", "No MPN-confirmed sources found across all searches — brand+specs fallback pool also empty")

        # Capture what was actually filled
        newly_filled_specs = {
            k: v for k, v in o_dict.get("item_specs", {}).items()
            if k not in specs_before_fill or not str(specs_before_fill.get(k, "")).strip()
        }
        score_after_specs = score_listing(o_dict, aspect_df, cat_results)
        state["o_dict"] = o_dict
        _step("fill", "Specs filled", data={
            "item_specs":     o_dict["item_specs"],
            "score_after":    score_after_specs,
            "original_specs": main_dict["item_specs"],
        })
        s2_trace.append({
            "step": "fill", "phase": "stage2",
            "label": "Spec Fill (Gemini LLM)",
            "description": "LLM read Tavily sources and extracted values for missing item specific fields",
            "input": {
                "missing_fields": list(missing_before),
                "schema_used":    "(text_single, text_multi, number_single buckets)",
            },
            "output": {
                "newly_filled":   newly_filled_specs,
                "still_missing":  list(get_missing_or_junk_keys(o_dict, aspect_df))[:15],
                "score_after":    score_after_specs.get("health_score"),
                "specs_improvement": score_after_specs["breakdown"]["item_specs"]["score"] - score_before["breakdown"]["item_specs"]["score"],
            },
            "context": [{"url": d["url"], "title": d.get("title", "")} for d in (ranked1 + ranked2)[:8]],
        })

    # ── Inject fitment (Year/Make/Model) into specs for title optimization ─────
    # Priority: listing title > Tavily docs.
    # 1. Title is the seller's own words — extract Make/Model/Year from it first.
    # 2. Tavily docs fill any gaps the title doesn't have (e.g. year range).
    _junk_vals = {"", "does not apply", "n/a", "none", "unknown", "-"}
    injected   = {}

    # Source 1: listing title
    title_fitment = _extract_from_title(o_dict.get("title", ""))
    for fld, val in title_fitment.items():
        existing = str(o_dict["item_specs"].get(fld, "")).strip().lower()
        if not existing or existing in _junk_vals:
            o_dict["item_specs"][fld] = val
            injected[fld] = val

    # Source 2: Tavily docs — only for fields still missing after title extraction
    if all_docs:
        tavily_fitment = _extract_fitment_from_docs(all_docs, brand_list=llm_output.get("brand_list", []))
        for fld, val in tavily_fitment.items():
            existing = str(o_dict["item_specs"].get(fld, "")).strip().lower()
            if not existing or existing in _junk_vals:
                o_dict["item_specs"][fld] = val
                injected[fld] = val

    if injected:
        _step("fitment", f"Fitment injected for title: {injected}")

    # Current score for title/description (uses latest o_dict)
    current_score = score_listing(o_dict, aspect_df, cat_results)

    # ── Title optimization ────────────────────────────────────────────────────
    if do_title:
        _step("title", "Optimizing title...")
        optimized_title = optimize_title(o_dict, current_score, groq_llm)
        state["optimized_title"] = optimized_title
        _step("title", "Title optimized", data={
            "original":  main_dict["title"],
            "optimized": optimized_title,
        })
        s2_trace.append({
            "step": "title", "phase": "stage2",
            "label": "Title Optimization (Groq LLM)",
            "description": "LLM rewrote title following eBay Motors SEO formula: Brand + Part + Position + for + Year + Make + Model + MPN",
            "input": {
                "original_title": main_dict["title"],
                "issues":         current_score["breakdown"]["title"].get("issues", []),
                "formula_fields": {
                    k: o_dict.get("item_specs", {}).get(k, "")
                    for k in ["Brand", "Make", "Model", "Year", "Manufacturer Part Number", "Placement on Vehicle"]
                },
            },
            "output": {
                "optimized_title": optimized_title,
                "char_count":      len(optimized_title),
                "char_limit":      80,
            },
            "context": None,
        })

    # ── Description optimization ──────────────────────────────────────────────
    if do_desc:
        # Use pre-built description from Stage 1 audit if available (saves LLM call)
        prebuilt = o_dict.pop("_prebuilt_description", None)
        if prebuilt:
            _step("description", "Applying pre-optimized description (from audit)...")
            optimized_desc = prebuilt
            desc_source = "pre-built by Stage 1 audit (no extra LLM call)"
        else:
            _step("description", "Optimizing description...")
            optimized_desc = optimize_description(o_dict, current_score, gemini_llm)
            desc_source = "generated by Gemini LLM"
        o_dict["description"]            = optimized_desc
        state["optimized_description"]   = optimized_desc
        state["o_dict"]                  = o_dict
        _step("description", "Description optimized", data={
            "optimized": optimized_desc,
        })
        s2_trace.append({
            "step": "description", "phase": "stage2",
            "label": "Description Optimization",
            "description": f"Description rewritten following eBay Motors policy ({desc_source})",
            "input": {
                "original_description": (main_dict.get("description") or "")[:400],
                "issues": current_score["breakdown"]["description"].get("issues", []),
            },
            "output": {
                "optimized_description": optimized_desc[:600],
                "word_count":            len(optimized_desc.split()),
                "source":                desc_source,
            },
            "context": None,
        })

    # Store all Tavily docs + stage2 trace in state (used by /verify endpoint)
    state["tavily_docs"] = all_docs
    state["trace"].extend(s2_trace)

    # Final re-score with everything applied
    final_score = score_listing(o_dict, aspect_df, cat_results)

    # Summarise what was filled
    orig_specs    = main_dict["item_specs"]
    enrich_specs  = o_dict["item_specs"]
    newly_filled  = [k for k in enrich_specs if k not in orig_specs or not orig_specs[k]]
    still_missing = get_missing_or_junk_keys(o_dict, aspect_df)
    mpn_warning   = state.get("audit_trail", {}).get("mpn", {}).get("warning")

    result = {
        "selection":             selection,
        "item_id":               main_dict.get("item_id"),
        "original_title":        main_dict["title"],
        "optimized_title":       state.get("optimized_title"),
        "optimized_description": state.get("optimized_description"),
        "score_before":          score_before,
        "score_after":           final_score,
        "item_specs_original":   orig_specs,
        "item_specs_enriched":   enrich_specs,
        "matched_category":      score_before["matched_category"],
        "category_corrected":    not score_before["category_correct"],
        "missing_spec_keys":     score_before["missing_spec_keys"],
        # Report data
        "fill_summary": {
            "newly_filled":  newly_filled,
            "still_missing": still_missing,
            "mpn_warning":   mpn_warning,
        },
        "audit_trail": state.get("audit_trail", {}),
    }

    push({"type": "result", "data": result})
    return result


# ══════════════════════════════════════════════════════════════════════════════
# ADMIN — Pipeline trace retrieval & optimization verification
# ══════════════════════════════════════════════════════════════════════════════

def get_pipeline_trace(state: dict) -> dict:
    """Return the full pipeline trace stored in state."""
    main_dict  = state.get("main_dict", {})
    o_dict     = state.get("o_dict", {})
    score_before = state.get("score_before", {})
    llm_output = state.get("llm_output", {})
    return {
        "trace":        state.get("trace", []),
        "summary": {
            "item_id":          main_dict.get("item_id"),
            "original_title":   main_dict.get("title"),
            "optimized_title":  state.get("optimized_title") or o_dict.get("title"),
            "original_score":   score_before.get("health_score"),
            "search_query":     llm_output.get("search_query"),
            "brand_list":       llm_output.get("brand_list", []),
            "mpn_list":         llm_output.get("mpn_oem_list", []),
            "tavily_docs_count":len(state.get("tavily_docs", [])),
        }
    }


def _check_title_formula(title: str, specs: dict) -> dict:
    """Deterministic title formula checker — no LLM needed."""
    checks = []
    t_len  = len(title)
    title_low = title.lower()

    checks.append({
        "label": f"Length: {t_len}/80 chars",
        "ok": 40 <= t_len <= 80,
        "note": ("Optimal" if 60 <= t_len <= 80 else
                 "Too short — use all 80 chars for keyword coverage" if t_len < 40 else
                 "Too long — eBay truncates at 80 chars" if t_len > 80 else
                 "Acceptable but could be longer"),
    })

    has_for = " for " in title_low or " fits " in title_low
    checks.append({
        "label": "Uses 'for'/'fits' keyword",
        "ok": has_for,
        "note": "VeRO compliant — 'for' keyword present" if has_for else
                "MISSING — aftermarket parts MUST use 'for' before Make/Model (VeRO policy)",
    })

    has_full_year = bool(re.search(r'\b(19|20)\d{2}\b', title))
    checks.append({
        "label": "4-digit year present",
        "ok": has_full_year,
        "note": "OK" if has_full_year else
                "Use full 4-digit year (e.g. 1987-1991) — 2-digit years miss eBay year-filter searches",
    })

    bad = re.findall(r'[*!&^%]|===|L@@K|FREE\s+SHIPPING|WOW\b|MUST\s+SEE', title, re.I)
    checks.append({
        "label": "No forbidden symbols/phrases",
        "ok": not bad,
        "note": "Clean" if not bad else f"Forbidden found: {list(set(bad))}",
    })

    words = title.split()
    all_caps = [w for w in words if w.isupper() and len(w) > 2 and not re.match(r'^[A-Z0-9]{2,5}$', w)]
    checks.append({
        "label": "Title Case (no unnecessary ALL CAPS)",
        "ok": len(all_caps) == 0,
        "note": "OK" if not all_caps else f"ALL CAPS words: {all_caps}",
    })

    freq: dict = {}
    for w in [w.lower().strip("()[],-") for w in words if len(w) > 3]:
        freq[w] = freq.get(w, 0) + 1
    stuffed = [w for w, c in freq.items() if c > 1]
    checks.append({
        "label": "No keyword stuffing",
        "ok": not stuffed,
        "note": "OK" if not stuffed else f"Repeated words: {stuffed}",
    })

    return {"checks": checks, "title": title, "char_count": t_len}


_VERIFY_SYSTEM = """You are an eBay listing optimization fact-checker.

Given an optimized eBay listing and reference documents fetched from the web,
verify each newly-filled item spec value.

For each spec in "Specs to Verify":
1. Search the reference documents for evidence of the spec value.
2. Return a structured verification for each spec.

Output STRICTLY this JSON (no markdown):
{
  "verifications": {
    "SpecName": {
      "value": "the value we filled",
      "verified": true or false or null,
      "confidence": "high" or "medium" or "low" or "not_found",
      "source_url": "url or null",
      "note": "one sentence explanation"
    }
  },
  "summary": "one sentence overall assessment of verification results"
}

verified: true = value confirmed in docs, false = contradicted by docs, null = not found."""

_VERIFY_HUMAN = """Optimized Title: {title}

Specs to Verify (newly filled during optimization):
{specs_to_verify}

Original Specs (from eBay listing — do NOT re-verify these):
{original_specs}

Reference Documents ({doc_count} sources):
{context}

Verify each filled spec against the reference documents:"""


def verify_optimization(state: dict) -> dict:
    """
    Admin tool: verify optimized specs against Tavily reference docs.
    Runs a deterministic title formula check + LLM spec verification.
    """
    main_dict  = state.get("main_dict", {})
    o_dict     = state.get("o_dict", {})
    docs       = state.get("tavily_docs", [])
    llm_output = state.get("llm_output", {})

    orig_specs = main_dict.get("item_specs", {}) or {}
    opt_specs  = o_dict.get("item_specs", {})  or {}
    opt_title  = (state.get("optimized_title") or
                  o_dict.get("title") or
                  main_dict.get("title", ""))

    # Deterministic title check (no LLM)
    title_check = _check_title_formula(opt_title, opt_specs)

    # Specs NEWLY FILLED by optimization (not in original or were junk)
    junk = {"", "does not apply", "n/a", "none", "unknown", "-"}
    newly_filled = {
        k: v for k, v in opt_specs.items()
        if k not in orig_specs or str(orig_specs.get(k, "")).strip().lower() in junk
    }

    # If no Tavily docs cached, try fetching now
    if not docs and llm_output.get("search_query"):
        try:
            docs = first_combined_search(llm_output)
        except Exception:
            docs = []

    if not newly_filled:
        return {
            "title_check":   title_check,
            "verifications": {},
            "sources_used":  len(docs),
            "summary":       "No newly filled specs to verify — optimization did not fill any specs (or run 'Full Optimization' first).",
            "sources": [{"url": d["url"], "title": d.get("title", "")} for d in docs[:8]],
        }

    if not docs:
        return {
            "title_check":   title_check,
            "verifications": {k: {"value": v, "verified": None, "confidence": "not_found",
                                  "source_url": None, "note": "No Tavily sources available — run optimization first"}
                              for k, v in newly_filled.items()},
            "sources_used":  0,
            "summary":       "No reference documents found — cannot verify spec values.",
            "sources": [],
        }

    context = "\n\n".join(
        f"[SOURCE {i+1}] {d['url']}\nTitle: {d.get('title', '')}\n{d['markdown'][:700]}\n{'─'*40}"
        for i, d in enumerate(docs[:6])
    )

    _, _, gemini_llm = _build_llms()
    try:
        chain = ChatPromptTemplate.from_messages([
            ("system", _VERIFY_SYSTEM),
            ("human",  _VERIFY_HUMAN),
        ]) | gemini_llm | JsonOutputParser()

        result = chain.invoke({
            "title":           opt_title,
            "specs_to_verify": json.dumps(newly_filled, ensure_ascii=False, indent=2),
            "original_specs":  json.dumps({k: v for k, v in orig_specs.items()
                                           if str(v).strip().lower() not in junk},
                                          ensure_ascii=False, indent=2),
            "doc_count":       len(docs[:6]),
            "context":         context,
        })
    except Exception as e:
        result = {
            "verifications": {k: {"value": v, "verified": None, "confidence": "low",
                                  "source_url": None, "note": f"Verification error: {e}"}
                              for k, v in newly_filled.items()},
            "summary": f"LLM verification failed: {e}",
        }

    return {
        "title_check":   title_check,
        "verifications": result.get("verifications", {}),
        "sources_used":  len(docs),
        "summary":       result.get("summary", ""),
        "sources": [{"url": d["url"], "title": d.get("title", "")} for d in docs[:8]],
    }
