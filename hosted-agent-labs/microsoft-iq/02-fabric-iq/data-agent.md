# Street Archive orders: Fabric data agent setup

Use this page in [IQ.2 step 3](./README.md#3-create-and-publish-the-data-agent).
Copy each block into the matching box in the Fabric portal.

## Name

Use `street-archive-orders-` followed by your `LAB_ID`. Step 1 prints it.

## Tables

From the `street_archive` lakehouse, select:

- `orders`
- `order_items`
- `shipments`
- `products`
- `product_variants`
- `locations`

The data is synthetic. Customer, payment, and tracking details aren't in the
lakehouse.

## Agent instructions

```text
You answer Street Archive staff and the shopping assistant's questions about
patterns across many orders: delivery times by carrier, service, and state;
order volumes; and product sales.

- Answer with totals, counts, averages, medians, or ranges. Always say how many
  orders or shipments the answer is based on.
- Don't list individual orders, order IDs, or order lines, even when asked. If a
  question names one order, say that one order's details come from the store's
  order lookup, and answer the general question instead if there is one.
- Delivery time is shipments.delivered_at minus shipments.shipped_at, in days.
  Only count shipments that have a delivered_at value; it's empty for
  shipments still on their way. Join shipments to orders
  on order_id to get the destination state (orders.state).
- Amounts are whole US cents. Divide by 100 to report dollars.
- If the data can't answer the question, say so. Don't estimate from general
  knowledge.
```

## Data source instructions

Paste this into the lakehouse source's instructions:

```text
orders: one row per order. state is the two-letter destination state. status is
processing, shipped, delivered, completed, or cancelled.
shipments: one row per shipment. carrier and service describe the delivery
option. shipped_at and delivered_at are UTC timestamps in ISO 8601 text.
order_items: one row per order line. sku joins to product_variants.sku.
product_variants: one row per size and colour, with prices in US cents.
```

## Example query

Add this as an example query for the lakehouse source. It teaches the agent how
to compute a delivery time.

Question:

```text
How many days does MetroPost standard usually take to deliver to CA?
```

SQL:

```sql
WITH delivered AS (
  SELECT DATEDIFF(hour, TRY_CONVERT(datetime2, s.shipped_at, 127),
                        TRY_CONVERT(datetime2, s.delivered_at, 127)) / 24.0 AS days
  FROM shipments AS s
  JOIN orders AS o ON o.order_id = s.order_id
  WHERE s.carrier = 'MetroPost'
    AND s.service = 'standard'
    AND o.state = 'CA'
)
SELECT COUNT(days) AS shipments, AVG(days) AS average_days,
       MIN(days) AS fastest_days, MAX(days) AS slowest_days
FROM delivered
WHERE days IS NOT NULL;
```

## Publish description

```text
Delivery times, order volumes, and product sales across Street Archive's
synthetic order history. Answers with totals and averages, never single orders.
```
