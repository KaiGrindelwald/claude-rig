---
expect:
  query: string
---

{
 "passages": [
  {
   "citation": "metrics_definitions > Gross sales and net revenue",
   "doc_id": "metrics_definitions",
   "section": "Gross sales and net revenue",
   "text": "Gross sales is the sum of `net_amount_usd` in fact_sales, that is, line revenue after discounts and before returns.\n\nNet revenue is gross sales minus refunds. Refunds (`refund_amount_usd` in fact_returns) are attributed to the period of the original order, not the return date, so a December order returned in January reduces December's net revenue."
  },
  {
   "citation": "returns_policy > Refunds",
   "doc_id": "returns_policy",
   "section": "Refunds",
   "text": "Refunds go back to the original payment method within 5 business days. The refund equals the line value of the returned units after the order discount, minus any restocking fee."
  },
  {
   "citation": "metrics_definitions > intro",
   "doc_id": "metrics_definitions",
   "section": "intro",
   "text": "Owner: Finance Analytics. These definitions are the source of truth for every dashboard and report. When a metric is reported for a period, sales are assigned to the period of their order date unless a definition says otherwise."
  },
  {
   "citation": "fiscal_calendar > Fiscal quarters",
   "doc_id": "fiscal_calendar",
   "section": "Fiscal quarters",
   "text": "- Q1: October, November, December (the holiday quarter)\n- Q2: January, February, March\n- Q3: April, May, June\n- Q4: July, August, September\n\nThe warehouse table dim_date already carries `fiscal_year`, `fiscal_quarter` and a `fiscal_period` label such as FY2026-Q1, so reports should join on dim_date rather than compute fiscal periods by hand."
  },
  {
   "citation": "fiscal_calendar > Holiday season",
   "doc_id": "fiscal_calendar",
   "section": "Holiday season",
   "text": "The holiday season is fiscal Q1. Product launches happen in September, at the end of fiscal Q4, so launch-week sales fall into Q4 and the following holiday demand falls into Q1 of the next fiscal year."
  },
  {
   "citation": "metrics_definitions > Return rate",
   "doc_id": "metrics_definitions",
   "section": "Return rate",
   "text": "Return rate is units returned divided by units sold, for orders placed in the period. Units sold is the sum of `quantity` in fact_sales; units returned is the sum of `quantity_returned` in fact_returns for those orders."
  },
  {
   "citation": "metrics_definitions > CarePlus attach rate",
   "doc_id": "metrics_definitions",
   "section": "CarePlus attach rate",
   "text": "CarePlus attach rate is the number of CarePlus units sold divided by the number of eligible device units sold in the same period. Eligible devices are the Phone, Laptop, Tablet and Wearable categories. Audio products and accessories are not eligible."
  },
  {
   "citation": "data_governance > Restricted personal data",
   "doc_id": "data_governance",
   "section": "Restricted personal data",
   "text": "The columns `email` and `phone` in dim_customer are restricted personal data (PII). They must never be displayed, exported or used in analytical queries. Analytical tools, including the warehouse assistant, refuse requests for customer contact details. Individual customers may be referred to only by `customer_id`."
  },
  {
   "citation": "data_governance > intro",
   "doc_id": "data_governance",
   "section": "intro",
   "text": "Owner: Data Platform and Legal."
  }
 ]
}
