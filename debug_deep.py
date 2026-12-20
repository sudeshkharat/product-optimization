"""
Deep diagnostic script -- shows every layer of the pipeline:
  1. Tavily raw fetch: snippet vs raw_content size
  2. What _clean_markdown keeps vs drops
  3. Exact prompt sent to LLM for spec fill
  4. LLM raw output
  5. Score breakdown (category 100% bug explained)
  6. Full before/after spec table

Run:
    cd "E:/prouct optimization"
    python debug_deep.py "https://www.ebay.com/itm/154900587271"
"""

import os
os.environ["OMP_NUM_THREADS"]      = "1"
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import json, copy, re, textwrap
from tavily import TavilyClient

SEP  = "-" * 72
SEP2 = "=" * 72

def section(title): print(f"\n{SEP2}\n  {title}\n{SEP2}")
def sub(title):     print(f"\n{SEP}\n  {title}\n{SEP}")
def w(text, indent=4):
    prefix = " " * indent
    for line in str(text).splitlines():
        print(prefix + line)


def load_resources():
    import zipfile, pandas as pd
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_community.vectorstores import FAISS
    from backend.app.config import (
        CAT_DF_PATH, ASPECT_DF_PATH, FAISS_ZIP_PATH, FAISS_EXTRACT_PATH, EMBEDDING_MODEL
    )
    cat_df    = pd.read_parquet(CAT_DF_PATH)
    aspect_df = pd.read_parquet(ASPECT_DF_PATH)
    aspect_df = aspect_df[aspect_df["site"] == 100]
    if not FAISS_EXTRACT_PATH.exists():
        with zipfile.ZipFile(FAISS_ZIP_PATH, "r") as z:
            z.extractall(FAISS_EXTRACT_PATH)
    emb = HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
    vs = FAISS.load_local(str(FAISS_EXTRACT_PATH), emb, allow_dangerous_deserialization=True)
    return cat_df, aspect_df, vs


# -----------------------------------------------------------------------------
# Diagnostic Tavily call -- shows raw vs snippet vs cleaned
# -----------------------------------------------------------------------------

def diag_tavily_search(query: str, mpn_list: list, brand_list: list, P, label="TAVILY"):
    from backend.app.config import TAVILY_KEY
    client   = TavilyClient(api_key=TAVILY_KEY)
    response = client.search(query=query, search_depth="advanced", include_raw_content=True)

    sub(f"{label} -- query: {query}")
    results = response.get("results", [])
    print(f"  Total results returned by Tavily: {len(results)}")

    accepted = []
    for i, r in enumerate(results, 1):
        url     = r.get("url", "")
        snippet = r.get("content", "")
        raw     = r.get("raw_content") or ""
        content = raw if raw.strip() else snippet

        # Filter check
        tier = P._matches_identifiers(content, url, mpn_list, brand_list)
        tag  = f"[{tier}]" if tier else "[REJECT]"

        print(f"\n  Result {i}: {tag}")
        print(f"    URL     : {url}")
        print(f"    Snippet : {len(snippet):>6} chars")
        print(f"    RawPage : {len(raw):>6} chars {'(USED)' if raw.strip() else '(EMPTY -- fallback to snippet)'}")

        if not tier:
            # Show WHY it was rejected
            norm_content = re.sub(r"[\s-]", "", content.lower())
            norm_url     = re.sub(r"[\s-]", "", url.lower())
            mpn_hits  = [m for m in mpn_list  if re.sub(r"[\s-]","",m.lower()) in norm_content or re.sub(r"[\s-]","",m.lower()) in norm_url]
            brand_hits = [b for b in brand_list if re.sub(r"[\s-]","",b.lower()) in norm_content or re.sub(r"[\s-]","",b.lower()) in norm_url]
            print(f"    REJECTED: MPN found={mpn_hits} | Brand found={brand_hits}")
            continue

        cleaned = P._clean_markdown(content)
        raw_lines     = [l for l in content.splitlines() if l.strip()]
        cleaned_lines = [l for l in cleaned.splitlines() if l.strip()]

        print(f"    Raw lines   : {len(raw_lines)}")
        print(f"    After clean : {len(cleaned_lines)} lines ({len(cleaned)} chars)")
        print(f"    Kept %      : {len(cleaned_lines)/max(len(raw_lines),1)*100:.0f}%")

        if cleaned_lines:
            print(f"    Sample (first 20 kept lines):")
            for line in cleaned_lines[:20]:
                print(f"      | {line[:100]}")

        accepted.append({
            "url":           url,
            "title":         r.get("title", ""),
            "markdown":      cleaned,
            "mpn_confirmed": tier == "mpn_confirmed",
            "confidence_tier": tier,
        })

    print(f"\n  -> Accepted {len(accepted)}/{len(results)} results")
    return accepted


# -----------------------------------------------------------------------------
# Score breakdown -- verbose
# -----------------------------------------------------------------------------

def diag_score(o_dict, aspect_df_filtered, cat_results, P, label="SCORE"):
    sub(f"{label}")
    score = P.score_listing(o_dict, aspect_df_filtered, cat_results)

    print(f"  Health score : {score['health_score']}%")
    print(f"  Category correct: {score['category_correct']}")
    print(f"  Matched category: {score['matched_category']}")

    bd = score.get("breakdown", {})
    for dim, data in bd.items():
        s, mx = data.get("score", 0), data.get("max", 0)
        issues = data.get("issues", [])
        print(f"\n  [{dim.upper()}]  {s}/{mx} pts")
        for iss in issues:
            print(f"    - {iss}")

    # Show all 3 FAISS category candidates with IDs
    print(f"\n  FAISS Top-3 category candidates:")
    for c in cat_results.get("candidates", []):
        print(f"    [{c['category_id']}] {c['category']}")

    print(f"\n  Missing spec keys: {score['missing_spec_keys']}")
    return score


# -----------------------------------------------------------------------------
# LLM fill -- with full prompt printed
# -----------------------------------------------------------------------------

def diag_fill(o_dict, docs, aspect_df_filtered, gemini_llm, P, label="LLM FILL"):
    sub(label)
    if not docs:
        print("  No docs -> skipping LLM fill")
        return o_dict

    missing_keys = P.get_missing_or_junk_keys(o_dict, aspect_df_filtered)
    print(f"  Missing targets: {missing_keys}")

    schema_result = P._prepare_schema(aspect_df_filtered, missing_keys)
    schema   = schema_result.get("schema", {})
    hints    = schema_result.get("field_hints", {})

    # Filter schema to missing only
    filtered = {}
    for grp, keys in schema.items():
        rel = [k for k in keys if k in missing_keys]
        if rel:
            filtered[grp] = rel
    print(f"  Filtered schema: {json.dumps(filtered, indent=4)}")

    # Show exactly what context the LLM receives
    context_parts = []
    for doc in docs:
        context_parts.append(f"SOURCE: {doc['url']}\n{doc['markdown']}\n{'--'*30}")
    context_str = "\n".join(context_parts)

    print(f"\n  Context sent to LLM ({len(context_str)} chars, {len(docs)} docs):")
    print(f"  {'-'*60}")
    for line in context_str[:3000].splitlines():
        print(f"  {line}")
    if len(context_str) > 3000:
        print(f"  ... [truncated -- {len(context_str)-3000} more chars]")

    # Now actually run fill and capture result
    print(f"\n  Running fill_missing_specs ...")
    before_specs = copy.deepcopy(o_dict["item_specs"])
    o_dict = P.fill_missing_specs(o_dict, docs, aspect_df_filtered, gemini_llm)
    after_specs  = o_dict["item_specs"]

    newly = {k: after_specs[k] for k in after_specs if str(before_specs.get(k,"")).strip() != str(after_specs.get(k,"")).strip()}
    print(f"\n  LLM extracted {len(newly)} new/changed fields:")
    for k, v in newly.items():
        print(f"    [*] {k}: {v}")
    if not newly:
        print("    (none -- LLM found nothing new)")

    return o_dict


# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------

def run_debug(url):
    from backend.app import pipeline as P

    section("LOADING RESOURCES")
    cat_df, aspect_df, vector_store = load_resources()
    P._cat_df       = cat_df
    P._aspect_df    = aspect_df
    P._vector_store = vector_store
    print("  Resources loaded.")

    groq_llm, audit_llm, gemini_llm = P._build_llms()

    # -- STEP 1: Fetch (cached to avoid hitting SerpApi every run) -----------
    section("STEP 1 -- SerpApi Fetch")
    import hashlib, pathlib
    cache_dir  = pathlib.Path("debug_cache")
    cache_dir.mkdir(exist_ok=True)
    cache_file = cache_dir / f"serp_{hashlib.md5(url.encode()).hexdigest()[:10]}.json"

    if cache_file.exists():
        print(f"  [CACHE HIT] Loading from {cache_file}")
        with open(cache_file) as f:
            raw = json.load(f)
    else:
        print(f"  [FETCHING] SerpApi -> {url}")
        try:
            raw = P.get_ebay_product_details(url)
            with open(cache_file, "w") as f:
                json.dump(raw, f, indent=2)
            print(f"  [CACHED] Saved to {cache_file}")
        except Exception as e:
            print(f"  [ERROR] SerpApi failed: {e}")
            print(f"  Tip: Check your internet / VPN. Re-run once connection is restored.")
            print(f"  Cache file will be created on first successful fetch.")
            sys.exit(1)

    main_dict = P.build_ebay_dict(raw, link=url)
    print(f"  Title      : {main_dict['title']}")
    print(f"  Categories : {main_dict['categories']}")
    print(f"  Specs ({len(main_dict['item_specs'])}):")
    for k, v in main_dict["item_specs"].items():
        print(f"    {k}: {str(v)[:80]}")

    # -- STEP 2: LLM Metadata (cached) ----------------------------------------
    section("STEP 2 -- LLM Metadata Extraction")
    fmt_input   = P.build_formatted_input(main_dict)
    meta_cache  = cache_dir / f"meta_{hashlib.md5(url.encode()).hexdigest()[:10]}.json"
    if meta_cache.exists():
        print(f"  [CACHE HIT] Loading metadata from {meta_cache}")
        with open(meta_cache) as f:
            llm_output = json.load(f)
    else:
        llm_output = P.extract_metadata(fmt_input, groq_llm)
        with open(meta_cache, "w") as f:
            json.dump(llm_output, f, indent=2)
        print(f"  [CACHED] Saved to {meta_cache}")
    print(f"  search_query        : {llm_output['search_query']}")
    print(f"  search_query_simple : {llm_output.get('search_query_simple','(none)')}")
    print(f"  mpn_oem_list        : {llm_output['mpn_oem_list']}")
    print(f"  brand_list          : {llm_output['brand_list']}")
    print(f"  category (LLM)      : {llm_output['category']}")

    mpn_list  = [m for m in llm_output.get("mpn_oem_list", []) if m and "NO MPN" not in m.upper()]
    brand_list = llm_output.get("brand_list", [])
    has_mpn   = bool(mpn_list)
    if not has_mpn:
        print("  [WARNING] NO VALID MPN -- all 3 searches will be skipped")

    # -- STEP 3: FAISS Category -----------------------------------------------
    section("STEP 3 -- FAISS Category + Aspect Fields")
    aspect_df_filtered, category_id, cat_results = P.resolve_category(llm_output)
    print(f"  LLM category input : {llm_output['category']}")
    print(f"  Matched category   : {cat_results['candidates'][0]['category']}")
    print(f"  Category ID        : {category_id}")
    print(f"\n  All 3 FAISS candidates:")
    for c in cat_results.get("candidates", []):
        print(f"    [{c['category_id']}] {c['category']}")
    print(f"\n  Aspect fields ({len(aspect_df_filtered)}):")
    for _, row in aspect_df_filtered.iterrows():
        mand = "* " if str(row.get("is_mandatory","")).lower() == "yes" else "  "
        print(f"    {mand}{row['aspectname']} [{row.get('expected_format','')} / {row.get('allow_multiple','')}]")

    # -- STEP 4: Score + Audit ------------------------------------------------
    section("STEP 4 -- Score + LLM Audit")

    sub("Score BEFORE audit")
    score_raw = P.score_listing(main_dict, aspect_df_filtered, cat_results)
    bd = score_raw.get("breakdown", {})
    print(f"  Health: {score_raw['health_score']}%  (Category correct: {score_raw['category_correct']})")
    print(f"\n  CATEGORY SCORING DETAIL:")
    cat_bd = bd.get("category", {})
    print(f"    score        : {cat_bd.get('score')}/{cat_bd.get('max')}")
    print(f"    correct      : {cat_bd.get('correct')}")
    print(f"    matched      : {cat_bd.get('matched')}")
    print(f"    issues       : {cat_bd.get('issues', [])}")
    print(f"    seller_cat   : '{main_dict.get('categories','')}'")

    audit_result = P.audit_and_clean(main_dict, score_raw, audit_llm, cat_results=cat_results)
    score_before = audit_result["score"]
    o_dict       = copy.deepcopy(audit_result["clean_dict"])
    print(f"\n  Score AFTER audit: {score_before['health_score']}%")

    # -- Early fitment injection (mirrors pipeline) ---------------------------
    _title_pre = P._extract_from_title(o_dict.get("title", ""))
    _junk_early = {"", "does not apply", "n/a", "none", "unknown", "-"}
    for fld, val in _title_pre.items():
        if str(o_dict["item_specs"].get(fld, "")).strip().lower() in _junk_early:
            o_dict["item_specs"][fld] = val

    _part_brand   = P._normalize((brand_list + [""])[0])
    _vehicle_make = P._normalize(
        _title_pre.get("Make","") or o_dict["item_specs"].get("Make","") or o_dict["item_specs"].get("Manufacturer","")
    )
    is_oem = bool(_part_brand and _vehicle_make and _part_brand == _vehicle_make)
    print(f"\n  OEM detected: {is_oem}  (part_brand={_part_brand}, vehicle_make={_vehicle_make})")

    # -- STEP 5: Search #1 ----------------------------------------------------
    section("STEP 5 -- Search #1: Tavily Full Query")
    seen_urls: set = set()
    all_docs: list = []
    brand_fallback_pool = []
    got_mpn_confirmed   = False
    missing_before = set(P.get_missing_or_junk_keys(o_dict, aspect_df_filtered))

    if has_mpn:
        docs1_full = diag_tavily_search(
            llm_output["search_query"], mpn_list, brand_list, P, "FULL QUERY"
        )

        simple_q = llm_output.get("search_query_simple", "")
        docs1_simple = []
        if simple_q and simple_q != llm_output["search_query"]:
            docs1_simple = diag_tavily_search(
                simple_q, mpn_list, brand_list, P, "SIMPLE (BARE MPN) QUERY"
            )

        docs1 = docs1_full + docs1_simple
        ranked1 = P._rank_docs(docs1, list(missing_before), seen_urls, max_docs=3)
        ranked1 = P._dedup_across_docs(ranked1)
        seen_urls.update(d["url"] for d in docs1)
        all_docs.extend(docs1)

        mpn_docs1   = [d for d in ranked1 if d.get("mpn_confirmed")]
        brand_docs1 = [d for d in ranked1 if not d.get("mpn_confirmed")]
        brand_fallback_pool.extend(brand_docs1)

        sub(f"Ranked selection: {len(ranked1)} docs | MPN-confirmed: {len(mpn_docs1)}")
        for i, d in enumerate(ranked1, 1):
            tag = "[MPN]" if d.get("mpn_confirmed") else "[brand]"
            print(f"  {i}. {tag} {d['url']}")

        if mpn_docs1:
            got_mpn_confirmed = True
            o_dict = diag_fill(o_dict, mpn_docs1, aspect_df_filtered, gemini_llm, P, "LLM FILL -- Search #1 MPN docs")
        elif ranked1:
            sub("No MPN-confirmed docs -- brand docs available but LLM fill skipped for S1")
            print("  Brand docs will be used in fallback after all 3 searches.")
    else:
        print("  SKIPPED -- no valid MPN")
        ranked1 = []

    missing_after1 = set(P.get_missing_or_junk_keys(o_dict, aspect_df_filtered))
    print(f"\n  After S1 -- still missing: {sorted(missing_after1)}")

    # -- STEP 6: Search #2 ----------------------------------------------------
    run_s2 = not got_mpn_confirmed or len(missing_after1) > 4
    section(f"STEP 6 -- Search #2 {'(RUNNING)' if (has_mpn and run_s2) else '(SKIPPED)'}")
    if not has_mpn:
        print("  Reason: no valid MPN")
    elif not run_s2:
        print(f"  Reason: MPN-confirmed found AND only {len(missing_after1)} fields missing (≤4)")
    else:
        score_s2 = P.score_listing(o_dict, aspect_df_filtered, cat_results)
        docs2 = P.second_combined_search(llm_output, score_s2, is_oem=is_oem)

        # Show what query S2 used
        sub("S2 query details")
        miss_keys = score_s2.get("missing_spec_keys", [])
        print(f"  Missing keys passed to S2: {miss_keys}")

        ranked2 = P._rank_docs(docs2, list(missing_after1), seen_urls, max_docs=3)
        ranked2 = P._dedup_across_docs(ranked2)
        seen_urls.update(d["url"] for d in docs2)
        all_docs.extend(docs2)

        mpn_docs2   = [d for d in ranked2 if d.get("mpn_confirmed")]
        brand_docs2 = [d for d in ranked2 if not d.get("mpn_confirmed")]
        brand_fallback_pool.extend(brand_docs2)

        print(f"  Total docs: {len(docs2)} | Selected: {len(ranked2)} | MPN-confirmed: {len(mpn_docs2)}")
        for i, d in enumerate(ranked2, 1):
            tag = "[MPN]" if d.get("mpn_confirmed") else "[brand]"
            print(f"    {i}. {tag} {d['url']}")
            print(f"       {d['markdown'][:200]}")

        if mpn_docs2:
            got_mpn_confirmed = True
            o_dict = diag_fill(o_dict, mpn_docs2, aspect_df_filtered, gemini_llm, P, "LLM FILL -- Search #2")

    missing_after2 = set(P.get_missing_or_junk_keys(o_dict, aspect_df_filtered))
    print(f"\n  After S2 -- still missing: {sorted(missing_after2)}")

    # -- STEP 7: Search #3 ----------------------------------------------------
    fitment_miss2 = missing_after2 & P._FITMENT_FIELDS
    run_s3 = not got_mpn_confirmed or bool(fitment_miss2) or len(missing_after2) > 3
    section(f"STEP 7 -- Search #3 {'(RUNNING)' if (has_mpn and run_s3) else '(SKIPPED)'}")
    if not has_mpn:
        print("  Reason: no valid MPN")
    elif not run_s3:
        print(f"  Reason: MPN-confirmed found, no fitment gaps, ≤3 fields missing")
    else:
        docs3 = P.third_combined_search(llm_output, list(missing_after2), is_oem=is_oem)
        ranked3 = P._rank_docs(docs3, list(missing_after2), seen_urls, max_docs=3)
        ranked3 = P._dedup_across_docs(ranked3)
        seen_urls.update(d["url"] for d in docs3)
        all_docs.extend(docs3)

        mpn_docs3   = [d for d in ranked3 if d.get("mpn_confirmed")]
        brand_docs3 = [d for d in ranked3 if not d.get("mpn_confirmed")]
        brand_fallback_pool.extend(brand_docs3)

        print(f"  Total docs: {len(docs3)} | Selected: {len(ranked3)} | MPN-confirmed: {len(mpn_docs3)}")
        for i, d in enumerate(ranked3, 1):
            tag = "[MPN]" if d.get("mpn_confirmed") else "[brand]"
            print(f"    {i}. {tag} {d['url']}")

        if mpn_docs3:
            got_mpn_confirmed = True
            o_dict = diag_fill(o_dict, mpn_docs3, aspect_df_filtered, gemini_llm, P, "LLM FILL -- Search #3")

    missing_after3 = set(P.get_missing_or_junk_keys(o_dict, aspect_df_filtered))
    print(f"\n  After S3 -- still missing: {sorted(missing_after3)}")

    # -- Brand Fallback -------------------------------------------------------
    section("BRAND FALLBACK")
    missing_final = set(P.get_missing_or_junk_keys(o_dict, aspect_df_filtered))
    print(f"  Brand pool size : {len(brand_fallback_pool)} docs")
    print(f"  Missing fields  : {sorted(missing_final)}")
    if missing_final and brand_fallback_pool:
        ranked_brand = P._rank_docs(brand_fallback_pool, list(missing_final), set(), max_docs=3)
        ranked_brand = P._dedup_across_docs(ranked_brand)
        if ranked_brand:
            o_dict = diag_fill(o_dict, ranked_brand, aspect_df_filtered, gemini_llm, P, "LLM FILL -- Brand Fallback")

    # -- Fitment injection ---------------------------------------------------
    section("FITMENT INJECTION")
    junk = {"", "does not apply", "n/a", "none", "unknown", "-"}
    for source, fitment in [
        ("title", P._extract_from_title(o_dict.get("title", ""))),
        ("docs",  P._extract_fitment_from_docs(all_docs, brand_list=brand_list) if all_docs else {}),
    ]:
        for fld, val in fitment.items():
            existing = str(o_dict["item_specs"].get(fld, "")).strip().lower()
            status = "SKIP (exists)" if (existing and existing not in junk) else "INJECT"
            print(f"  [{source}] {fld}: {val!r}  -> {status}")
            if status == "INJECT":
                o_dict["item_specs"][fld] = val

    # -- Score after all enrichment -------------------------------------------
    section("SCORE BREAKDOWN -- After All Enrichment")
    diag_score(o_dict, aspect_df_filtered, cat_results, P, "FINAL SCORE")

    # -- Before / After table -------------------------------------------------
    section("FINAL -- Before vs After Item Specs")
    orig     = main_dict["item_specs"]
    enrich   = o_dict["item_specs"]
    all_keys = sorted(set(list(orig.keys()) + list(enrich.keys())))
    print(f"  {'':6}  {'Field':<35}  {'BEFORE':<30}  {'AFTER'}")
    print(f"  {'':6}  {'-'*35}  {'-'*30}  {'-'*30}")
    for k in all_keys:
        bv = str(orig.get(k, "(missing)"))[:28]
        av = str(enrich.get(k, "(missing)"))[:28]
        tag = "[NEW]" if k not in orig else ("[CHG]" if bv != av else "     ")
        print(f"  {tag}  {k:<35}  {bv:<30}  {av}")

    # -- Category score explanation -------------------------------------------
    section("CATEGORY SCORE EXPLANATION")
    seller_cat  = main_dict.get("categories", "")
    matched_cat = cat_results["candidates"][0]["category"] if cat_results.get("candidates") else ""
    def _nc(s): return re.sub(r"[^a-z0-9]", "", s.lower())
    print(f"  Seller category   : '{seller_cat}'")
    print(f"  Matched category  : '{matched_cat}'")
    print(f"  Normalised seller : '{_nc(seller_cat)}'")
    print(f"  Normalised matched: '{_nc(matched_cat)}'")
    print(f"  Are they equal?   : {_nc(seller_cat) == _nc(matched_cat)}")
    print()
    print("  If equal -> category scores 20/20 (100%)")
    print("  If not   -> category scores 10/20 (50%)")
    print()
    print("  NOTE: The scoring function compares the SELLER's original category")
    print("  against the FAISS-matched category -- NOT the LLM-corrected one.")
    print("  If the seller was already in the right eBay category path, score=100%")
    print("  regardless of what the LLM suggests as 'category'.")

    section("SUMMARY")
    final_missing = P.get_missing_or_junk_keys(o_dict, aspect_df_filtered)
    final_score   = P.score_listing(o_dict, aspect_df_filtered, cat_results)
    print(f"  MPN-confirmed found : {got_mpn_confirmed}")
    print(f"  Total Tavily docs   : {len(all_docs)}")
    print(f"  Brand fallback docs : {len(brand_fallback_pool)}")
    print(f"  Final health score  : {final_score['health_score']}%")
    print(f"  Still missing specs : {final_missing}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: python debug_deep.py "https://www.ebay.com/itm/ITEM_ID"')
        sys.exit(1)
    run_debug(sys.argv[1])
