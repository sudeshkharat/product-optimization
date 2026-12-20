"""
Corrective patch: moves the scoring cells to after the FAISS execution cell.
"""
import json

with open('item_spec_extract (1).ipynb', 'r', encoding='utf-8') as f:
    nb = json.load(f)

cells = nb['cells']

# ── 1. Pull out the 3 misplaced scoring cells (currently at 11, 12, 13) ────
# They are: markdown "## Scoring Engine", scoring def code, scoring run code
scoring_md  = cells.pop(11)   # "## Scoring Engine"  markdown
scoring_def = cells.pop(11)   # SCORING_DEF          code  (shifts down after pop)
scoring_run = cells.pop(11)   # SCORING_RUN          code

# Verify we grabbed the right ones
assert scoring_md['cell_type'] == 'markdown', "Expected markdown scoring header"
assert 'score_ebay_listing' in ''.join(scoring_def['source']), "Expected scoring def"
assert 'score_report' in ''.join(scoring_run['source']), "Expected scoring run"

# ── 2. Find the FAISS execution cell (cat_df = pd.read_parquet ...) ─────────
faiss_exec_idx = -1
for i, c in enumerate(cells):
    src = ''.join(c['source'])
    if 'cat_df = pd.read_parquet' in src and 'generate_aspect_df' in src:
        faiss_exec_idx = i
        break

assert faiss_exec_idx >= 0, "FAISS execution cell not found"
print(f"FAISS execution cell at index: {faiss_exec_idx}")

# ── 3. Insert scoring cells AFTER FAISS execution ────────────────────────────
cells.insert(faiss_exec_idx + 1, scoring_md)
cells.insert(faiss_exec_idx + 2, scoring_def)
cells.insert(faiss_exec_idx + 3, scoring_run)

nb['cells'] = cells

with open('item_spec_extract (1).ipynb', 'w', encoding='utf-8') as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)

print(f'Done. Total cells: {len(cells)}')
for i, c in enumerate(cells):
    src = ''.join(c['source'])[:80].encode('ascii', 'replace').decode().replace('\n', ' ')
    print(f'  {i:2d}  {c["cell_type"]:8s}  {src}')
