"""
Debug script — mirrors run_stage1 + run_stage2 exactly as the UI does.
Run with:
    cd "E:/prouct optimization"
    python debug_tavily.py "https://www.ebay.com/itm/YOUR_ITEM_ID"
"""

import os
os.environ["OMP_NUM_THREADS"]    = "1"
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import sys
import json
import copy

from backend.app.config import (
    SERPAPI_KEY, GROQ_KEY, SAMBANOVA_KEY, GOOGLE_KEY, TAVILY_KEY,
    CAT_DF_PATH, ASPECT_DF_PATH, FAISS_ZIP_PATH, FAISS_EXTRACT_PATH,
    EMBEDDING_MODEL,
)

SEP  = "-" * 70
SEP2 = "=" * 70

def section(title):
    print(f"\n{SEP2}\n  {title}\n{SEP2}")

def sub(title):
    print(f"\n{SEP}\n  {title}\n{SEP}")

def load_resources():
    import zipfile, pandas as pd
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_community.vectorstores import FAISS

    cat_df    = pd.read_parquet(CAT_DF_PATH)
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
    vector_store = FAISS.load_local(
        str(FAISS_EXTRACT_PATH),
        embeddings,
        allow_dangerous_deserialization=True,
    )
    return cat_df, aspect_df, vector_store


def run_debug(url):
    from backend.app import pipeline as P

    section("LOADING RESOURCES")
    cat_df, aspect_df, vector_store = load_resources()
    P._cat_df       = cat_df
    P._aspect_df    = aspect_df
    P._vector_store = vector_store
    print("Resources loaded.")

    groq_llm, audit_llm, gemini_llm = P._build_llms()

    # ------------------------------------------------------------------
    # STEP 1 - SerpApi Fetch
    # ------------------------------------------------------------------
    section("STEP 1 - SerpApi Fetch + Spec Cleaning")
    raw      = P.get_ebay_product_details(url)
    main_dict = P.build_ebay_dict(raw, link=url)

    print(f"Title       : {main_dict['title']}")
    print(f"Categories  : {main_dict['categories']}")
    print(f"Description : {main_dict.get('description','')[:200]}")
    print(f"\nItem Specs ({len(main_dict['item_specs'])} fields):")
    for k, v in main_dict["item_specs"].items():
        print(f"  {k}: {v}")

    # ------------------------------------------------------------------
    # STEP 2 - LLM Metadata Extraction
    # ------------------------------------------------------------------
    section("STEP 2 - LLM Metadata Extraction")
    fmt_input  = P.build_formatted_input(main_dict)
    llm_output = P.extract_metadata(fmt_input, groq_llm)
    print(f"  search_query : {llm_output['search_query']}")
    print(f"  mpn_oem_list : {llm_output['mpn_oem_list']}")
    print(f"  brand_list   : {llm_output['brand_list']}")
    print(f"  category     : {llm_output['category']}")

    has_mpn = bool([m for m in llm_output.get("mpn_oem_list", []) if m and "NO MPN" not in m.upper()])
    if not has_mpn:
        print("\n[WARNING] NO VALID MPN — searches will be skipped.")

    # ------------------------------------------------------------------
    # STEP 3 - FAISS Category + Aspect Fields
    # ------------------------------------------------------------------
    section("STEP 3 - FAISS Category + Aspect Fields")
    aspect_df_filtered, category_id, cat_results = P.resolve_category(llm_output)
    print(f"Matched category : {cat_results['candidates'][0]['category']}")
    print(f"Category ID      : {category_id}")
    print(f"Aspect fields    : {list(aspect_df_filtered['aspectname'])}")

    # ------------------------------------------------------------------
    # STEP 4 - Python Score + Audit (same as UI)
    # ------------------------------------------------------------------
    section("STEP 4 - Python Score + LLM Audit")
    score_before = P.score_listing(main_dict, aspect_df_filtered, cat_results)
    print(f"Health score     : {score_before['health_score']}%")
    print(f"Category correct : {score_before['category_correct']} -> matched: {score_before['matched_category']}")
    print(f"Missing aspects  : {score_before['missing_spec_keys']}")

    audit_result = P.audit_and_clean(main_dict, score_before, audit_llm, cat_results=cat_results)
    score_before = audit_result["score"]
    o_dict       = copy.deepcopy(audit_result["clean_dict"])
    print(f"Score after audit: {score_before['health_score']}%")

    # ------------------------------------------------------------------
    # STEP 5 - Parallel Search #1 (Tavily + DuckDuckGo, item specs)
    # ------------------------------------------------------------------
    section("STEP 5 - Search #1: Parallel Tavily + DuckDuckGo (item specs)")
    missing_before = set(P.get_missing_or_junk_keys(o_dict, aspect_df_filtered))
    seen_urls: set = set()
    all_docs: list = []
    brand_fallback_pool = []
    got_mpn_confirmed = False

    # Detect OEM before first search (same as UI)
    _title_pre = P._extract_from_title(o_dict.get("title", ""))
    _junk_early = {"", "does not apply", "n/a", "none", "unknown", "-"}
    for _fld, _val in _title_pre.items():
        if str(o_dict["item_specs"].get(_fld, "")).strip().lower() in _junk_early:
            o_dict["item_specs"][_fld] = _val

    _part_brand   = P._normalize((llm_output.get("brand_list", []) + [""])[0])
    _vehicle_make = P._normalize(
        _title_pre.get("Make", "")
        or o_dict["item_specs"].get("Make", "")
        or o_dict["item_specs"].get("Manufacturer", "")
    )
    is_oem = bool(_part_brand and _vehicle_make and _part_brand == _vehicle_make)
    print(f"OEM detected: {is_oem} (brand={_part_brand}, make={_vehicle_make})")

    if has_mpn:
        docs1   = P.first_combined_search(llm_output, is_oem=is_oem)
        ranked1 = P._rank_docs(docs1, list(missing_before), seen_urls, max_docs=3)
        ranked1 = P._dedup_across_docs(ranked1)
        seen_urls.update(d["url"] for d in docs1)
        all_docs.extend(docs1)

        mpn_docs1   = [d for d in ranked1 if d.get("mpn_confirmed")]
        brand_docs1 = [d for d in ranked1 if not d.get("mpn_confirmed")]
        brand_fallback_pool.extend(brand_docs1)

        print(f"Total docs: {len(docs1)} | Selected: {len(ranked1)} | MPN-confirmed: {len(mpn_docs1)}")
        for i, doc in enumerate(ranked1, 1):
            tag = "[MPN]" if doc.get("mpn_confirmed") else "[brand]"
            print(f"  [{i}] {tag} {doc['url']}")
            print(f"       {doc['markdown'][:300]}")
            print()

        if mpn_docs1:
            got_mpn_confirmed = True
            o_dict = P.fill_missing_specs(o_dict, mpn_docs1, aspect_df_filtered, gemini_llm)
    else:
        print("  SKIPPED — no valid MPN.")
        ranked1 = []

    missing_after1 = set(P.get_missing_or_junk_keys(o_dict, aspect_df_filtered))
    newly1 = {k: v for k, v in o_dict["item_specs"].items()
               if k not in main_dict["item_specs"] or not str(main_dict["item_specs"].get(k, "")).strip()}
    print(f"\nFilled by Search #1: {list(newly1.keys())}")
    print(f"Still missing: {sorted(missing_after1)}")

    # ------------------------------------------------------------------
    # STEP 6 - Parallel Search #2 (missing-field targeted)
    # ------------------------------------------------------------------
    run_s2 = not got_mpn_confirmed or len(missing_after1) > 4
    if not has_mpn:
        section("STEP 6 - Search #2 SKIPPED (no MPN)")
    elif not run_s2:
        section("STEP 6 - Search #2 SKIPPED (MPN-confirmed found and ≤4 fields missing)")
    else:
        section("STEP 6 - Search #2: Parallel Tavily + DuckDuckGo (product description)")
        score_s2 = P.score_listing(o_dict, aspect_df_filtered, cat_results)
        docs2    = P.second_combined_search(llm_output, score_s2, is_oem=is_oem)
        ranked2  = P._rank_docs(docs2, list(missing_after1), seen_urls, max_docs=3)
        ranked2  = P._dedup_across_docs(ranked2)
        seen_urls.update(d["url"] for d in docs2)
        all_docs.extend(docs2)

        mpn_docs2   = [d for d in ranked2 if d.get("mpn_confirmed")]
        brand_docs2 = [d for d in ranked2 if not d.get("mpn_confirmed")]
        brand_fallback_pool.extend(brand_docs2)

        print(f"Total docs: {len(docs2)} | Selected: {len(ranked2)} | MPN-confirmed: {len(mpn_docs2)}")
        for i, doc in enumerate(ranked2, 1):
            tag = "[MPN]" if doc.get("mpn_confirmed") else "[brand]"
            print(f"  [{i}] {tag} {doc['url']}")
            print(f"       {doc['markdown'][:300]}")
            print()

        if mpn_docs2:
            got_mpn_confirmed = True
            o_dict = P.fill_missing_specs(o_dict, mpn_docs2, aspect_df_filtered, gemini_llm)

        missing_after2 = set(P.get_missing_or_junk_keys(o_dict, aspect_df_filtered))
        newly2 = {k: v for k, v in o_dict["item_specs"].items()
                   if k not in main_dict["item_specs"] and k not in newly1}
        print(f"\nFilled by Search #2: {list(newly2.keys())}")
        print(f"Still missing: {sorted(missing_after2)}")

    # ------------------------------------------------------------------
    # STEP 7 - Parallel Search #3 (product specification)
    # ------------------------------------------------------------------
    missing_after2 = set(P.get_missing_or_junk_keys(o_dict, aspect_df_filtered))
    fitment_missing2 = missing_after2 & P._FITMENT_FIELDS
    run_s3 = not got_mpn_confirmed or bool(fitment_missing2) or len(missing_after2) > 3
    if not has_mpn:
        section("STEP 7 - Search #3 SKIPPED (no MPN)")
    elif not run_s3:
        section("STEP 7 - Search #3 SKIPPED (MPN-confirmed found and fields filled)")
    else:
        section("STEP 7 - Search #3: Parallel Tavily + DuckDuckGo (product specification)")
        docs3   = P.third_combined_search(llm_output, list(missing_after2), is_oem=is_oem)
        ranked3 = P._rank_docs(docs3, list(missing_after2), seen_urls, max_docs=3)
        ranked3 = P._dedup_across_docs(ranked3)
        seen_urls.update(d["url"] for d in docs3)
        all_docs.extend(docs3)

        mpn_docs3   = [d for d in ranked3 if d.get("mpn_confirmed")]
        brand_docs3 = [d for d in ranked3 if not d.get("mpn_confirmed")]
        brand_fallback_pool.extend(brand_docs3)

        print(f"Total docs: {len(docs3)} | Selected: {len(ranked3)} | MPN-confirmed: {len(mpn_docs3)}")
        for i, doc in enumerate(ranked3, 1):
            tag = "[MPN]" if doc.get("mpn_confirmed") else "[brand]"
            print(f"  [{i}] {tag} {doc['url']}")
            print(f"       {doc['markdown'][:300]}")
            print()

        if mpn_docs3:
            got_mpn_confirmed = True
            o_dict = P.fill_missing_specs(o_dict, mpn_docs3, aspect_df_filtered, gemini_llm)

        missing_after3 = set(P.get_missing_or_junk_keys(o_dict, aspect_df_filtered))
        print(f"Still missing: {sorted(missing_after3)}")

    # Brand fallback if still no MPN-confirmed
    # NOTE: pass empty set for seen_urls — brand docs haven't been sent to the LLM yet,
    # only ranked/deduped. Passing seen_urls would block all of them (already added there).
    missing_final = set(P.get_missing_or_junk_keys(o_dict, aspect_df_filtered))
    if missing_final and brand_fallback_pool:
        sub("Brand+Specs Fallback (tier-2)")
        ranked_brand = P._rank_docs(brand_fallback_pool, list(missing_final), set(), max_docs=3)
        ranked_brand = P._dedup_across_docs(ranked_brand)
        if ranked_brand:
            print(f"Using {len(ranked_brand)} tier-2 docs for remaining {len(missing_final)} fields")
            for d in ranked_brand:
                print(f"  [brand] {d['url']}")
                print(f"          {d['markdown'][:200]}\n")
            o_dict = P.fill_missing_specs(o_dict, ranked_brand, aspect_df_filtered, gemini_llm)

    # ------------------------------------------------------------------
    # FITMENT INJECTION
    # ------------------------------------------------------------------
    section("FITMENT INJECTION")
    junk = {"", "does not apply", "n/a", "none", "unknown", "-"}
    title_fitment = P._extract_from_title(o_dict.get("title", ""))
    print(f"From title : {title_fitment}")
    for fld, val in title_fitment.items():
        existing = str(o_dict["item_specs"].get(fld, "")).strip().lower()
        if not existing or existing in junk:
            o_dict["item_specs"][fld] = val
            print(f"  [INJECTED] {fld}: {val}")
        else:
            print(f"  [SKIP] {fld}: already '{o_dict['item_specs'][fld]}'")

    if all_docs:
        doc_fitment = P._extract_fitment_from_docs(all_docs, brand_list=llm_output.get("brand_list", []))
        print(f"From docs  : {doc_fitment}")
        for fld, val in doc_fitment.items():
            existing = str(o_dict["item_specs"].get(fld, "")).strip().lower()
            if not existing or existing in junk:
                o_dict["item_specs"][fld] = val
                print(f"  [INJECTED] {fld}: {val}")
            else:
                print(f"  [SKIP] {fld}: already '{o_dict['item_specs'][fld]}'")

    # ------------------------------------------------------------------
    # FINAL SPECS - Before vs After
    # ------------------------------------------------------------------
    section("FINAL - Before vs After Item Specs")
    orig     = main_dict["item_specs"]
    enrich   = o_dict["item_specs"]
    all_keys = sorted(set(list(orig.keys()) + list(enrich.keys())))
    print(f"{'':6} {'Field':<35} {'BEFORE':<30} {'AFTER':<30}")
    print(f"{'':6} {'-'*35} {'-'*30} {'-'*30}")
    for k in all_keys:
        before_val = str(orig.get(k, "(missing)"))[:28]
        after_val  = str(enrich.get(k, "(missing)"))[:28]
        tag = "[NEW] " if k not in orig else ("[CHG] " if before_val != after_val else "      ")
        print(f"{tag} {k:<35} {before_val:<30} {after_val:<30}")

    # ------------------------------------------------------------------
    # STEP 8 - Title Optimization
    # ------------------------------------------------------------------
    section("STEP 8 - Title Optimization")
    print(f"Original : {main_dict['title']}")
    current_score   = P.score_listing(o_dict, aspect_df_filtered, cat_results)
    optimized_title = P.optimize_title(o_dict, current_score, groq_llm)
    print(f"Optimized: {optimized_title}")
    print(f"Chars    : {len(optimized_title)}/80")

    # ------------------------------------------------------------------
    # STEP 9 - Description Optimization
    # ------------------------------------------------------------------
    section("STEP 9 - Description Optimization")
    print(f"Original:\n  {main_dict.get('description','(none)')[:300]}\n")
    o_dict["title"] = optimized_title
    optimized_desc  = P.optimize_description(o_dict, current_score, gemini_llm)
    print(f"Optimized:\n{optimized_desc}")
    if "vin" in optimized_desc.lower():
        print("\n[WARNING] VIN mention still present!")
    else:
        print("\n[OK] VIN mention removed.")

    # ------------------------------------------------------------------
    # SUMMARY
    # ------------------------------------------------------------------
    section("SUMMARY")
    print(f"MPN-confirmed found : {got_mpn_confirmed}")
    print(f"Total docs fetched  : {len(all_docs)}")
    print(f"Title               : {optimized_title} ({len(optimized_title)}/80)")
    missing_end = P.get_missing_or_junk_keys(o_dict, aspect_df_filtered)
    print(f"Still missing specs : {missing_end}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: python debug_tavily.py "https://www.ebay.com/itm/ITEM_ID"')
        sys.exit(1)
    run_debug(sys.argv[1])
