# Competitor Intelligence for Lahore Fast Food

A tool that helps a fast-food owner see what nearby rivals charge, promote and get complained about, so they know what to change. Built for the Olostep "Agents at Work" hackathon.

## Language

**Owner**:
The person who runs one to three independent fast-food outlets and uses the product to make decisions about their own business.
_Avoid_: User, customer, operations manager

**Business**:
The Owner's own brand, identified by its name or website.
_Avoid_: Client, account

**Service Area**:
A preset Lahore neighbourhood the Owner picks, plus a few neighbouring ones, in which Competitors are searched. It approximates a 5-7 km radius.
_Avoid_: Location, region, zone, radius

**Competitor**:
A fast-food outlet in the Service Area at a similar business level to the Business.
_Avoid_: Rival, supplier

**Competitor Set**:
The list of Competitors the product proposes for a Business. The Owner can add, remove or replace entries before analysis runs.
_Avoid_: Competitor list, watchlist

## Comparison

**Basket**:
The fixed set of about 8 canonical menu items (for example Medium Pepperoni Pizza, Zinger Burger, Fries) on which prices are compared across Businesses and Competitors.
_Avoid_: Menu, price list

**Basket Item**:
One canonical entry of the Basket, defined by item type and size. Menu items that fit no Basket Item are not price-compared.
_Avoid_: Product, SKU

**Deal**:
A promotional bundle or discount a restaurant advertises, with its price.
_Avoid_: Offer, promo

**Review Theme**:
A recurring complaint or praise found across a Competitor's reviews, with a count and original quotes as evidence.
_Avoid_: Sentiment, topic

## Output

**Run**:
One execution of the analysis for a Business and its Competitor Set at a point in time.
_Avoid_: Job, scan, report

**Snapshot**:
The data collected for one Business or Competitor during a Run (menu, prices, Deals, reviews, source links).
_Avoid_: Cache, scrape result

**Action Brief**:
The Run's headline output: 3 to 5 ranked Actions the Owner can take, each backed by evidence.
_Avoid_: Report, dashboard, insights

**Action**:
One recommendation in an Action Brief, with a title, a why, evidence links or quotes, a confidence label and an effort label. It carries no revenue estimate.
_Avoid_: Insight, recommendation

**Change Log**:
The section at the top of an Action Brief listing what differs from the previous Run's Snapshots.
_Avoid_: Diff, history
