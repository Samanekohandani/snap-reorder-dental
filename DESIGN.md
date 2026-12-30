# Snap & Reorder: Design Document

**Status:** Approved v0.2  |  **Date:** December 29, 2026  |  **Author:** Samaneh Kohandani

A proof of concept for a dental supply distributor (built with Frontier Dental's business in mind). All brands, products, prices and data in this project are fictional.

---

## 1. Problem

Many dental clinics still count supplies by hand. When something runs low, a staff member has to note each product's name, size and code, then find each item one by one on the distributor's website. This takes time out of a busy clinic day.

It is harder still when the clinic's boxes come from another brand or another distributor: the distributor's website does not recognise competitor product codes, so staff must work out the equivalent product themselves.

Distributors that rely on barcode scanning need labels on every shelf, and a barcode from another supplier does not map to their catalog.

## 2. Goals

1. A clinic staff member can photograph an empty box or a supply shelf, or simply type what they need, and get a ready-to-review reorder list from the distributor's catalog in under a minute.
2. Boxes from other brands are matched to an equivalent product in the catalog, with a short explanation of why it matches.
3. Out-of-stock products come with an in-stock alternative.
4. Nothing is ordered without a person reviewing and confirming the list.
5. The distributor sees which competitor brands appear in clinics and which requested products the catalog does not carry.

### Non-goals

- Real ordering, payment or account login
- Connection to the distributor's real ERP or ordering system
- Clinical advice of any kind
- Exact counting of large numbers of items in a crowded photo

## 3. Users and flow

| User | Role |
|---|---|
| Clinic staff (office manager, dental assistant) | Takes the photo, reviews and confirms the list |
| Distributor sales team | Receives confirmed order requests |
| Distributor managers | Read the dashboard |

**Main flow**

1. Staff open the tool and take a photo of an empty box or a shelf, or type a request such as "blue nitrile gloves, size M".
2. The tool lists the products it sees, each matched to a catalog product with price, stock status and a suggested quantity.
3. Staff edit quantities, remove items or pick another option, then confirm.
4. The order request is saved and sent to the sales team through an n8n workflow.

## 4. Scope

**Must have**

- Photo input (upload or camera) for a single box or a shelf of up to about 4 products
- Text input ("describe what you need"), for new products with no box to photograph, using the same matcher
- Requests the catalog cannot fill are logged for the sales team and shown on the dashboard
- Product recognition from packaging (brand, product type, key attributes, pack size, product code)
- Catalog matching, including equivalents for other brands
- In-stock alternative for out-of-stock items
- Suggested reorder quantity, editable by the user
- Confidence handling: when unsure, the tool says so and offers options instead of guessing
- Review and confirm screen
- Manager dashboard
- Accuracy evaluation on a labelled test set
- Demo mode that runs on saved results, with no API key or cost

**Nice to have**

- n8n workflow: incoming photo, then reorder list, then notification to the sales team
- Offline mode with a local open-source model

## 5. Architecture

```
 Photo (box or shelf)  or  typed request
        │
        ▼
 ┌──────────────────────┐
 │ 1. Extractor         │  Claude (vision or text) → structured JSON per item:
 │                      │  brand, category, attributes, pack size, code, confidence
 └──────────┬───────────┘
            ▼
 ┌──────────────────────┐
 │ 2. Catalog Matcher   │  a) exact product-code lookup
 │                      │  b) filter catalog by category + key attributes
 │                      │  c) Claude picks the best candidate and explains why
 └──────────┬───────────┘     (it may only choose from the candidate list)
            ▼
 ┌──────────────────────┐
 │ 3. Reorder Planner   │  stock check, in-stock alternative, suggested quantity
 └──────────┬───────────┘
            ▼
 ┌──────────────────────┐
 │ 4. Review screen     │  human edits and confirms (Streamlit)
 └──────────┬───────────┘
            ▼
   Order request saved ──► n8n webhook ──► sales team notification
            │
            ▼
      Manager dashboard
```

## 6. Data

| File | Contents |
|---|---|
| `data/catalog.csv` | 118 fictional products in 10 categories: SKU, brand, manufacturer code, category, attributes, pack size, price (CAD), stock, in-stock alternative |
| `data/test_images/` | 35 rendered photos: 15 catalog-brand boxes, 15 other-brand boxes, 5 shelves |
| `data/ground_truth.csv` | For every test photo, the correct product(s) and every acceptable catalog match |
| `data/competitor_items.csv` | The other-brand products used in the tests |
| `scripts/build_data.py` | Rebuilds all of the above from a fixed random seed |

## 7. Key decisions

| Decision | Reason |
|---|---|
| Vision-language model (Claude) instead of classic OCR | OCR returns raw text; the task needs meaning (which text is the brand, the size, the pack count) across many packaging layouts without hand-written rules |
| Structured JSON output from every AI step | Makes results testable and lets the app validate them |
| Matching is constrained to catalog candidates | The model can only pick a SKU that exists, which prevents invented products |
| Code lookup and attribute filtering before the AI step | Cheaper, faster and more predictable; the AI is used only where judgement is needed |
| Human approval before any order | AI can misread a photo; a person stays accountable for every order |
| Claude Haiku by default, larger model optional | Low cost per photo; a larger model can be compared in the evaluation |
| Demo mode with cached results | Anyone can try the project without an API key, at no cost to the owner |

## 8. Security and privacy

- The API key is read from the `ANTHROPIC_API_KEY` environment variable and is never stored in code or committed (`.gitignore` covers `.env`).
- Only product photos are processed. The README and the app tell users not to photograph patient records or anything with patient information.
- Uploaded photos are processed in memory and not saved.
- All data in the repository is synthetic.
- For production use, the distributor would review data retention with its AI provider and its own privacy policies.

## 9. Evaluation

The evaluation script runs the full pipeline on the 35 test photos and compares results with `ground_truth.csv`.

| Metric | Definition |
|---|---|
| Item detection | Share of products in the photos that the tool found |
| Match accuracy | Share of found items whose top match is in the acceptable SKU list |
| Exact match (catalog brands) | Share of catalog-brand boxes matched to the exact SKU |
| Equivalent match (other brands) | Match accuracy on other-brand boxes only |
| Safe uncertainty | When the tool says it is unsure, how often it was actually wrong |
| Cost and speed | Average API cost and seconds per photo |

Results will be reported separately for single boxes and shelves. No target numbers are claimed until the evaluation has been run.

## 10. Risks and limitations

- **Rendered test photos are cleaner than real ones.** A few real phone photos will be added to the test set.
- **Crowded shelves.** Counting many identical boxes in one photo is unreliable, so shelf quantities are shown as estimates for the user to correct.
- **Empty shelf spaces** cannot be identified from the photo alone unless a shelf label is visible.
- **Scale.** The prototype catalog has 118 products. A real catalog of tens of thousands would need a search index (for example, embeddings) in step 2b.
- **Model errors.** The AI can misread text or attributes; confidence handling and human review reduce the impact.

## 11. Milestones

1. Synthetic data and test photos (done)
2. AI agents: extractor, matcher, planner
3. Accuracy evaluation
4. Streamlit app, dashboard and demo mode
5. n8n workflow
6. README, architecture diagram and one-page leadership summary
7. Publish on GitHub

## 12. Open questions for the distributor

- How do sales reps currently match a new clinic's existing products to the catalog?
- Which ordering system would confirmed requests connect to?
- Do clinics have account-specific pricing that the tool should show?
- Which product categories cause the most reorder effort for clinics?
