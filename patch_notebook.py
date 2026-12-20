import json

with open('item_spec_extract (1).ipynb', 'r', encoding='utf-8') as f:
    nb = json.load(f)

def code_cell(src):
    return {'cell_type': 'code', 'execution_count': None, 'metadata': {}, 'outputs': [], 'source': src}

def md_cell(src):
    return {'cell_type': 'markdown', 'metadata': {}, 'source': src}

cells = nb['cells']

# ─────────────────────────────────────────────────────────────────────────────
# CELL A: Scoring engine definition
# ─────────────────────────────────────────────────────────────────────────────
SCORING_DEF = """\
import re

# ──────────────────────────────────────────────────────────────────────────────
# SCORING ENGINE
# ──────────────────────────────────────────────────────────────────────────────

def get_missing_or_junk_keys(main_dict, aspect_df):
    \"\"\"Returns aspect names that are absent or contain junk values.\"\"\"
    seller_specs = main_dict.get("item_specs", {})
    junk_values  = {"does not apply", "na", "n/a", "none", "null", "unknown", "-", "", " "}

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
        elif isinstance(val, str) and val.strip().lower() in junk_values:
            missing.append(name)
        elif isinstance(val, list) and not val:
            missing.append(name)
    return missing


def score_ebay_listing(main_dict, aspect_df_filtered, cat_match_results):
    \"\"\"
    Scores an eBay automotive listing across 4 dimensions (total 100 pts).
    Returns score_report with health_score and optimization_opportunity.
    \"\"\"
    title       = main_dict.get("title", "")
    description = main_dict.get("description", "")
    seller_cat  = main_dict.get("categories", "")
    matched_cat = (cat_match_results.get("candidates") or [{}])[0].get("category", "")

    # ── 1. Title  (30 pts) ────────────────────────────────────────────────────
    t_score  = 30
    t_issues = []
    t_len    = len(title)

    if t_len < 30:
        t_score -= 20
        t_issues.append(f"Too short ({t_len} chars) — target 60-80")
    elif t_len < 60:
        t_score -= 8
        t_issues.append(f"Below ideal length ({t_len} chars) — target 60-80")
    elif t_len > 80:
        t_score -= 5
        t_issues.append(f"Exceeds 80-char limit ({t_len} chars)")

    words = title.split()
    caps  = [w for w in words if w.isupper() and len(w) > 2
             and not re.match(r"^[A-Z0-9]{2,5}$", w)]
    if len(caps) > 2:
        t_score -= 8
        t_issues.append(f"Excessive ALL CAPS words: {caps}")

    freq = {}
    for w in [w.lower().strip("()[],-") for w in words if len(w) > 3]:
        freq[w] = freq.get(w, 0) + 1
    stuffed = [w for w, c in freq.items() if c > 1]
    if stuffed:
        t_score -= 5
        t_issues.append(f"Repeated words (keyword stuffing): {stuffed}")

    # ── 2. Description  (20 pts) ──────────────────────────────────────────────
    d_score  = 20
    d_issues = []
    d_len    = len(description)

    if d_len == 0:
        d_score  = 0
        d_issues.append("Missing description")
    elif d_len < 100:
        d_score -= 12
        d_issues.append(f"Too short ({d_len} chars)")
    elif d_len < 200:
        d_score -= 5
        d_issues.append(f"Could be more detailed ({d_len} chars)")

    # ── 3. Category  (20 pts) ─────────────────────────────────────────────────
    c_score     = 20
    c_issues    = []
    cat_correct = True

    def _nc(s): return re.sub(r"[^a-z0-9]", "", s.lower())

    if not matched_cat:
        c_score     = 0
        cat_correct = False
        c_issues.append("No matching official eBay category found")
    elif _nc(seller_cat) != _nc(matched_cat):
        c_score    -= 10
        cat_correct = False
        c_issues.append("Seller category does not match official eBay category")
        c_issues.append(f"  Seller:   '{seller_cat}'")
        c_issues.append(f"  Official: '{matched_cat}'")

    # ── 4. Item Spec Completeness  (30 pts) ───────────────────────────────────
    s_score   = 30
    s_issues  = []
    missing   = get_missing_or_junk_keys(main_dict, aspect_df_filtered)
    total_asp = len(aspect_df_filtered)
    filled    = total_asp - len(missing)
    pct       = round(filled / total_asp * 100, 1) if total_asp > 0 else 0.0

    if   pct < 30: s_score = 5
    elif pct < 50: s_score = 12
    elif pct < 70: s_score = 20
    elif pct < 85: s_score = 25

    s_issues.append(f"{filled}/{total_asp} aspects filled ({pct}%)")
    if missing:
        s_issues.append(f"Missing: {missing}")

    # ── Totals ────────────────────────────────────────────────────────────────
    raw_total = max(0, t_score) + max(0, d_score) + max(0, c_score) + s_score
    health    = round(raw_total, 1)
    opp       = round(100 - health, 1)

    return {
        "health_score":             health,
        "optimization_opportunity": opp,
        "breakdown": {
            "title":       {"score": max(0, t_score), "max": 30, "issues": t_issues},
            "description": {"score": max(0, d_score), "max": 20, "issues": d_issues},
            "category":    {"score": max(0, c_score), "max": 20, "issues": c_issues,
                            "correct": cat_correct, "matched": matched_cat},
            "item_specs":  {"score": s_score,         "max": 30, "issues": s_issues,
                            "completeness_pct": pct, "filled": filled, "total": total_asp},
        },
        "category_correct":  cat_correct,
        "matched_category":  matched_cat,
        "missing_spec_keys": missing,
    }
"""

SCORING_RUN = """\
score_report = score_ebay_listing(main_dict, aspect_df_filtered, cat_match_results)

print(f"Health Score             : {score_report['health_score']}%")
print(f"Optimization Opportunity : {score_report['optimization_opportunity']}%")
print()
for section, data in score_report["breakdown"].items():
    status = "OK" if data["score"] == data["max"] else "NEEDS WORK"
    print(f"  [{status}] {section.upper()}  {data['score']}/{data['max']}")
    for issue in data.get("issues", []):
        print(f"    - {issue}")
print()
print("Missing spec keys:", score_report["missing_spec_keys"])
"""

# ─────────────────────────────────────────────────────────────────────────────
# CELL B: Second targeted Tavily search
# ─────────────────────────────────────────────────────────────────────────────
TAVILY2_DEF = """\
# ──────────────────────────────────────────────────────────────────────────────
# SECOND TAVILY SEARCH  — targeted at filling specific missing specs
# ──────────────────────────────────────────────────────────────────────────────

def build_enrichment_query(llm_output_dict, score_report):
    \"\"\"
    Builds a focused query using corrected category, missing high-value
    aspect names, MPN, and Brand.
    \"\"\"
    mpn_list    = [m for m in llm_output_dict.get("mpn_oem_list", [])
                   if m and "NO MPN" not in m.upper()]
    brand_list  = llm_output_dict.get("brand_list", [])
    matched_cat = score_report.get("matched_category", "")
    missing     = score_report.get("missing_spec_keys", [])

    parts = []

    if brand_list:
        parts.append(brand_list[0])
    if mpn_list:
        parts.append(mpn_list[0])

    # If original category was wrong, add the corrected part type
    if not score_report.get("category_correct") and matched_cat:
        part_type = matched_cat.split(":")[-1].strip()
        if part_type:
            parts.append(part_type)

    # High-value specs that are searchable and missing
    priority = [
        "OE/OEM Part Number", "Interchange Part Number",
        "Material", "Finish", "Surface Finish",
        "Diameter", "Bolt Pattern", "Offset", "Width",
        "Number of Pieces", "Warranty",
    ]
    targeted = [k for k in priority if k in missing][:4]
    if targeted:
        parts.extend(targeted)

    parts.append("specifications")
    return " ".join(filter(None, parts))


def run_enrichment_search(llm_output_dict, score_report, tavily_client, debug=False):
    \"\"\"
    Runs a second Tavily advanced search.
    Falls back to accepting all results when no MPN/brand is available
    (handles unbranded/white-label parts).
    \"\"\"
    query      = build_enrichment_query(llm_output_dict, score_report)
    mpn_list   = [m for m in llm_output_dict.get("mpn_oem_list", [])
                  if m and "NO MPN" not in m.upper()]
    brand_list = llm_output_dict.get("brand_list", [])

    if debug:
        print(f"Enrichment query: {query}")

    response = tavily_client.search(query=query, search_depth="advanced")

    docs = []
    for r in response.get("results", []):
        content = r.get("content", "")

        # Only filter by MPN/brand when we actually have identifiers
        if mpn_list or brand_list:
            mpn_ok   = (not mpn_list)   or any(normalize_text(m) in normalize_text(content) for m in mpn_list)
            brand_ok = (not brand_list) or any(normalize_text(b) in normalize_text(content) for b in brand_list)
            if not (mpn_ok and brand_ok):
                continue

        cleaned = remove_links_from_markdown(content)
        cleaned = clean_markdown_for_llm(cleaned)
        if not cleaned.strip():
            continue

        docs.append({"url": r.get("url"), "title": r.get("title", ""), "markdown": cleaned})
        if debug:
            print("Accepted:", r.get("url"))

    return docs
"""

TAVILY2_RUN = """\
enrichment_docs  = run_enrichment_search(
    llm_output_dict, score_report, tavily_client, debug=True
)
print(f"\\nEnrichment docs collected: {len(enrichment_docs)}")
enrichment_input = enrichment_docs[:3]
"""

# ─────────────────────────────────────────────────────────────────────────────
# CELL C: Title + description optimization
# ─────────────────────────────────────────────────────────────────────────────
TITLE_OPT = """\
# ──────────────────────────────────────────────────────────────────────────────
# TITLE OPTIMIZATION
# ──────────────────────────────────────────────────────────────────────────────

def optimize_title(main_dict, score_report, llm):
    \"\"\"Rewrites the eBay title to comply with eBay SEO rules (max 80 chars).\"\"\"
    title      = main_dict.get("title", "")
    item_specs = main_dict.get("item_specs", {})
    t_issues   = score_report["breakdown"]["title"]["issues"]

    key_fields = [
        "Brand", "MPN", "Interchange Part Number", "OE/OEM Part Number",
        "Placement on Vehicle", "Fitment Type", "Material", "Finish",
        "Diameter", "Bolt Pattern", "Offset", "Width", "Type",
    ]
    key_specs = {k: v for k, v in item_specs.items() if k in key_fields}

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         \"\"\"You are an eBay automotive listing title optimizer.

eBay Title Rules (NON-NEGOTIABLE):
- Hard limit: 80 characters (count every character including spaces)
- Ideal length: 60-80 characters
- NO all-caps words  (short abbreviations like OEM MPN ABS are fine)
- NO repeated words (no keyword stuffing)
- NO special characters: & % # @ ! * ^
- Include: Brand, Part Type, key fitment hint, MPN if short enough
- Do NOT add any information not present in the provided data
- Return ONLY the final title string — no explanation, no quotes\"\"\"),
        ("human",
         \"\"\"Current Title: {title}

Issues to Fix: {issues}

Available Specs: {specs}

Optimized Title:\"\"\")
    ])

    result = (prompt | llm).invoke({
        "title":  title,
        "issues": str(t_issues) if t_issues else "None",
        "specs":  json.dumps(key_specs, ensure_ascii=False),
    })

    optimized = result.content.strip() if hasattr(result, "content") else str(result).strip()
    if len(optimized) > 80:
        optimized = optimized[:80].rsplit(" ", 1)[0]
    return optimized
"""

DESC_OPT = """\
# ──────────────────────────────────────────────────────────────────────────────
# DESCRIPTION OPTIMIZATION
# ──────────────────────────────────────────────────────────────────────────────

def optimize_description(main_dict, score_report, llm):
    \"\"\"Generates an optimized eBay plain-text description (150-400 words).\"\"\"
    title        = main_dict.get("title", "")
    current_desc = main_dict.get("description", "")
    item_specs   = main_dict.get("item_specs", {})
    d_issues     = score_report["breakdown"]["description"]["issues"]

    prompt = ChatPromptTemplate.from_messages([
        ("system",
         \"\"\"You are an eBay automotive listing description writer.

Description Rules:
- Plain text only — NO HTML tags
- 150-400 words
- One-sentence product summary at the top
- Bullet points for key specs (use -)
- Include a compatibility / fitment note at the end
- Professional tone — no hype words (Best!, Cheap!, Amazing!)
- Do NOT invent specs not present in the provided data
- Return ONLY the description text — no explanation, no labels\"\"\"),
        ("human",
         \"\"\"Product Title: {title}

Current Description: {current_desc}

Issues to Fix: {issues}

Item Specs: {specs}

Optimized Description:\"\"\")
    ])

    result = (prompt | llm).invoke({
        "title":        title,
        "current_desc": current_desc if current_desc else "(none)",
        "issues":       str(d_issues) if d_issues else "None",
        "specs":        json.dumps(item_specs, ensure_ascii=False),
    })

    return result.content.strip() if hasattr(result, "content") else str(result).strip()
"""

FINAL_RUN = """\
import copy

# ── Deep copy — main_dict is never mutated ────────────────────────────────
o_dict = copy.deepcopy(main_dict)
model  = initialize_llm()

# ── Step 1: Fill specs from first Tavily search ───────────────────────────
o_dict = fill_missing_specs_with_llm(
    main_dict=o_dict,
    llm_input_markdown=llm_input_markdown,
    aspect_df=aspect_df_filtered,
    llm=model
)

# ── Step 2: Fill specs from second targeted Tavily search ─────────────────
if enrichment_input:
    o_dict = fill_missing_specs_with_llm(
        main_dict=o_dict,
        llm_input_markdown=enrichment_input,
        aspect_df=aspect_df_filtered,
        llm=model
    )

# ── Step 3: Re-score after enrichment ────────────────────────────────────
score_after = score_ebay_listing(o_dict, aspect_df_filtered, cat_match_results)
print(f"Score BEFORE enrichment : {score_report['health_score']}%")
print(f"Score AFTER  enrichment : {score_after['health_score']}%")

# ── Step 4: Optimize title ────────────────────────────────────────────────
optimized_title = optimize_title(o_dict, score_after, model)
print(f"\\nOriginal Title  : {main_dict['title']}")
print(f"Optimized Title : {optimized_title}  ({len(optimized_title)} chars)")

# ── Step 5: Optimize description ─────────────────────────────────────────
optimized_desc = optimize_description(o_dict, score_after, model)
print(f"\\n--- Optimized Description ---\\n{optimized_desc}")

# ── Store results ─────────────────────────────────────────────────────────
o_dict["optimized_title"]       = optimized_title
o_dict["optimized_description"] = optimized_desc
o_dict["score_before"]          = score_report
o_dict["score_after"]           = score_after
"""

FINAL_DF = """\
final_df = prepare_final_df(o_dict)

summary_cols = {
    "item_id":                  o_dict.get("item_id"),
    "original_title":           main_dict["title"],
    "optimized_title":          optimized_title,
    "health_score_before":      score_report["health_score"],
    "health_score_after":       score_after["health_score"],
    "optimization_opportunity": score_report["optimization_opportunity"],
    "category_corrected":       not score_report["category_correct"],
    "matched_category":         score_report["matched_category"],
}
summary_df = pd.DataFrame([summary_cols])
display(summary_df)
display(final_df)
print("\\n--- Optimized Description ---")
print(optimized_desc)
"""

# ─────────────────────────────────────────────────────────────────────────────
# FIND INSERTION POINTS AND PATCH
# ─────────────────────────────────────────────────────────────────────────────

def find_cell(cells, needle, require_no_def=False):
    for i, c in enumerate(cells):
        src = ''.join(c['source'])
        if needle in src:
            if require_no_def and 'def ' in src:
                continue
            return i
    return -1

# 1. Insert scoring after the FAISS execution cell (contains 'aspect_df_filtered, category_id')
idx = find_cell(cells, 'aspect_df_filtered, category_id, cat_match_results')
assert idx >= 0, "FAISS run cell not found"
cells.insert(idx + 1, md_cell('## Scoring Engine'))
cells.insert(idx + 2, code_cell(SCORING_DEF))
cells.insert(idx + 3, code_cell(SCORING_RUN))

# 2. Insert second Tavily search after first Tavily run cell
#    (cell that calls search_and_collect_markdown but doesn't define it)
idx = find_cell(cells, 'search_and_collect_markdown', require_no_def=True)
assert idx >= 0, "First Tavily run cell not found"
cells.insert(idx + 1, md_cell('## Second Tavily Search — Targeted Enrichment'))
cells.insert(idx + 2, code_cell(TAVILY2_DEF))
cells.insert(idx + 3, code_cell(TAVILY2_RUN))

# 3. Insert title/desc optimization + final run before prepare_final_df definition
idx = find_cell(cells, 'def prepare_final_df')
assert idx >= 0, "prepare_final_df cell not found"
cells.insert(idx, md_cell('## Title & Description Optimization'))
cells.insert(idx + 1, code_cell(TITLE_OPT))
cells.insert(idx + 2, code_cell(DESC_OPT))
cells.insert(idx + 3, code_cell(FINAL_RUN))

# 4. The prepare_final_df cell contains both the def AND the example call.
#    Split it: keep only the def, then append FINAL_DF as a new cell after it.
idx = find_cell(cells, 'def prepare_final_df')
assert idx >= 0, "prepare_final_df cell not found"
src = ''.join(cells[idx]['source'])
# Keep only lines up to (not including) the "# Example usage" block
def_lines = []
for line in src.splitlines(keepends=True):
    if line.strip().startswith('# Example'):
        break
    def_lines.append(line)
cells[idx] = code_cell(''.join(def_lines))
cells.insert(idx + 1, code_cell(FINAL_DF))

# 5. Fix shallow copy cell
idx = find_cell(cells, 'temp_dict=main_dict')
if idx >= 0:
    cells[idx] = code_cell('# o_dict is created with copy.deepcopy(main_dict) in the final pipeline cell\n')

nb['cells'] = cells

with open('item_spec_extract (1).ipynb', 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

print(f'Done. Total cells: {len(cells)}')
for i, c in enumerate(cells):
    src = ''.join(c['source'])[:70].replace('\n', ' ')
    print(f'  {i:2d}  {c["cell_type"]:8s}  {src}')
