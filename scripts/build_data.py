"""Build the synthetic data for the Snap & Reorder prototype.

Everything here is fictional: brands, product codes, prices and stock levels.
Outputs:
  data/catalog.csv            the distributor's catalog (house brand + partner brands)
  data/competitor_items.csv   products as they appear on boxes from other brands
  data/test_images/*.png      rendered box and shelf photos
  data/ground_truth.csv       the correct catalog match for every test image
"""
import csv, json, random, itertools
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

random.seed(42)
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"; IMG = DATA / "test_images"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_R = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

CATALOG_BRANDS = ["ProChoice", "Dentra", "Medivo", "Clinix"]          # sold by the distributor
OTHER_BRANDS = ["Vertex Dental", "BrightGuard", "Nordic Care", "Acme Dental"]  # seen on clinic shelves

# category -> (attribute grid, pack sizes, base price CAD, name template)
CATS = {
 "gloves": (dict(material=["nitrile", "latex"], color=["blue", "purple"], size=["S", "M", "L"]),
            [100, 200], 11.0, "{material} exam gloves, {color}, powder-free, size {size}"),
 "masks": (dict(level=["ASTM Level 1", "ASTM Level 3"], color=["blue", "white"]),
           [50], 9.5, "earloop procedure masks, {level}, {color}"),
 "bibs": (dict(color=["blue", "white"], ply=["2-ply", "3-ply"]), [500], 28.0, "patient bibs, {ply}, {color}"),
 "prophy_paste": (dict(grit=["fine", "medium", "coarse"], flavor=["mint", "cherry"]), [200], 24.0,
                  "prophy paste cups, {grit} grit, {flavor}"),
 "composite": (dict(shade=["A1", "A2", "A3", "B1"]), [1], 42.0, "universal composite, shade {shade}, 4 g syringe"),
 "impression": (dict(body=["light body", "heavy body"], set=["fast set", "regular set"]), [2], 36.0,
                "VPS impression material, {body}, {set}, 50 ml cartridges"),
 "burs": (dict(type=["carbide", "diamond"], shape=["round #2", "round #4", "pear #330"]), [10], 18.0,
          "{type} burs, FG, {shape}"),
 "pouches": (dict(size=["3.5 x 9 in", "5.25 x 10 in", "7.5 x 13 in"]), [200], 14.0,
             "self-seal sterilization pouches, {size}"),
 "wipes": (dict(type=["alcohol-based", "alcohol-free"]), [160], 12.5, "surface disinfectant wipes, {type}"),
 "saliva_ejectors": (dict(color=["clear/blue", "clear/white"]), [100], 7.0, "saliva ejectors, {color} tip"),
}
UNIT = {"gloves": "gloves", "masks": "masks", "bibs": "bibs", "prophy_paste": "cups", "composite": "syringe",
        "impression": "cartridges", "burs": "burs", "pouches": "pouches", "wipes": "wipes", "saliva_ejectors": "ejectors"}

def variants(cat):
    grid, packs, base, tpl = CATS[cat]
    keys = list(grid)
    for combo in itertools.product(*[grid[k] for k in keys]):
        attrs = dict(zip(keys, combo))
        for pack in packs:
            yield attrs, pack, base, tpl

# ---------- catalog ----------
catalog, n = [], 1000
for cat in CATS:
    for attrs, pack, base, tpl in variants(cat):
        brands = random.sample(CATALOG_BRANDS, k=2)  # each variant sold under two brands
        for b in brands:
            n += 1
            price = round(base * (pack / CATS[cat][1][0]) * random.uniform(0.85, 1.2), 2)
            catalog.append(dict(sku=f"SKU-{n}", brand=b, mfr_code=f"{b[:2].upper()}-{random.randint(10000, 99999)}", category=cat,
                                name=f"{b} {tpl.format(**attrs)}", pack_size=pack, unit=UNIT[cat],
                                attributes=json.dumps(attrs), price_cad=price,
                                in_stock=random.random() > 0.15))
# guarantee every variant has at least one in-stock option and point OOS items to it
def key(row): return (row["category"], row["attributes"])
by_key = {}
for r in catalog: by_key.setdefault(key(r), []).append(r)
for rows in by_key.values():
    if not any(r["in_stock"] for r in rows): rows[0]["in_stock"] = True
for r in catalog:
    alt = [x for x in by_key[key(r)] if x["in_stock"] and x["sku"] != r["sku"]]
    r["in_stock_alternative"] = "" if r["in_stock"] or not alt else alt[0]["sku"]

with open(DATA / "catalog.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(catalog[0])); w.writeheader(); w.writerows(catalog)

# ---------- test images ----------
COLORS = {"ProChoice": (31, 78, 140), "Dentra": (20, 130, 110), "Medivo": (150, 40, 60), "Clinix": (90, 60, 150),
          "Vertex Dental": (200, 90, 20), "BrightGuard": (0, 120, 180), "Nordic Care": (60, 90, 60), "Acme Dental": (120, 120, 120)}
def font(p, s): return ImageFont.truetype(p, s)

def draw_box(brand, title_lines, pack, unit, code, w=520, h=360):
    box = Image.new("RGB", (w, h), (245, 245, 240)); d = ImageDraw.Draw(box)
    d.rectangle([0, 0, w, 70], fill=COLORS[brand])
    d.text((18, 14), brand.upper(), font=font(FONT_B, 34), fill="white")
    y = 92
    for i, line in enumerate(title_lines):
        d.text((18, y), line, font=font(FONT_B if i == 0 else FONT_R, 26 if i == 0 else 22), fill=(30, 30, 30)); y += 36
    label = f"{pack} {unit}"; fb = font(FONT_B, 26); tw = d.textlength(label, font=fb)
    d.rounded_rectangle([18, h - 92, 18 + tw + 28, h - 22], radius=10, outline=COLORS[brand], width=4)
    d.text((32, h - 78), label, font=fb, fill=COLORS[brand])
    for i in range(40):  # fake barcode
        x = w - 200 + i * 4
        if random.random() > 0.35: d.rectangle([x, h - 92, x + 2, h - 40], fill="black")
    d.text((w - 200, h - 36), code, font=font(FONT_R, 14), fill="black")
    return box

def photo(boxes, size=(1000, 760)):
    bg = Image.new("RGB", size, random.choice([(205, 190, 165), (180, 185, 190), (225, 225, 220)]))
    positions = [(40, 60), (500, 60), (40, 400), (500, 400)] if len(boxes) > 1 else [(240, 200)]
    for b, (x, y) in zip(boxes, positions):
        b = b.rotate(random.uniform(-7, 7), expand=True, fillcolor=bg.getpixel((0, 0)))
        if len(boxes) > 1: b = b.resize((int(b.width * 0.85), int(b.height * 0.85)))
        bg.paste(b, (x + random.randint(-15, 15), y + random.randint(-15, 15)))
    bg = bg.filter(ImageFilter.GaussianBlur(random.uniform(0.3, 1.1)))
    return ImageEnhance.Brightness(bg).enhance(random.uniform(0.8, 1.1))

def title_for(cat, attrs):
    tpl = CATS[cat][3].format(**attrs)
    parts = [p.strip() for p in tpl.split(",")]
    return [parts[0][0].upper() + parts[0][1:]] + [", ".join(parts[1:3])] + ([", ".join(parts[3:])] if len(parts) > 3 else [])

gt, comp_rows, idx = [], [], 0
# round-robin across categories so every product type appears in the tests
per_cat = {}
for (cat, a) in by_key: per_cat.setdefault(cat, []).append((cat, json.loads(a)))
for v in per_cat.values(): random.shuffle(v)
variant_pool = []
while any(per_cat.values()):
    for cat in list(per_cat):
        if per_cat[cat]: variant_pool.append(per_cat[cat].pop())

def acceptable(cat, attrs):
    return [r["sku"] for r in by_key[(cat, json.dumps(attrs))]]

# 15 boxes from catalog brands, 15 from other brands
for i, (cat, attrs) in enumerate(variant_pool[:30]):
    idx += 1
    rows = by_key[(cat, json.dumps(attrs))]
    if i < 15:
        r = random.choice(rows); brand, pack, code, source = r["brand"], r["pack_size"], r["mfr_code"], "catalog_brand"
        true_sku = r["sku"]
    else:
        brand = random.choice(OTHER_BRANDS); pack = rows[0]["pack_size"]
        code = f"{brand[:2].upper()}-{random.randint(10000, 99999)}"; source = "other_brand"; true_sku = ""
        comp_rows.append(dict(brand=brand, product_code=code, category=cat, attributes=json.dumps(attrs), pack_size=pack))
    img = photo([draw_box(brand, title_for(cat, attrs), pack, UNIT[cat], code)])
    fn = f"box_{idx:02d}.png"; img.save(IMG / fn)
    gt.append(dict(image=fn, kind="box", source=source,
                   items=json.dumps([dict(category=cat, attributes=attrs, brand_on_box=brand, exact_sku=true_sku,
                                          acceptable_skus=acceptable(cat, attrs), boxes_visible=1)])))

# 5 shelf photos with 3-4 different products each
for s in range(5):
    idx += 1
    picks = random.sample(variant_pool[30:], k=random.choice([3, 4])); boxes, items = [], []
    for cat, attrs in picks:
        rows = by_key[(cat, json.dumps(attrs))]
        if random.random() < 0.5:
            r = random.choice(rows); brand, code, exact = r["brand"], r["mfr_code"], r["sku"]
        else:
            brand = random.choice(OTHER_BRANDS); code = f"{brand[:2].upper()}-{random.randint(10000, 99999)}"; exact = ""
        boxes.append(draw_box(brand, title_for(cat, attrs), r["pack_size"] if exact else rows[0]["pack_size"], UNIT[cat], code))
        items.append(dict(category=cat, attributes=attrs, brand_on_box=brand, exact_sku=exact,
                          acceptable_skus=acceptable(cat, attrs), boxes_visible=1))
    fn = f"shelf_{s+1:02d}.png"; photo(boxes).save(IMG / fn)
    gt.append(dict(image=fn, kind="shelf", source="mixed", items=json.dumps(items)))

with open(DATA / "ground_truth.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(gt[0])); w.writeheader(); w.writerows(gt)
with open(DATA / "competitor_items.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(comp_rows[0])); w.writeheader(); w.writerows(comp_rows)
print(f"catalog: {len(catalog)} products | test images: {len(gt)} | in stock: {sum(r['in_stock'] for r in catalog)}")
