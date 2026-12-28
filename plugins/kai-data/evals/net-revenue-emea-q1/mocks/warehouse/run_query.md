---
expect:
  sql: /select/i
---

{"sql_executed": "(query as sent, LIMIT added)", "columns": ["gross_sales", "refunds", "net_revenue"], "rows": [[4503170.75, 194175.63, 4308995.12]], "row_count": 1, "truncated": false, "elapsed_ms": 41.7}
