{
 "tables": [
  {
   "name": "dim_date",
   "description": "Calendar and fiscal calendar, one row per day. Fiscal year starts 1 October and is named by the year it ends (FY2026 = Oct 2025 to Sep 2026).",
   "rows": 1461
  },
  {
   "name": "dim_region",
   "description": "Sales regions and their regional heads.",
   "rows": 3
  },
  {
   "name": "dim_store",
   "description": "Stores: physical stores (flagship or mall) and one online store per region.",
   "rows": 27
  },
  {
   "name": "dim_product",
   "description": "Product catalog: devices, accessories and CarePlus service plans, with list price and unit cost.",
   "rows": 33
  },
  {
   "name": "dim_customer",
   "description": "Customers with segment, location and loyalty tier.",
   "rows": 20000
  },
  {
   "name": "fact_sales",
   "description": "Sales order lines: one row per product line in an order, with quantity, discount, revenue and cost.",
   "rows": 141256
  },
  {
   "name": "fact_returns",
   "description": "Returned order lines with reason, refund and restocking fee.",
   "rows": 6262
  },
  {
   "name": "fact_shipments",
   "description": "Deliveries of online orders: carrier, ship date and delivery date.",
   "rows": 40075
  },
  {
   "name": "fact_support_tickets",
   "description": "Customer support tickets about purchased products, with priority, resolution date and CSAT rating.",
   "rows": 12509
  }
 ]
}
