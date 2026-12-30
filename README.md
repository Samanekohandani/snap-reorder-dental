# Snap & Reorder

Reordering dental supplies from a photo. A clinic takes a picture of an empty box or a shelf, or types what it needs, and gets a priced reorder list built from the distributor's catalog. Nothing is sent until someone at the clinic approves it.

Live demo: [snap-reorder-dental.streamlit.app](https://snap-reorder-dental.streamlit.app). It runs in demo mode, so it replays results I recorded earlier for the sample photos and needs no API key or sign-in.

I built this as a portfolio project with a B2B dental supply distributor in mind. Every product, brand, price and photo in the repo is synthetic.

![Clinic view: one shelf photo becomes a priced reorder list](docs/images/clinic_reorder.jpg)

## Why I built it

Reordering usually means reading the label on a box and searching the distributor's site one product at a time. That gets slow in two cases. If the clinic bought the item from another supplier, someone has to compare size, material, shade and pack size to find the distributor's equivalent. And if the clinic needs something new, there is no box to copy from, only a description like "medium nitrile gloves, powder-free".

I wanted to see how far a vision model could take that work, while keeping the final decision with a person.

## How it works

1. The clinic uploads a photo of one box or a whole shelf, or types a request.
2. Claude reads the photo or text and returns each product as structured data: brand, category, attributes, pack size and any code printed on the box.
3. Each item is matched to a real catalog product. Items from other brands are matched to the distributor's equivalent.
4. If a product is out of stock, the app suggests an in-stock alternative and a starting quantity.
5. Staff review the list, change quantities or remove lines, and approve.
6. An n8n workflow emails the sales team and adds the order to Google Sheets.
7. A sales dashboard shows which competitor brands clinics are photographing and which requests the catalog could not fill.

```mermaid
flowchart LR
    A[Clinic: photo or typed request] --> B[1. Extractor<br/>Claude vision / text<br/>structured JSON]
    B --> C{2. Catalog matcher}
    C -->|code printed on box| D[Exact SKU]
    C -->|attributes agree| E[Equivalent SKU]
    C -->|unclear| F[Claude picks from<br/>top candidates only]
    D & E & F --> G[3. Reorder planner<br/>stock check, alternatives, quantity]
    G --> H[Review screen<br/>human approves]
    H --> I[n8n webhook]
    I --> J[Email to sales team]
    I --> K[Google Sheets log]
    H --> L[Sales dashboard]
```

### Design choices

The main thing I wanted to avoid was the model suggesting a product that doesn't exist. So the matcher tries the cheap, reliable checks first: the code printed on the box, then the product attributes. Claude only gets involved when several catalog products are still possible, and even then it has to choose one SKU from that short list or say none of them fit.

Every call to the model uses tool use with a JSON schema. The allowed categories and attribute values are read from the catalog, so the model can't drift into its own naming.

Lines the system is unsure about are marked "Please check", and each match shows a short reason in plain language, so staff can see why a product was suggested.

Typed requests are often vague. If someone leaves out a detail, like glove colour, the app picks the best in-stock product that fits what they did say and tells them which detail was missing.

## Results

I tested it on 35 synthetic photos (30 single boxes and 5 shelves) with 48 products in total, using `claude-haiku-5-5`.

| Metric | Result |
|---|---|
| Products detected | 48 / 48 |
| Correct catalog match | 48 / 48 |
| Exact match, distributor's own brands | 100% |
| Equivalent match, other brands | 100% |
| Average time per photo | 1.8 s |
| Total cost for all 35 photos | about $0.014 USD |

These numbers need context. A script generated the test photos, so the labels are clean and easy to read. The score shows the pipeline works from end to end, but real phone photos have glare, odd angles, boxes hidden behind other boxes and crushed packaging, and I'd expect lower accuracy on them. On this clean set the last matching step (Claude choosing between candidates) was never needed: 24 items matched by printed code and 24 by attributes. Testing on real photos is the next thing I'd do.

Per-item results are in [`data/eval_results.csv`](data/eval_results.csv) and the summary is in [`data/eval_summary.json`](data/eval_summary.json).

## After approval

When the clinic approves a request, the app posts it to an n8n webhook. The workflow formats the order, emails it to the sales team and appends a row to a Google Sheet. If some items couldn't be matched, the email flags them for follow-up.

![n8n workflow](docs/images/n8n_workflow.png)

![Order logged in Google Sheets](docs/images/google_sheets_log.png)

The public demo isn't connected to n8n, so approving an order there won't send an email or write to the sheet.

## Sales dashboard

The dashboard is meant for the distributor's sales team. When clinics photograph boxes from other brands, it usually means they're buying those items elsewhere, which is useful for sales to know. The dashboard also lists requests the catalog couldn't fill.

![Sales dashboard](docs/images/sales_dashboard.jpg)

In the demo you can switch between the clinic view and the sales view with "View as" in the sidebar. In a real deployment the two would have separate sign-ins and clinics wouldn't see the dashboard at all.

## Running it locally

You'll need Python 3.10 or newer.

```bash
git clone https://github.com/Samanekohandani/snap-reorder-dental.git
cd snap-reorder-dental
pip install -r requirements.txt
streamlit run app.py
```

Without an API key the app starts in demo mode and replays the recorded results for the 35 sample photos. Pick a photo and click *Find products*.

To use your own photos, the camera or typed requests, create an API key at [platform.claude.com](https://platform.claude.com) and set it before starting the app:

```powershell
# Windows PowerShell
$env:ANTHROPIC_API_KEY = Read-Host "Paste key"
python -m streamlit run app.py
```
```bash
# macOS / Linux
export ANTHROPIC_API_KEY="sk-ant-..."
streamlit run app.py
```

To re-run the evaluation with a key set: `python scripts/evaluate.py`

For order notifications, import [`n8n/snap_reorder_workflow.json`](n8n/snap_reorder_workflow.json) into n8n, connect your own Gmail and Google Sheets accounts, publish the workflow and set `N8N_WEBHOOK_URL` to its production URL. Without it, approved orders are only saved locally.

| Variable | What it does | If not set |
|---|---|---|
| `ANTHROPIC_API_KEY` | Turns on live mode | Demo mode |
| `CLAUDE_MODEL` | Model used for every call | `claude-haiku-5-5` |
| `N8N_WEBHOOK_URL` | Where approved orders are sent | Saved locally |

## Project structure

```
app.py                     Streamlit app (clinic view and sales dashboard)
src/extractor.py           Reads a photo or text into a product list
src/matcher.py             Matches each product to a catalog SKU
src/planner.py             Stock check, alternatives and quantities
src/catalog.py             Loads the catalog and finds candidates
src/pipeline.py            Runs the steps; demo mode replays saved results
scripts/build_data.py      Generates the synthetic catalog and test photos
scripts/evaluate.py        Measures accuracy, speed and cost
n8n/                       n8n workflow for email and Google Sheets
data/                      Catalog, test photos, ground truth, saved results
DESIGN.md                  Design notes
docs/leadership_summary.md One-page summary for non-technical readers
```

## Privacy

The API key comes from an environment variable and is never stored in the code. The model is told to ignore anything that isn't a supply product and not to transcribe patient information. The repo only contains synthetic data, and approved orders are saved to `data/orders/`, which git ignores.

## What I'd do next

### Make the current version more reliable

- Test on real photos from a clinic stock room and report clean and difficult photos separately.
- Improve quantities. Shelf counts are rough, so the app starts from a typical pack count and staff adjust it.
- Add sign-in so each clinic only sees its own orders and only staff see the dashboard.

### Connect it to the rest of the business

- Send approved orders straight into the distributor's online store or CRM instead of by email.
- Create a draft invoice in accounting software such as QuickBooks or Xero after each approved order, using n8n.
- Connect to a real catalog and stock API instead of a CSV file.

### Sales reporting

- Extend the dashboard with weekly and monthly sales, top products, orders per clinic, and how often clinics accept a suggested equivalent.
- Email a weekly summary to the sales manager with n8n.
- Suggest the next order date for each clinic from its order history.

Samaneh Kohandani
