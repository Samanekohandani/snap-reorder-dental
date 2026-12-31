"""Snap & Reorder: Streamlit app.

Run:  streamlit run app.py
Without ANTHROPIC_API_KEY the app runs in demo mode on the sample photos (no cost).
"""
import json, os, uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from src.config import DATA, ORDERS_DIR, demo_mode, MODEL
from src.pipeline import process_photo, process_text

st.set_page_config(page_title="Snap & Reorder", page_icon="🦷", layout="wide")
ORDERS_DIR.mkdir(parents=True, exist_ok=True)
LOG = ORDERS_DIR / "requests.jsonl"
SAMPLES = sorted((DATA / "test_images").glob("*.png"))
DOCS_IMG = Path(__file__).resolve().parent / "docs" / "images"

STATUS_LABEL = {
    "ok": "✅ Ready",
    "needs_review": "⚠️ Please check",
    "out_of_stock_alternative": "🔁 Out of stock, alternative suggested",
    "out_of_stock": "❌ Out of stock",
    "not_in_catalog": "➖ Not in catalog",
}


def log_event(kind: str, payload: dict):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": datetime.now().isoformat(timespec="seconds"), "kind": kind, **payload}) + "\n")


def read_log() -> pd.DataFrame:
    if not LOG.exists():
        return pd.DataFrame()
    return pd.DataFrame([json.loads(l) for l in LOG.read_text(encoding="utf-8").splitlines() if l.strip()])


def send_to_n8n(order: dict) -> str:
    url = os.getenv("N8N_WEBHOOK_URL")
    if not url:
        if demo_mode():
            return ("Saved in this demo. In the live version this order goes to n8n, which emails the sales team "
                    "and adds a row to Google Sheets (see 'About this project' above).")
        return "Saved locally (set N8N_WEBHOOK_URL to notify the sales team)."
    import urllib.request
    req = urllib.request.Request(url, data=json.dumps(order).encode(), headers={"Content-Type": "application/json", "User-Agent": "snap-reorder/1.0"})
    try:
        urllib.request.urlopen(req, timeout=10)
        return "Saved and sent to the sales team."
    except Exception as e:  # keep the order even if the webhook is down
        return f"Saved locally; webhook failed ({e.__class__.__name__})."


def lines_to_table(result: dict) -> pd.DataFrame:
    rows = []
    for i, l in enumerate(result["lines"]):
        seen, m = l["seen"], l["match"]
        order_p = l["alternative"] or l["product"]
        seen_txt = " ".join(x for x in [seen.get("brand", ""), seen.get("category", "").replace("_", " ")] if x)
        rows.append({
            "Include": l["status"] not in ("not_in_catalog", "out_of_stock"),
            "Seen / requested": seen_txt or "?",
            "Order": f"{order_p['name']} ({order_p['pack_size']} {order_p['unit']})" if order_p else "-",
            "SKU": order_p["sku"] if order_p else "",
            "Qty (boxes)": l["quantity"],
            "Price CAD": float(order_p["price_cad"]) if order_p else 0.0,
            "Status": STATUS_LABEL.get(l["status"], l["status"]),
            "Why": m.get("reason", ""),
            "_i": i,
        })
    return pd.DataFrame(rows)


# ---------------- sidebar ----------------
with st.sidebar:
    st.title("🦷 Snap & Reorder")
    st.caption("Photo or text → matched catalog products → reorder request")
    if demo_mode():
        st.info("**Demo mode**: no API key found. Pick a sample photo; results were recorded earlier with Claude.")
    else:
        st.success(f"Live mode · model `{MODEL}`")
    role = st.radio("View as", ["Clinic", "Distributor – Sales team"],
                    help="Demo only. In a real deployment each side signs in separately, "
                         "and clinics never see the sales dashboard.")
    clinic = st.text_input("Clinic name", "Demo Dental Clinic") if role == "Clinic" else None
    st.divider()
    st.caption("All products and photos in this demo are synthetic.")


# ---------------- about this project ----------------
REPO = "https://github.com/Samanekohandani/snap-reorder-dental"
with st.expander("ℹ️ About this project: how it works", expanded=demo_mode()):
    st.markdown(f"""
**Snap & Reorder** helps a dental clinic reorder supplies from its distributor.
Staff photograph an empty box or a shelf, or type what they need, and get a priced reorder list
built from the distributor's catalog.

1. **Read**: Claude (vision-language model) lists each product in the photo: brand, type, size, pack, printed code.
2. **Match**: each item is matched to a real catalog product, by printed code first, then by attributes.
   Other brands are mapped to the distributor's equivalent. Claude can only pick products that exist in the catalog.
3. **Plan**: out-of-stock items get an in-stock alternative, and quantities are suggested.
4. **Approve**: staff edit the list and approve. Nothing is ordered without a person's approval.
5. **Notify**: in the live version, an **n8n** workflow emails the sales team and adds the order to **Google Sheets**.
6. **Insight**: a sales dashboard (switch *View as* in the sidebar) shows competitor brands seen in clinics.

**This demo** replays results recorded earlier with Claude for 35 sample photos, so it needs no API key and costs nothing.
Email and Google Sheets are not connected here; the screenshots below show them working in the live version.
All products, brands and photos are synthetic. Code, test results and design notes: [GitHub]({REPO})
""")
    c1, c2 = st.columns([1, 1.4])
    c1.image(str(DOCS_IMG / "n8n_workflow.png"), caption="n8n workflow that runs after approval")
    c2.image(str(DOCS_IMG / "google_sheets_log.png"), caption="Each approved order is logged in Google Sheets")

# ---------------- clinic view: reorder ----------------
if role == "Clinic":
    st.header("📸 New reorder")
    mode = st.radio("How do you want to reorder?", ["Photo", "Type a request"], horizontal=True)
    result, source = None, None

    if mode == "Photo":
        if demo_mode():
            name = st.selectbox("Sample photo", [p.name for p in SAMPLES])
            img = DATA / "test_images" / name
            c1, c2 = st.columns([1, 2])
            c1.image(str(img), width="stretch")
            if c2.button("Find products", type="primary"):
                st.session_state.result = process_photo(img.read_bytes(), name=name)
                st.session_state.source = name
        else:
            up = st.file_uploader("Upload a photo of a box or shelf", type=["png", "jpg", "jpeg", "webp"])
            cam = st.camera_input("…or take a photo") if st.toggle("Use camera") else None
            f = cam or up
            if f:
                c1, c2 = st.columns([1, 2])
                c1.image(f, width="stretch")
                if c2.button("Find products", type="primary"):
                    with st.spinner("Reading the photo…"):
                        st.session_state.result = process_photo(f.getvalue(), media_type=f.type or "image/png")
                    st.session_state.source = f.name
    else:
        txt = st.text_area("What do you need?",
                           placeholder="e.g. 3 boxes of nitrile gloves size medium, powder free, and some A2 composite")
        if st.button("Find products", type="primary"):
            if not txt.strip():
                st.warning("Please type what you need first.")
                st.stop()
            with st.spinner("Matching…"):
                st.session_state.result = process_text(txt)
            st.session_state.source = "text: " + txt[:80]

    result = st.session_state.get("result")
    if result:
        if result.get("error"):
            st.warning(result["error"])
        elif not result["lines"]:
            st.warning("No supply products found. Try a clearer photo or describe the item.")
        else:
            if result.get("image_quality") == "blurry":
                st.warning("The photo looks blurry; please check each line.")
            meta = []
            if result.get("demo"):
                meta.append("recorded result (demo mode, no API call)")
            elif result.get("seconds") is not None:
                meta.append(f"{result['seconds']} s")
            st.caption(" · ".join(meta))

            table = lines_to_table(result)
            edited = st.data_editor(
                table.drop(columns=["_i"]), hide_index=True, width="stretch",
                disabled=["Seen / requested", "Order", "SKU", "Price CAD", "Status", "Why"],
                column_config={"Qty (boxes)": st.column_config.NumberColumn(min_value=0, step=1),
                               "Price CAD": st.column_config.NumberColumn(format="$%.2f"),
                               "Why": st.column_config.TextColumn(width="large")},
                key=f"editor_{st.session_state.get('source')}",
            )
            chosen = edited[edited["Include"] & (edited["Qty (boxes)"] > 0) & (edited["SKU"] != "")]
            total = float((chosen["Qty (boxes)"] * chosen["Price CAD"]).sum())
            st.metric("Order total (CAD, before tax)", f"${total:,.2f}")

            # unmatched lines go to the sales team either way
            unmatched = [l for l in result["lines"] if l["status"] in ("not_in_catalog", "needs_review") and not l["product"]]

            if st.button("✅ Approve and send request", type="primary", disabled=chosen.empty):
                order = {"order_id": uuid.uuid4().hex[:8], "clinic": clinic, "source": st.session_state.get("source"),
                         "lines": chosen[["SKU", "Order", "Qty (boxes)", "Price CAD"]].to_dict("records"),
                         "total_cad": round(total, 2),
                         "unmatched": [{"seen": l["seen"], "reason": l["match"].get("reason")} for l in unmatched]}
                msg = send_to_n8n(order)
                log_event("order", order)
                for l in result["lines"]:
                    b = (l["seen"].get("brand") or "").strip()
                    if b:
                        log_event("brand_seen", {"brand": b, "category": l["seen"].get("category"),
                                                 "ours": bool(l["product"]) and l["product"]["brand"].lower() == b.lower()})
                for u in order["unmatched"]:
                    log_event("unmatched", {"clinic": clinic, **u})
                st.success(f"Order {order['order_id']}: {msg}")
                st.session_state.pop("result", None)

# ---------------- distributor view: sales dashboard ----------------
else:
    st.header("📊 Sales dashboard")
    st.caption("Internal view for the distributor's sales and purchasing teams.")
    log = read_log()
    if log.empty:
        st.info("No requests yet. Switch to the Clinic view and approve an order to see data here.")
    else:
        orders = log[log.kind == "order"]
        c1, c2, c3 = st.columns(3)
        c1.metric("Requests approved", len(orders))
        c2.metric("Total value (CAD)", f"${orders['total_cad'].sum():,.2f}")
        c3.metric("Items we could not fill", int((log.kind == "unmatched").sum()))

        brands = log[log.kind == "brand_seen"]
        if not brands.empty:
            st.subheader("Brands clinics photographed")
            st.caption("Other brands are a sign of purchases made elsewhere: a conversion opportunity for sales.")
            b = brands.assign(owner=brands["ours"].map({True: "Our catalog brand", False: "Other brand"})) \
                      .groupby(["brand", "owner"]).size().reset_index(name="times").sort_values("times", ascending=False)
            import altair as alt
            chart = (alt.Chart(b).mark_bar()
                     .encode(y=alt.Y("brand:N", sort="-x", title=None),
                             x=alt.X("times:Q", title="Times photographed", axis=alt.Axis(tickMinStep=1, format="d")),
                             color=alt.Color("owner:N", title=None,
                                             scale=alt.Scale(domain=["Other brand", "Our catalog brand"],
                                                             range=["#D9822B", "#4C78A8"]),
                                             legend=alt.Legend(orient="top")),
                             tooltip=["brand", "owner", "times"])
                     .properties(height=max(120, 32 * b["brand"].nunique())))
            st.altair_chart(chart, width="stretch")  # static: no zoom or pan with the mouse

        un = log[log.kind == "unmatched"]
        if not un.empty:
            st.subheader("Requests the catalog could not fill")
            st.dataframe(pd.DataFrame({
                "time": un["time"], "clinic": un["clinic"],
                "item": un["seen"].apply(lambda s: f"{s.get('brand', '')} {s.get('category', '')} {s.get('attributes', '')}"),
                "reason": un["reason"]}), hide_index=True, width="stretch")

        st.subheader("Recent requests")
        st.dataframe(orders[["time", "order_id", "clinic", "source", "total_cad"]].iloc[::-1],
                     hide_index=True, width="stretch")
