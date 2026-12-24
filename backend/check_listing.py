"""
Shows the raw data that SerpApi returns for one eBay listing.
Use it when a listing shows no item specifics or no part number.
Uses 1 SerpApi search (2 if the first has no specs). Does not use any LLM or Tavily quota.

Run from the backend folder:
    python check_listing.py "https://www.ebay.com/itm/154900587271"
"""
import json
import sys

from app.pipeline import get_ebay_product_details, build_ebay_dict

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

if len(sys.argv) < 2:
    print('Usage: python check_listing.py "<ebay listing link>"')
    sys.exit(1)

url = sys.argv[1]
raw = get_ebay_product_details(url)
product = raw.get("product_results", {})

print("SerpApi error :", raw.get("error", "none"))
print("Product fields:", list(product.keys()))
print()
print("RAW SPECIFICATIONS")
print(json.dumps(product.get("specifications"), indent=2, ensure_ascii=False))

listing = build_ebay_dict(raw, link=url)
print()
print("WHAT THE APP READS")
print("Title      :", listing["title"])
print("Category   :", listing["categories"])
print("Description:", listing["description"][:500])
print("Specs      :", json.dumps(listing["item_specs"], indent=2, ensure_ascii=False))
