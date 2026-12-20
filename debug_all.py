"""
ALL-IN-ONE pipeline debugger — runs the complete flow and prints a compact
report designed to be pasted back for diagnosis.

Sections:
  [1] INPUT        — what SerpApi returned
  [2] METADATA     — queries + MPN/brand the LLM built
  [3] CATEGORY     — FAISS match + aspect schema
  [4] SCORE-BEFORE — per-dimension breakdown
  [5] SEARCH       — every Tavily call: query, results, accept/reject + why
  [6] FILL         — docs sent, raw LLM response, per-field verdict
  [7] SCORE-AFTER  — breakdown after enrichment
  [8] FINAL TABLE  — before vs after specs
  [9] ISSUES       — auto-detected problems (wrong formats, contradictions,
                     untranslated values, empty searches, quota spent)

Run:
    python debug_all.py "https://www.ebay.com/itm/154900587271"
"""

import os
os.environ["OMP_NUM_THREADS"]      = "1"
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import json, re, copy, hashlib, pathlib, time

S  = "-" * 66
S2 = "=" * 66
ISSUES: list = []          # auto-collected problems, printed at the end
TAVILY_CALLS: list = []    # (query, n_results, n_mpn, n_brand, cached)


def hdr(n, title): print(f"\n{S2}\n [{n}] {title}\n{S2}")
def sub(t):        print(f"\n{S}\n  {t}\n{S}")
def issue(msg):    ISSUES.append(msg); print(f"  !! ISSUE: {msg}")


# ─────────────────────────────────────────────────────────────────────────────
def consistency_checks(specs: dict) -> list:
    """Cross-field validators — a contradiction means at least one value is wrong."""
    problems = []
    def val(k): return str(specs.get(k, "") or "")

    # Bolt Pattern vs Number of Studs
    m = re.match(r"(\d)\s*[xX]", val("Bolt Pattern"))
    if m and val("Number of Studs") and m.group(1) != val("Number of Studs").strip():
        problems.append(f"Bolt Pattern '{val('Bolt Pattern')}' vs Number of Studs '{val('Number of Studs')}' disagree")

    # Wheel Size vs Rim Width / Rim Diameter
    m = re.match(r"([\d.]+)J?\s*[xX]\s*(\d+)", val("Wheel Size"))
    if m:
        w, d = m.group(1), m.group(2)
        if val("Rim Width") and w not in val("Rim Width"):
            problems.append(f"Wheel Size width '{w}' vs Rim Width '{val('Rim Width')}' disagree")
        if val("Rim Diameter") and d not in val("Rim Diameter"):
            problems.append(f"Wheel Size diameter '{d}' vs Rim Diameter '{val('Rim Diameter')}' disagree")

    # Offset format
    if val("Offset") and not re.match(r"^ET\d+$", val("Offset").strip(), re.IGNORECASE):
        problems.append(f"Offset '{val('Offset')}' not in ETxx format — eBay may reject")

    # Untranslated values (common Italian/German/Hungarian spec words)
    foreign = re.compile(r"\b(argento|nero|grigio|alluminio|usato|nuovo|silber|schwarz|ezüst|gyári)\b", re.IGNORECASE)
    for k, v in specs.items():
        sval = ", ".join(map(str, v)) if isinstance(v, list) else str(v or "")
        if foreign.search(sval):
            problems.append(f"Untranslated value: {k} = '{sval}'")

    # Empty containers stored as filled
    for k, v in specs.items():
        if isinstance(v, (list, dict)) and len(v) == 0:
            problems.append(f"Empty {type(v).__name__} stored in specs: {k}")

    # Suspicious year
    if val("Year"):
        try:
            y = int(re.match(r"(\d{4})", val("Year")).group(1))
            if y < 1990:
                problems.append(f"Year '{val('Year')}' looks like a historical mention, not fitment")
        except Exception:
            pass
    return problems


# ─────────────────────────────────────────────────────────────────────────────
def main(url: str):
    from backend.app import pipeline as P
    from backend.app.config import (
        CAT_DF_PATH, ASPECT_DF_PATH, FAISS_ZIP_PATH, FAISS_EXTRACT_PATH, EMBEDDING_MODEL,
    )
    import zipfile
    import pandas as pd
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_community.vectorstores import FAISS

    t0 = time.time()
    print(f"{S2}\n ALL-IN-ONE PIPELINE DEBUG\n URL: {url}\n{S2}")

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

    # Instrument Tavily to log every call
    _orig_cached_query = P._tavily_cached_query
    def _logged_query(query: str) -> dict:
        cache_dir = pathlib.Path(P.__file__).resolve().parent.parent / ".tavily_cache"
        key = hashlib.md5(query.strip().lower().encode()).hexdigest()
        cached = (cache_dir / f"{key}.json").exists()
        resp = _orig_cached_query(query)
        TAVILY_CALLS.append({"query": query, "cached": cached, "response": resp})
        return resp
    P._tavily_cached_query = _logged_query

    # ── [1] INPUT ────────────────────────────────────────────────────────────
    hdr(1, "INPUT (SerpApi)")
    cache_dir = pathlib.Path("debug_cache"); cache_dir.mkdir(exist_ok=True)
    h = hashlib.md5(url.encode()).hexdigest()[:10]
    serp_cache = cache_dir / f"serp_{h}.json"
    if serp_cache.exists():
        raw = json.loads(serp_cache.read_text(encoding="utf-8")); print("  [cached]")
    else:
        raw = P.get_ebay_product_details(url)
        serp_cache.write_text(json.dumps(raw), encoding="utf-8")
    main_dict = P.build_ebay_dict(raw, link=url)
    print(f"  Title    : {main_dict['title']}")
    print(f"  Category : {main_dict['categories']}")
    print(f"  Specs ({len(main_dict['item_specs'])}):")
    for k, v in main_dict["item_specs"].items():
        print(f"    {k}: {str(v)[:70]}")

    # ── [2] METADATA ─────────────────────────────────────────────────────────
    hdr(2, "METADATA (query construction)")
    meta_cache = cache_dir / f"meta_{h}.json"
    fmt_input = P.build_formatted_input(main_dict)
    if meta_cache.exists():
        llm_output = json.loads(meta_cache.read_text(encoding="utf-8")); print("  [cached]")
    else:
        llm_output = P.extract_metadata(fmt_input, groq_llm)
        meta_cache.write_text(json.dumps(llm_output), encoding="utf-8")
    for k in ("search_query", "search_query_simple", "mpn_oem_list", "brand_list", "category"):
        print(f"  {k:<22}: {llm_output.get(k)}")

    mpn_list   = [m for m in llm_output.get("mpn_oem_list", []) if m and "NO MPN" not in m.upper()]
    brand_list = llm_output.get("brand_list", [])
    if not mpn_list:
        issue("NO VALID MPN — all searches skipped; only title/audit optimization possible")

    # ── [3] CATEGORY ─────────────────────────────────────────────────────────
    hdr(3, "CATEGORY + ASPECTS")
    aspect_df, category_id, cat_results = P.resolve_category(llm_output)
    print(f"  Matched : [{category_id}] {cat_results['candidates'][0]['category']}")
    mand = [r for _, r in aspect_df.iterrows() if str(r.get('is_mandatory','')).lower() == 'yes']
    print(f"  Aspects : {len(aspect_df)} total, {len(mand)} mandatory")
    print(f"  Fields  : {list(aspect_df['aspectname'])}")

    # ── [4] SCORE BEFORE ─────────────────────────────────────────────────────
    hdr(4, "SCORE BEFORE")
    score_before = P.score_listing(main_dict, aspect_df, cat_results)
    print(f"  Health: {score_before['health_score']}%  | category_correct={score_before['category_correct']}")
    for dim, d in score_before.get("breakdown", {}).items():
        print(f"    {dim:<12} {d.get('score')}/{d.get('max')}")
        for iss in d.get("issues", [])[:3]:
            print(f"      - {str(iss)[:90]}")
    print(f"  Missing: {score_before['missing_spec_keys']}")

    # Audit
    audit_result = P.audit_and_clean(main_dict, score_before, audit_llm, cat_results=cat_results)
    score_before = audit_result["score"]
    o_dict       = copy.deepcopy(audit_result["clean_dict"])
    print(f"  After audit: {score_before['health_score']}%")

    # Early fitment from title
    junk = {"", "does not apply", "n/a", "none", "unknown", "-"}
    for fld, v in P._extract_from_title(o_dict.get("title", "")).items():
        if str(o_dict["item_specs"].get(fld, "")).strip().lower() in junk:
            o_dict["item_specs"][fld] = v

    _pb = P._normalize((brand_list + [""])[0])
    _vm = P._normalize(o_dict["item_specs"].get("Make", "") or o_dict["item_specs"].get("Manufacturer", ""))
    is_oem = bool(_pb and _vm and _pb == _vm)

    # ── [5] SEARCH ───────────────────────────────────────────────────────────
    hdr(5, "SEARCH (all rounds, orchestrated exactly like the pipeline)")
    seen_urls: set = set()
    all_docs: list = []
    brand_pool: list = []
    got_mpn = False

    def show_round(name, docs, ranked):
        n_mpn = sum(1 for d in ranked if d.get("mpn_confirmed"))
        print(f"  {name}: {len(docs)} docs -> {len(ranked)} selected ({n_mpn} MPN)")
        for d in ranked:
            tag = "MPN  " if d.get("mpn_confirmed") else "brand"
            print(f"    [{tag}] {d['url'][:75]}")
        return n_mpn

    def missing_now():
        return set(P.get_missing_or_junk_keys(o_dict, aspect_df))

    fills: list = []   # (round, raw_response, filled_fields)

    def do_fill(round_name, docs):
        nonlocal o_dict
        before = copy.deepcopy(o_dict["item_specs"])
        o_dict = P.fill_missing_specs(o_dict, docs, aspect_df, gemini_llm)
        newly = {k: o_dict["item_specs"][k] for k in o_dict["item_specs"]
                 if str(before.get(k, "")) != str(o_dict["item_specs"].get(k, ""))}
        print(f"    -> filled: {json.dumps(newly, ensure_ascii=False)[:300]}")
        fills.append((round_name, newly))
        if not newly:
            issue(f"{round_name}: LLM fill returned nothing despite {len(docs)} docs")

    if mpn_list:
        sub("Search #1")
        docs1   = P.first_combined_search(llm_output, is_oem=is_oem)
        ranked1 = P._dedup_across_docs(P._rank_docs(docs1, list(missing_now()), seen_urls, max_docs=3))
        seen_urls.update(d["url"] for d in docs1); all_docs.extend(docs1)
        n1 = show_round("S1", docs1, ranked1)
        mpn1 = [d for d in ranked1 if d.get("mpn_confirmed")]
        brand_pool.extend(d for d in ranked1 if not d.get("mpn_confirmed"))
        if mpn1:
            got_mpn = True
            do_fill("S1", mpn1)
        elif not docs1:
            issue("S1 returned ZERO docs — check queries in section [5] / Tavily quota")

        m1 = missing_now()
        print(f"  After S1 missing ({len(m1)}): {sorted(m1)}")

        run_s2 = not got_mpn or len(m1) > 4
        if run_s2:
            sub("Search #2")
            sc = P.score_listing(o_dict, aspect_df, cat_results)
            docs2   = P.second_combined_search(llm_output, sc, is_oem=is_oem)
            ranked2 = P._dedup_across_docs(P._rank_docs(docs2, list(m1), seen_urls, max_docs=3))
            seen_urls.update(d["url"] for d in docs2); all_docs.extend(docs2)
            show_round("S2", docs2, ranked2)
            mpn2 = [d for d in ranked2 if d.get("mpn_confirmed")]
            brand_pool.extend(d for d in ranked2 if not d.get("mpn_confirmed"))
            if mpn2:
                got_mpn = True
                do_fill("S2", mpn2)
            elif docs2 == []:
                issue("S2 (incl. fallback) returned zero docs")
        else:
            print("  S2 skipped (MPN found, <=4 missing)")

        m2 = missing_now()
        run_s3 = not got_mpn or bool(m2 & P._FITMENT_FIELDS) or len(m2) > 3
        if run_s3:
            sub("Search #3")
            docs3   = P.third_combined_search(llm_output, list(m2), is_oem=is_oem)
            ranked3 = P._dedup_across_docs(P._rank_docs(docs3, list(m2), seen_urls, max_docs=3))
            seen_urls.update(d["url"] for d in docs3); all_docs.extend(docs3)
            show_round("S3", docs3, ranked3)
            mpn3 = [d for d in ranked3 if d.get("mpn_confirmed")]
            brand_pool.extend(d for d in ranked3 if not d.get("mpn_confirmed"))
            if mpn3:
                got_mpn = True
                do_fill("S3", mpn3)
        else:
            print("  S3 skipped")

        mf = missing_now()
        if mf and brand_pool:
            sub("Brand fallback (tier-2)")
            rb = P._dedup_across_docs(P._rank_docs(brand_pool, list(mf), set(), max_docs=3))
            if rb:
                do_fill("brand-fallback", rb)

    # Tavily call ledger
    sub("TAVILY CALL LEDGER (quota audit)")
    spent = 0
    for c in TAVILY_CALLS:
        n_res = len(c["response"].get("results", []))
        cost  = 0 if c["cached"] else 2
        spent += cost
        print(f"  [{'cache' if c['cached'] else '2 crd'}] \"{c['query'][:55]}\" -> {n_res} results")
    print(f"  TOTAL SPENT THIS RUN: {spent} credits ({len(TAVILY_CALLS)} calls)")

    # Fitment injection
    for fld, v in (P._extract_fitment_from_docs(all_docs, brand_list=brand_list) if all_docs else {}).items():
        ex = str(o_dict["item_specs"].get(fld, "")).strip().lower()
        if not ex or ex in junk:
            o_dict["item_specs"][fld] = v
            print(f"  [fitment-inject] {fld} = {v}")

    # ── [6] FILL SUMMARY ─────────────────────────────────────────────────────
    hdr(6, "FILL SUMMARY")
    for rnd, newly in fills:
        print(f"  {rnd}: {list(newly.keys())}")
    final_missing = missing_now()
    print(f"  UNFILLED at end ({len(final_missing)}): {sorted(final_missing)}")

    # ── [7] SCORE AFTER ──────────────────────────────────────────────────────
    hdr(7, "SCORE AFTER")
    score_after = P.score_listing(o_dict, aspect_df, cat_results)
    print(f"  Health: {score_before['health_score']}% -> {score_after['health_score']}%")
    for dim, d in score_after.get("breakdown", {}).items():
        print(f"    {dim:<12} {d.get('score')}/{d.get('max')}")

    # ── [8] FINAL TABLE ──────────────────────────────────────────────────────
    hdr(8, "BEFORE vs AFTER SPECS")
    orig, enr = main_dict["item_specs"], o_dict["item_specs"]
    for k in sorted(set(orig) | set(enr)):
        b = str(orig.get(k, "(missing)"))[:26]
        a = enr.get(k, "(missing)")
        a = ", ".join(map(str, a)) if isinstance(a, list) else str(a)
        tag = "NEW" if k not in orig else ("CHG" if b != a[:26] else "   ")
        print(f"  [{tag}] {k:<30} {b:<28} {a[:34]}")

    # ── [9] AUTO-DETECTED ISSUES ─────────────────────────────────────────────
    hdr(9, "AUTO-DETECTED ISSUES")
    for p in consistency_checks(o_dict["item_specs"]):
        issue(p)
    if not got_mpn and mpn_list:
        issue("No MPN-confirmed docs in ANY search — specs came from brand-tier only (lower confidence)")
    if score_after["health_score"] < 70:
        issue(f"Final score {score_after['health_score']}% is below 70% — check unfilled fields + title/description dims")

    if ISSUES:
        print(f"\n  {len(ISSUES)} issue(s):")
        for i, p in enumerate(ISSUES, 1):
            print(f"   {i}. {p}")
    else:
        print("  None detected. Pipeline output looks clean.")

    print(f"\n{S2}\n DONE in {time.time()-t0:.0f}s | score {score_before['health_score']}% -> "
          f"{score_after['health_score']}% | filled {len(enr)-len(orig)} new fields | "
          f"{len(final_missing)} unfilled | {spent} Tavily credits\n{S2}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print('Usage: python debug_all.py "https://www.ebay.com/itm/ITEM_ID"')
        sys.exit(1)
    main(sys.argv[1])
