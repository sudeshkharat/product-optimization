"""
Query & Prompt debugger — compact output designed to be pasted back for analysis.

Shows:
  A. Metadata LLM: exact input -> exact output (query construction quality)
  B. Every query variant tested against Tavily with spec-richness scoring
  C. The exact fill prompt sent to the LLM and its RAW response
  D. Verdict table: which query earned its keep, which wasted an API call

Run:
    python debug_queries.py "https://www.ebay.com/itm/154900587271"
    python debug_queries.py "https://www.ebay.com/itm/154900587271" --skip-fill   (queries only, no LLM fill)
"""

import os
os.environ["OMP_NUM_THREADS"]      = "1"
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json, re, copy, hashlib, pathlib

SEP  = "-" * 68
SEP2 = "=" * 68


# ─────────────────────────────────────────────────────────────────────────────
# Spec-richness scorer — how many extractable spec signals does a doc contain?
# ─────────────────────────────────────────────────────────────────────────────

_SPEC_PATTERNS = {
    "key:value pairs":  r"[|:]\s*[A-Za-z0-9]",
    "part numbers":     r"\b\d{7,}\b",
    "dimensions+units": r"\b\d+(?:[.,]\d+)?\s*(?:mm|cm|in(?:ch)?|J\b)",
    "bolt patterns":    r"\b\d\s*[xX]\s*\d{2,3}(?:\.\d)?\b",
    "ET offsets":       r"\bET\s*\d{1,3}\b",
    "materials":        r"\b(?:allum?ini?um|alloy|steel|carbon|plastic|abs)\b",
    "colors/finish":    r"\b(?:silver|black|argento|nero|grey|gunmetal|gloss|matte|painted|polished)\b",
}

def spec_richness(text: str) -> dict:
    t = text.lower()
    hits = {}
    for name, pat in _SPEC_PATTERNS.items():
        n = len(re.findall(pat, t, re.IGNORECASE))
        if n:
            hits[name] = n
    return hits


def richness_score(text: str) -> int:
    return sum(spec_richness(text).values())


# ─────────────────────────────────────────────────────────────────────────────
# Load pipeline + cache
# ─────────────────────────────────────────────────────────────────────────────

def main(url: str, skip_fill: bool = False):
    from backend.app import pipeline as P
    from backend.app.config import (
        CAT_DF_PATH, ASPECT_DF_PATH, FAISS_ZIP_PATH, FAISS_EXTRACT_PATH, EMBEDDING_MODEL,
    )
    import zipfile
    import pandas as pd
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_community.vectorstores import FAISS

    print(f"{SEP2}\n QUERY & PROMPT DEBUGGER\n URL: {url}\n{SEP2}")

    # Resources
    P._cat_df    = pd.read_parquet(CAT_DF_PATH)
    P._aspect_df = pd.read_parquet(ASPECT_DF_PATH)
    if not FAISS_EXTRACT_PATH.exists():
        with zipfile.ZipFile(FAISS_ZIP_PATH, "r") as z:
            z.extractall(FAISS_EXTRACT_PATH)
    emb = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL, model_kwargs={"device": "cpu"},
                                encode_kwargs={"normalize_embeddings": True})
    P._vector_store = FAISS.load_local(str(FAISS_EXTRACT_PATH), emb, allow_dangerous_deserialization=True)

    groq_llm, audit_llm, gemini_llm = P._build_llms()

    # Cached SerpApi + metadata
    cache_dir = pathlib.Path("debug_cache"); cache_dir.mkdir(exist_ok=True)
    h = hashlib.md5(url.encode()).hexdigest()[:10]
    serp_cache, meta_cache = cache_dir / f"serp_{h}.json", cache_dir / f"meta_{h}.json"

    if serp_cache.exists():
        raw = json.loads(serp_cache.read_text(encoding="utf-8"))
    else:
        raw = P.get_ebay_product_details(url)
        serp_cache.write_text(json.dumps(raw), encoding="utf-8")
    main_dict = P.build_ebay_dict(raw, link=url)
    fmt_input = P.build_formatted_input(main_dict)

    # ── A. METADATA LLM — input vs output ────────────────────────────────────
    print(f"\n{SEP}\n A. METADATA EXTRACTION (query construction)\n{SEP}")
    print(f" LLM INPUT (formatted listing):")
    print(f"   {fmt_input[:600]}")

    if meta_cache.exists():
        llm_output = json.loads(meta_cache.read_text(encoding="utf-8"))
        print(" [cached metadata]")
    else:
        llm_output = P.extract_metadata(fmt_input, groq_llm)
        meta_cache.write_text(json.dumps(llm_output), encoding="utf-8")

    print(f"\n LLM OUTPUT:")
    for k in ("search_query", "search_query_simple", "mpn_oem_list", "brand_list", "category"):
        print(f"   {k:<22}: {llm_output.get(k)}")

    mpn_list   = [m for m in llm_output.get("mpn_oem_list", []) if m and "NO MPN" not in m.upper()]
    brand_list = llm_output.get("brand_list", [])
    if not mpn_list:
        print("\n [FATAL] No valid MPN — all searches would be skipped. Stopping.")
        return

    # Category + aspects + missing fields
    aspect_df, category_id, cat_results = P.resolve_category(llm_output)
    missing = P.get_missing_or_junk_keys(main_dict, aspect_df)
    print(f"\n Missing fields to fill ({len(missing)}): {missing}")

    # ── B. QUERY VARIANTS vs TAVILY ──────────────────────────────────────────
    print(f"\n{SEP}\n B. QUERY VARIANTS — what each earns from Tavily\n{SEP}")

    brand = (brand_list or [""])[0]
    model_hint = ""
    m = re.search(r'\b(500L?|Golf|Cayenne|[A-Z][a-z]+\s?\d{2,3})\b', main_dict.get("title", ""))
    if m:
        model_hint = m.group(1)

    # Build the same variants the pipeline uses + a couple of candidates to compare
    mpn  = mpn_list[0]
    base = re.sub(r'\b(?:item\s+specs?|product\s+(?:descriptions?|specifications?)|specifications?)\b',
                  "", llm_output.get("search_query", ""), flags=re.IGNORECASE).strip()
    part_words = [w for w in base.split()
                  if w.lower() not in {mpn.lower(), *(b.lower() for b in brand_list)} and not w.isdigit()]
    part_type  = part_words[-1] if part_words else ""
    spaced_mpn = " ".join(re.findall(r".{1,3}", mpn)) if mpn.isdigit() and len(mpn) >= 9 else mpn

    variants = {
        "S1-full   (pipeline)": llm_output.get("search_query", ""),
        "S1-simple (pipeline)": llm_output.get("search_query_simple", ""),
        "S2-quoted (pipeline)": f'"{mpn}" {part_type}'.strip(),
        "S2-spaced (fallback)": f"{spaced_mpn} {part_type} OEM".strip(),
        "S3-used   (pipeline)": f"{mpn} original used",
        "S3-genuine(fallback)": f"{mpn} {brand} genuine part".strip(),
    }

    from tavily import TavilyClient
    from backend.app.config import TAVILY_KEY
    client = TavilyClient(api_key=TAVILY_KEY)

    verdicts = []
    best_docs = []

    for label, query in variants.items():
        if not query or not query.strip():
            continue
        print(f"\n >> {label}")
        print(f"    query: \"{query}\"")
        try:
            resp = client.search(query=query, search_depth="advanced", include_raw_content=True)
        except Exception as e:
            print(f"    [ERROR] {e}")
            continue

        results = resp.get("results", [])
        n_mpn, n_brand, n_reject, best_rich = 0, 0, 0, 0
        for r in results:
            u   = r.get("url", "")
            raw_c = r.get("raw_content") or ""
            content = raw_c if raw_c.strip() else r.get("content", "")
            if "ebay.com/itm/" in u or "ebay.com/p/" in u:
                n_reject += 1
                print(f"    [skip-ebay ] {u[:70]}")
                continue
            tier = P._matches_identifiers(content, u, mpn_list, brand_list)
            rich = richness_score(P._clean_markdown(content))
            tag  = {"mpn_confirmed": "MPN  ", "brand_specs_match": "brand"}.get(tier, "REJ  ")
            if tier == "mpn_confirmed":
                n_mpn += 1
                best_docs.append({"url": u, "markdown": P._clean_markdown(content),
                                  "mpn_confirmed": True, "confidence_tier": tier,
                                  "richness": rich, "from_query": label})
            elif tier:
                n_brand += 1
            else:
                n_reject += 1
            best_rich = max(best_rich, rich if tier else 0)
            print(f"    [{tag}] rich={rich:>3}  {u[:70]}")
            if tier == "mpn_confirmed" and rich > 5:
                # Show what specs this doc actually contains
                sr = spec_richness(P._clean_markdown(content))
                print(f"             signals: {sr}")

        verdict = ("KEEP — found MPN docs" if n_mpn else
                   "WEAK — brand-only docs" if n_brand else
                   "WASTED — nothing usable")
        verdicts.append((label, query, len(results), n_mpn, n_brand, best_rich, verdict))
        print(f"    => {n_mpn} MPN | {n_brand} brand | {n_reject} rejected | best richness {best_rich}")

    # ── Verdict table ─────────────────────────────────────────────────────────
    print(f"\n{SEP}\n VERDICT TABLE (paste this back for analysis)\n{SEP}")
    print(f" {'Variant':<22} {'res':>3} {'MPN':>3} {'brd':>3} {'rich':>4}  verdict")
    for label, q, nres, nmpn, nbrand, rich, verdict in verdicts:
        print(f" {label:<22} {nres:>3} {nmpn:>3} {nbrand:>3} {rich:>4}  {verdict}")

    if skip_fill:
        print("\n [--skip-fill] Done.")
        return

    # ── C. FILL PROMPT + RAW LLM RESPONSE ────────────────────────────────────
    print(f"\n{SEP}\n C. FILL PROMPT -> RAW LLM RESPONSE\n{SEP}")

    # Dedup best docs by URL, rank by richness, take top 3
    seen, ranked = set(), []
    for d in sorted(best_docs, key=lambda x: -x["richness"]):
        if d["url"] not in seen:
            seen.add(d["url"])
            ranked.append(d)
    ranked = ranked[:3]

    if not ranked:
        print(" No MPN-confirmed docs from any variant — nothing to send to fill LLM.")
        return

    print(f" Docs sent (top 3 by spec-richness):")
    for d in ranked:
        print(f"   rich={d['richness']:>3}  [{d['from_query']}]  {d['url'][:70]}")

    # Build the exact same prompt fill_missing_specs builds
    o_dict = copy.deepcopy(main_dict)
    schema_result = P._prepare_schema(aspect_df, missing)
    schema      = schema_result["schema"]
    field_hints = schema_result.get("field_hints", {})

    context = "\n".join(
        f"[SOURCE {i+1} — MPN CONFIRMED — HIGH CONFIDENCE]\nURL: {d['url']}\n{d['markdown']}\n{'-'*40}"
        for i, d in enumerate(ranked)
    )

    existing_specs = {k: v for k, v in main_dict.get("item_specs", {}).items()
                      if v and str(v).strip().lower() not in {"", "does not apply", "n/a", "none", "unknown", "-"}}

    human_prompt = P._FILL_HUMAN.format(
        title=main_dict.get("title", ""),
        existing_specs=json.dumps(existing_specs, ensure_ascii=False, indent=2),
        schema=json.dumps(schema, indent=2),
        field_hints=json.dumps(field_hints, ensure_ascii=False, indent=2) if field_hints else "(none)",
        context=context,
    )

    print(f"\n PROMPT SIZE: system={len(P._FILL_SYSTEM)} chars | human={len(human_prompt)} chars")
    print(f"\n HUMAN PROMPT (first 2500 chars):")
    for line in human_prompt[:2500].splitlines():
        print(f"   {line}")
    if len(human_prompt) > 2500:
        print(f"   ... [+{len(human_prompt)-2500} more chars]")

    # Invoke raw (no JsonOutputParser) to see EXACTLY what the model says
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.messages import SystemMessage, HumanMessage
    print(f"\n Invoking fill LLM (raw, no parser)...")
    try:
        resp = gemini_llm.invoke([
            SystemMessage(content=P._FILL_SYSTEM),
            HumanMessage(content=human_prompt),
        ])
        raw_text = resp.content if hasattr(resp, "content") else str(resp)
        if isinstance(raw_text, list):
            raw_text = " ".join(str(p) for p in raw_text)
        print(f"\n RAW LLM RESPONSE:")
        for line in str(raw_text).splitlines():
            print(f"   {line}")
    except Exception as e:
        print(f" [ERROR] LLM invoke failed: {e}")
        return

    # Parse + evaluate
    print(f"\n{SEP}\n D. PARSED RESULT vs MISSING TARGETS\n{SEP}")
    try:
        parsed = json.loads(re.search(r"\{.*\}", str(raw_text), re.DOTALL).group(0))
    except Exception:
        print(" [WARN] Could not parse JSON from raw response")
        return

    for field in missing:
        val = parsed.get(field, "(not returned)")
        status = "FILLED " if field in parsed and parsed[field] not in (None, [], "") else "missing"
        print(f"   [{status}] {field:<28} = {val}")

    filled = [f for f in missing if parsed.get(f) not in (None, [], "")]
    print(f"\n SUMMARY: {len(filled)}/{len(missing)} targets filled")
    print(f" Fields LLM returned that were NOT requested: {[k for k in parsed if k not in missing]}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: python debug_queries.py "https://www.ebay.com/itm/ITEM_ID" [--skip-fill]')
        sys.exit(1)
    main(sys.argv[1], skip_fill="--skip-fill" in sys.argv)
