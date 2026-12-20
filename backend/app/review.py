"""
Listing review engine — finds dirty data and accepts only the right values.

Ported from the proven notebook flows:
  • item_spec_extract.ipynb  → eBay reviewer  (semantic aspect mapping, junk
    detection, MPN/metadata extraction, Python title-length guardrail)
  • temu_item_spec.ipynb     → Temu reviewer  (IP/brand-title rule, condition
    prohibition, compliance & hazmat flags, description bullets) + Gemini
    Vision screenshot extraction.

Both reviewers return structured JSON with per-dimension scores, the exact
junk fields found, semantically-mapped missing aspects, cleaned metadata
(mpn_list / brand_list / search_query), and a human-readable markdown report.

Usage:
    from .review import review_ebay_listing, review_temu_listing, extract_temu_screenshot
"""

import json
import re
from typing import Optional

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field


# ══════════════════════════════════════════════════════════════════════════════
# Shared Python guardrails — compute facts BEFORE the LLM so it can't miscount
# ══════════════════════════════════════════════════════════════════════════════

def _title_evaluation(title: str, max_chars: int = 80, ideal_min: int = 60) -> str:
    """Pre-computed exact title length verdict. LLMs miscount characters —
    we do the math and tell the model to trust it absolutely."""
    n = len(title)
    if ideal_min <= n <= max_chars:
        return f"{n} characters. This is PERFECT ({ideal_min}-{max_chars}). Do NOT penalize length."
    if n > max_chars:
        return f"{n} characters. TOO LONG (>{max_chars}). Bad for mobile users and search truncation."
    return f"{n} characters. TOO SHORT (<{ideal_min}). More detail can be added to improve CTR."


_JUNK_VALUES = {
    "does not apply", "doesnt apply", "na", "n/a", "none", "null",
    "unknown", "-", "", " ", "not applicable", "see description",
}

# Warehouse/tracking ID shapes that sellers paste into MPN/spec fields.
# Real MPNs are 5-20 alphanum chars; these patterns are platform noise.
_TRACKING_ID_RE = re.compile(
    r"^(?:SKU[-_ ]?|WH[-_ ]?|LOC[-_ ]?|BIN[-_ ]?)[A-Z0-9]+$"
    r"|^[A-Z]\d[A-Z]\d{4}[A-Z]\d{2}$",       # e.g. K1M5540G11 (Temu item IDs)
    re.IGNORECASE,
)


def _detect_junk_fields(flat_data: dict) -> list:
    """Python-side junk detection — deterministic, runs before the LLM.
    Returns list of {'field', 'value', 'reason'} dicts."""
    junk = []
    for key, value in flat_data.items():
        if key in ("product_title", "title", "description", "category", "categories"):
            continue
        sval = str(value).strip() if not isinstance(value, list) else ", ".join(map(str, value))
        low  = sval.lower()
        if low in _JUNK_VALUES:
            junk.append({"field": key, "value": sval, "reason": "placeholder/junk value"})
        elif _TRACKING_ID_RE.match(sval):
            junk.append({"field": key, "value": sval, "reason": "warehouse/tracking ID masquerading as spec"})
        elif key.lower() in ("manufacturer part number", "mpn") and len(sval) < 4:
            junk.append({"field": key, "value": sval, "reason": "too short to be a real MPN"})
        elif key.lower() in ("manufacturer part number", "mpn") and sval.lower() == str(flat_data.get("Brand", "")).lower():
            junk.append({"field": key, "value": sval, "reason": "brand name placed in MPN field"})
    return junk


def _semantic_aspect_map() -> dict:
    """Known cross-platform field-name equivalences. The LLM extends this
    semantically; these are the deterministic anchors."""
    return {
        "OEM Number": "OE/OEM Part Number",
        "OEM number": "OE/OEM Part Number",
        "OE Number": "OE/OEM Part Number",
        "Reference OE/OEM Number": "OE/OEM Part Number",
        "Placement Option": "Placement on Vehicle",
        "Position": "Placement on Vehicle",
        "Auto part position": "Placement on Vehicle",
        "Manufacturer": "Brand",
        "Part Number": "Manufacturer Part Number",
        "Interchange Number": "Interchange Part Number",
        "Colour": "Color",
        "Material": "Wheel Material",
    }


def _premap_aspects(flat_data: dict, primary_aspects: list) -> dict:
    """Deterministic first pass: mark each required aspect Found/Missing using
    exact + known-synonym matching. The LLM only has to judge the leftovers."""
    mapping   = _semantic_aspect_map()
    data_keys = {k.strip().lower(): k for k in flat_data.keys()}
    # Add synonym-resolved keys
    for raw, canonical in mapping.items():
        if raw.strip().lower() in data_keys:
            data_keys.setdefault(canonical.strip().lower(), data_keys[raw.strip().lower()])

    found, missing = {}, []
    for aspect in primary_aspects:
        key = aspect.strip().lower()
        if key in data_keys:
            src = data_keys[key]
            val = flat_data.get(src)
            if val is not None and str(val).strip().lower() not in _JUNK_VALUES:
                found[aspect] = {"source_field": src, "value": val}
                continue
        missing.append(aspect)
    return {"found": found, "missing": missing}


# ══════════════════════════════════════════════════════════════════════════════
# eBay reviewer — from item_spec_extract.ipynb (the proven version)
# ══════════════════════════════════════════════════════════════════════════════

_EBAY_REVIEW_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
"""You are an elite Automotive E-commerce Data Architect specializing in eBay Motors
listing quality. Your objective is to audit an extracted product listing and generate
a structured JSON report. eBay search is driven by exact item specifics, accurate MPNs,
and keyword-rich titles within the 80-char limit.

### CRITICAL DIRECTIVES & MAPPING RULES:
1. SEMANTIC ASPECT MAPPING:
   - You receive RAW INPUT (extracted data) and PRIMARY ASPECTS (required eBay fields).
   - DO NOT penalize for exact name mismatches. Use semantic mapping.
   - Example matches: 'OEM Number' = 'OE/OEM Part Number', 'Placement Option' /
     'Position' = 'Placement on Vehicle', 'Manufacturer' = 'Brand'.
   - A PRE-MAPPED result is provided — trust it as the baseline; you only re-judge
     aspects it marked missing (the raw data may contain them under an unusual name).

2. MPN & METADATA STRICT RULES:
   - MPNs and OEM numbers are standard industry codes (e.g. '95563116300').
   - DO NOT include platform tracking IDs, SKU codes, or warehouse IDs in mpn_list
     or search_query. The PRE-DETECTED JUNK list flags these — trust it.
   - If the MPN field contains a brand name, model name, or random string, it is
     NOT a valid MPN — exclude it and note it in junk detection.

3. TITLE OPTIMIZATION FORMULA (Max 80 chars):
   - Format: [Brand] + [Part Type] + [Placement] + [Key Specs] + [Year/Make/Model] + [MPN].
   - Consolidate years: '2006 2007 2008' -> '06-08'.
   - Remove spam words, wrong spelling, mixed languages, improper casing
     (actual brand names like BMW are fine).
   - Do NOT compute title length yourself; trust the PRE-COMPUTED TITLE EVALUATION.

4. SEARCH QUERY:
   - Generate an authoritative query: Brand + MPN + Part Type + keyword
     'product specifications'. Add key dimensions ONLY if they add search value.
   - Also generate search_query_simple: the bare MPN alone (hits OEM catalogs)."""),

    ("human",
"""### RAW INPUT JSON (Extracted Data):
{flat_data}

### REQUIRED PRIMARY ASPECTS:
{primary_aspects}

### PRE-COMPUTED FACTS (TRUST THESE ABSOLUTELY):
- Exact Title Evaluation: {title_evaluation}
- Pre-detected Junk Fields: {junk_fields}
- Pre-mapped Aspects (deterministic pass): {premapped}

### EVALUATION CRITERIA (Total 100 Pts):

1. Title Review (Max 30 pts):
   - Deduct for >80 chars, spam words, individual years instead of ranges,
     wrong spelling, mixed languages, improper casing.
   - Provide `corrected_title` using the system formula.

2. Item Specific Review (Max 40 pts):
   - Start from the pre-mapped result. Re-check ONLY the missing list against the
     raw data using semantic matching — move any that are actually present.
   - Deduct points only for aspects genuinely absent from the raw data.

3. Junk Data Detection (Max 15 pts):
   - Confirm/extend the pre-detected junk list. Flag 'N/A', 'Unknown', tracking IDs,
     brand names in MPN fields, values identical to the title.

4. Data Quality Review (Max 15 pts):
   - Flag redundant fields, spelling errors, badly formatted fitment data.
   - DO NOT penalize 'Origin' or 'Country of Manufacture' fields.

5. Search Query & Metadata (based on CORRECTED data):
   - Extract final valid MPN(s)/OEMs and Brand(s) into lists.
   - If no valid MPN exists, mpn_list must be ["NO MPN DETECTED"].

### OUTPUT FORMAT — ONLY valid JSON matching this exact structure:
{{
  "title_review": {{"score": <int>, "issues": ["<string>"], "corrected_title": "<string>"}},
  "item_spec_review": {{"score": <int>, "missing_aspects": ["<string>"], "details": "<semantic mapping explanation>"}},
  "junk_data_detection": {{"score": <int>, "junk_fields": ["<string>"], "details": "<string>"}},
  "data_quality": {{"score": <int>, "issues": ["<string>"]}},
  "metadata": {{"mpn_list": ["<valid MPNs only>"], "brand_list": ["<string>"], "search_query": "<string>", "search_query_simple": "<bare MPN>"}},
  "optimization_opportunity": <int total missed points>,
  "markdown_report": "### Listing Audit & Business Impact\\n\\n**1. Technical Audit**\\n- **Title**: <issue>\\n- **Item Specifics**: <summary>\\n- **Optimization Opportunity**: <int>%\\n\\n**2. Impact Analysis**\\n- Search Visibility: [High/Medium/Low Risk] - <why>\\n- Click-Through Rate: [High/Medium/Low Risk] - <why>\\n- Return Rate: [High/Medium/Low Risk] - <why>\\n\\n**3. Actionable Recommendation**: <string>"
}}""")
])


def review_ebay_listing(flat_data: dict, primary_aspects: list, llm) -> dict:
    """
    Audit an eBay listing: find dirty data, semantically map aspects, extract
    clean metadata. Python guardrails pre-compute title length, junk fields,
    and aspect mapping so the LLM judges rather than counts.
    """
    if isinstance(flat_data, str):
        try:
            flat_data = json.loads(flat_data)
        except json.JSONDecodeError:
            flat_data = {}

    title      = flat_data.get("product_title") or flat_data.get("title", "")
    junk_pre   = _detect_junk_fields(flat_data)
    premapped  = _premap_aspects(flat_data, primary_aspects)

    chain  = _EBAY_REVIEW_PROMPT | llm | JsonOutputParser()
    result = chain.invoke({
        "flat_data":        json.dumps(flat_data, ensure_ascii=False),
        "primary_aspects":  json.dumps(primary_aspects),
        "title_evaluation": _title_evaluation(title, max_chars=80, ideal_min=60),
        "junk_fields":      json.dumps(junk_pre, ensure_ascii=False),
        "premapped":        json.dumps(premapped, ensure_ascii=False),
    })

    # Post-guard: never let a tracking ID through into mpn_list
    meta = result.get("metadata", {})
    meta["mpn_list"] = [
        m for m in meta.get("mpn_list", [])
        if m and not _TRACKING_ID_RE.match(str(m).strip())
    ] or ["NO MPN DETECTED"]
    result["metadata"] = meta
    result["_python_junk_precheck"] = junk_pre
    result["_python_premapped"]     = premapped
    return result


# ══════════════════════════════════════════════════════════════════════════════
# Temu — Gemini Vision screenshot extraction (from temu_item_spec.ipynb)
# ══════════════════════════════════════════════════════════════════════════════

class TemuProductData(BaseModel):
    product_title: str = Field(description="Exact product title from screenshot")
    category: str = Field(description="eBay-style hierarchical category, e.g. "
        "'eBay Motors : Parts & Accessories : Car & Truck Parts & Accessories : Brakes & Brake Parts : Brake Pads'")
    product_details: dict = Field(
        description="Technical specs ONLY, exactly as labeled in the image. "
                    "Do NOT include 'Color' or 'Size' unless those words are explicitly "
                    "written as spec labels (Temu reuses them for variant pickers)."
    )


_TEMU_VISION_PROMPT = """You are an e-commerce data extraction assistant.

You will be given a screenshot of a Temu product listing, including the product
title and visible product description/specifications.

Extract product data EXACTLY as it appears and output ONLY structured JSON per
the provided schema. No explanations or filler.

Rules:
- Do NOT add, rewrite, or optimize any product information.
- Do NOT invent specifications — only include what is explicitly labeled.
- Do NOT include seller information or seller notes.
- Temu variant pickers reuse the words 'Color' and 'Size' for option codes
  (e.g. Color: 'D1113', Size: 'Select-Max'). These are NOT real specs —
  exclude them unless the value is an actual color/size.

Instructions:
1. Extract `product_title` exactly as shown.
2. Generate `category` in eBay hierarchical format, inferred from the product type.
3. Extract `product_details`: OEM numbers, brand, model, placement, position,
   origin, material, dimensions — only fields explicitly visible.
"""


def extract_temu_screenshot(image_b64: str, llm) -> dict:
    """
    Extract structured product data from a Temu listing screenshot.
    image_b64: base64-encoded PNG/JPEG string.
    llm: a vision-capable model (gemini-2.5-flash / flash-lite).
    Returns flat_data dict ready for review_temu_listing.
    """
    structured = llm.with_structured_output(TemuProductData)
    message = HumanMessage(content=[
        {"type": "text", "text": _TEMU_VISION_PROMPT},
        {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}"}},
    ])
    result = structured.invoke([message])
    flat = {
        "product_title": result.product_title,
        "category":      result.category,
        **result.product_details,
    }
    # Strip Temu variant-picker junk that slipped through
    for junk_key in ("Item ID", "SKU"):
        flat.pop(junk_key, None)
    return flat


# ══════════════════════════════════════════════════════════════════════════════
# Temu reviewer — from temu_item_spec.ipynb prompt2 (Temu-specific rules)
# ══════════════════════════════════════════════════════════════════════════════

_TEMU_REVIEW_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
"""You are an expert mechanic mixed with an e-commerce strategist — direct, precise,
and focused on reducing return rates. Audit an extracted automotive product listing,
optimize it for Temu's mobile-first algorithm, and generate a structured JSON report.

Temu is driven by visual discovery, exact fitment, algorithmic discount pushes, and
strict legal compliance. High return rates from bad fitment or IP violations
instantly kill listing visibility.

### CRITICAL DIRECTIVES & MAPPING RULES:

1. TITLE OPTIMIZATION FORMULA (70-100 chars):
   - Format MUST be: [Core Part Name] + ["Fits"/"Compatible with" + Year/Make/Model]
     + [Placement/Position] + [OEM Part Number]
   - FRONT-LOAD the core part name in the first 50 characters.
   - BRAND COMPLIANCE (IP RULE): NEVER start the title with a vehicle brand
     (e.g. "Honda Control Arm"). Use "Fits" or "Compatible with" for aftermarket parts.
   - Translate 'Left/Right' to 'Driver Side' / 'Passenger Side'.
   - Consolidate year lists: '2006 2007 2008' -> '06-08'.
   - Do NOT compute title length yourself; trust the PRE-COMPUTED TITLE EVALUATION.

2. DESCRIPTION OPTIMIZATION (scannable & technical):
   - Short bullet points only. Must include a Direct Substitute Statement
     (what OEM part it replaces), materials, installation requirements,
     and a Mini-Spec Sheet.

3. LEGAL COMPLIANCE & HAZMAT:
   - Flag safety-critical parts (airbags, headlights, seatbelts, brake components,
     lithium batteries) that lack DOT / FMVSS / CE / RoHS marks or Hazmat labels.

4. CONDITION & INVENTORY STRICT RULES:
   - Temu PROHIBITS used and refurbished goods. Any non-new condition is a
     critical failure — deduct all condition points and flag prominently.

5. SEMANTIC ASPECT MAPPING:
   - Match raw data to primary aspects semantically ('OEM Number' = 'OE/OEM Part Number',
     'Position' = 'Placement on Vehicle'). A PRE-MAPPED result is provided — trust it
     as baseline and only re-judge the missing list.
   - DO NOT include platform tracking IDs or warehouse SKUs in mpn_list or search_query.
     The PRE-DETECTED JUNK list flags these — trust it."""),

    ("human",
"""### RAW INPUT JSON (Extracted Data):
{flat_data}

### REQUIRED PRIMARY ASPECTS:
{primary_aspects}

### PRE-COMPUTED FACTS (TRUST THESE ABSOLUTELY):
- Exact Title Evaluation: {title_evaluation}
- Pre-detected Junk Fields: {junk_fields}
- Pre-mapped Aspects (deterministic pass): {premapped}

### EVALUATION CRITERIA (Total 100 Pts):

1. Title Review (Max 20 pts):
   - Deduct if >100 chars, starts with vehicle brand (IP violation), lacks placement,
     keyword stuffing, or spelling errors.
   - Provide `corrected_title` using the strict Temu formula.

2. Item Specific Review (Max 20 pts):
   - Compare against PRIMARY ASPECTS using the pre-mapped baseline.
   - Deduct for missing Year/Make/Model fitment, OEM/Interchange numbers,
     Placement, Major Material, or Dimensions.

3. Description Review (Max 20 pts):
   - Deduct for walls of text or missing technical data.
   - Provide `corrected_description_bullets`: direct substitute statement,
     material/durability benefits, mini-spec sheet.

4. Compliance & Safety Check (Max 15 pts):
   - Flag hazardous/electronic/safety-critical parts lacking certifications.

5. Data Quality & Condition Review (Max 15 pts):
   - DEDUCT ALL if condition is Used/Refurbished (prohibited on Temu).

6. Junk Data Detection (Max 10 pts):
   - Confirm/extend the pre-detected junk list.

Search Query & Metadata (based on CORRECTED data):
- Extract final valid MPN(s)/OEMs and Brand(s). Generate an authoritative search
  query with part type, OEM number, and fitment details.

### OUTPUT FORMAT — ONLY valid JSON matching this exact structure:
{{
  "title_review": {{"score": <int>, "issues": ["<string>"], "corrected_title": "<string>"}},
  "item_spec_review": {{"score": <int>, "missing_aspects": ["<string>"], "details": "<string>"}},
  "description_review": {{"score": <int>, "issues": ["<string>"], "corrected_description_bullets": ["<string>"]}},
  "compliance_and_safety": {{"score": <int>, "flags": ["<string>"]}},
  "data_quality_and_inventory": {{"score": <int>, "issues": ["<string>"]}},
  "junk_data_detection": {{"score": <int>, "junk_fields": ["<string>"]}},
  "metadata": {{"mpn_list": ["<valid MPNs/OEMs only>"], "brand_list": ["<string>"], "search_query": "<string>"}},
  "optimization_opportunity": <int total missed points>,
  "markdown_report": "### Temu Listing Audit & Business Impact\\n\\n**1. Technical Audit**\\n- **Title**: <issue>\\n- **Specs & Description**: <summary>\\n- **Compliance**: <flags>\\n- **Optimization Opportunity**: <int>%\\n\\n**2. Impact Analysis**\\n- Search Visibility: [High/Medium/Low Risk] - <why>\\n- Return Rate: [High/Medium/Low Risk] - <why>\\n- Account Suspension Risk: [High/Medium/Low Risk] - <IP/compliance explanation>\\n\\n**3. Actionable Recommendation**: <string>"
}}""")
])


def review_temu_listing(flat_data: dict, primary_aspects: list, llm) -> dict:
    """
    Audit a Temu listing with Temu-specific rules: IP/brand-title compliance,
    used-goods prohibition, hazmat/certification flags, mobile description format.
    Same Python guardrails as the eBay reviewer.
    """
    if isinstance(flat_data, str):
        try:
            flat_data = json.loads(flat_data)
        except json.JSONDecodeError:
            flat_data = {}

    title     = flat_data.get("product_title") or flat_data.get("title", "")
    junk_pre  = _detect_junk_fields(flat_data)
    premapped = _premap_aspects(flat_data, primary_aspects)

    chain  = _TEMU_REVIEW_PROMPT | llm | JsonOutputParser()
    result = chain.invoke({
        "flat_data":        json.dumps(flat_data, ensure_ascii=False),
        "primary_aspects":  json.dumps(primary_aspects),
        # Temu titles allow up to 100 chars, ideal 70-100
        "title_evaluation": _title_evaluation(title, max_chars=100, ideal_min=70),
        "junk_fields":      json.dumps(junk_pre, ensure_ascii=False),
        "premapped":        json.dumps(premapped, ensure_ascii=False),
    })

    meta = result.get("metadata", {})
    meta["mpn_list"] = [
        m for m in meta.get("mpn_list", [])
        if m and not _TRACKING_ID_RE.match(str(m).strip())
    ] or ["NO MPN DETECTED"]
    result["metadata"] = meta
    result["_python_junk_precheck"] = junk_pre
    result["_python_premapped"]     = premapped
    return result


# ══════════════════════════════════════════════════════════════════════════════
# Targeted enrichment — fill ONLY the reviewer's missing_aspects (notebook flow)
# ══════════════════════════════════════════════════════════════════════════════

_ENRICH_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
"""You are an Expert Automotive E-commerce Data Extractor.

### TASK:
Read the 'Reference Knowledge' documents and extract values ONLY for the
specified 'Missing Targets'.

### CRITICAL RULES:
1. NO GUESSING: if a target is not explicitly stated or clearly implied, output null.
2. CONSENSUS: if documents contradict each other on a target, output null.
3. CLEAN DATA: Title Case, concise values ('4', not 'It comes with 4').
4. ENGLISH ONLY: translate foreign values (Argento -> Silver, Alluminio -> Aluminium).

### OUTPUT:
ONLY a flat JSON object: keys = Missing Targets, values = findings or null."""),
    ("human",
"""**Missing Targets to Find:** {targets}

**Reference Knowledge (Top {n} Sources):** {context}

**Generate JSON:**""")
])


def enrich_from_review(flat_data: dict, docs: list, review_result: dict, llm,
                       max_docs: int = 3) -> dict:
    """
    Fill exactly the aspects the reviewer marked missing, from search docs.
    Mirrors the notebook's enrich_missing_aspects_from_review.
    """
    missing = review_result.get("item_spec_review", {}).get("missing_aspects", [])
    if not missing or not docs:
        return flat_data

    context = "\n".join(
        f"SOURCE: {d.get('url', 'Unknown')}\n{d.get('markdown', '')}\n{'-'*20}"
        for d in docs[:max_docs]
    )
    if not context.strip():
        return flat_data

    chain = _ENRICH_PROMPT | llm | JsonOutputParser()
    try:
        found = chain.invoke({
            "targets": json.dumps(missing),
            "context": context,
            "n":       min(len(docs), max_docs),
        })
    except Exception:
        return flat_data

    if found:
        clean = {
            k: v for k, v in found.items()
            if v is not None and (not isinstance(v, (list, str, dict)) or len(v) > 0)
        }
        flat_data.update(clean)
    return flat_data
