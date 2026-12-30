# Snap & Reorder: one-page summary

**For:** sales, e-commerce and operations leaders at a dental supply distributor
**Status:** working prototype on synthetic data

## The idea in one sentence

A clinic takes a photo of an empty box or a supply shelf, or types what it needs, and receives a ready-to-approve reorder list built from our catalog, including our equivalents for products bought from other suppliers.

## Why it matters

- **Easier reordering means more orders through our channel.** Staff do not need to search product by product or know our product codes.
- **Competitor products become our orders.** When a clinic photographs another brand's box, the tool suggests our equivalent. Today that sale usually needs a sales rep to compare products by hand.
- **New sales insight.** The dashboard shows which competitor brands clinics are using and which requests our catalog could not fill. Sales can follow up, and purchasing can see gaps in the range.

## What the prototype does today

- Reads photos of single boxes and full shelves, and typed requests
- Matches each item to a catalog product, checks stock, and suggests an in-stock alternative when needed
- Shows the clinic a priced list to edit and approve; nothing is ordered without a person's approval
- Sends each approved request to the sales team by email and logs it in a spreadsheet (n8n)

## What was measured

| | Result | Note |
|---|---|---|
| Accuracy | 48 of 48 products matched correctly | 35 computer-generated photos with clean labels |
| Speed | 1.8 seconds per photo on average | |
| Cost | about $0.014 for all 35 photos | Claude Haiku model |

These results come from clean test photos. They show the system works end to end, not how it will perform on real stock-room photos. That is the first thing a pilot should measure.

## Risks and how the design handles them

| Risk | How it is handled |
|---|---|
| Wrong product suggested | The AI can only choose from real catalog products; uncertain lines are flagged; a person approves every order |
| Blurry or partial photos | The app warns the user and marks lines for checking |
| Patient information in a photo | The model is told to ignore anything that is not a supply product |
| Cost growth | Cost per photo is a fraction of a cent; the model can be changed with one setting |

## Suggested pilot

1. Connect the prototype to the real catalog and stock data (read-only).
2. Collect 100–200 real photos from 5–10 friendly clinics.
3. Measure accuracy on real photos, time saved per reorder, and how often clinics accept the suggested equivalent.
4. Decide on a wider rollout based on those numbers.

## Questions for the business

- Which product categories cause the most reorder friction today?
- Should the tool place orders directly, or create a cart or a quote for a rep to confirm?
- Which channel should receive requests: email, CRM, or the e-commerce order system?
