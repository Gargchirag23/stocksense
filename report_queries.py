"""
report_queries.py - loads the 39 analysis queries from sql/06_queries.sql

So the web page shows EXACTLY the same SQL that is in the .sql file
(one source of truth - if you edit the file, the page changes too).

Each query in the file looks like:
    -- Q05. Products frequently bought together
    -- Question: Which pairs of products appear in the same order most often?
    -- Concept : SELF JOIN (so_item joined with itself)
    SELECT ...
    ... ;
"""
import os
import re

SQL_FILE = os.path.join(os.path.dirname(__file__), "sql", "06_queries.sql")
HEADER = re.compile(r"^-- (Q\d+)\.\s+(.*)$")     # matches "-- Q05. Title"

# The views are useful reports too - add them to the same dropdown.
VIEW_REPORTS = [
    {"id": "V1", "title": "View: v_current_stock", "question": "Current total stock and value of every product",
     "concept": "VIEW (JOIN + LEFT JOIN + GROUP BY)", "sql": "SELECT * FROM v_current_stock ORDER BY stock_value DESC;"},
    {"id": "V2", "title": "View: v_low_stock", "question": "Which products must be re-ordered now?",
     "concept": "VIEW built on another view + correlated subquery", "sql": "SELECT * FROM v_low_stock;"},
    {"id": "V3", "title": "View: v_monthly_sales", "question": "Revenue, cost and profit per month",
     "concept": "VIEW with GROUP BY on DATE_FORMAT", "sql": "SELECT * FROM v_monthly_sales ORDER BY sale_month;"},
    {"id": "V4", "title": "View: v_supplier_performance", "question": "On-time delivery % of each supplier",
     "concept": "VIEW with conditional aggregation", "sql": "SELECT * FROM v_supplier_performance ORDER BY on_time_pct;"},
    {"id": "V5", "title": "View: v_order_totals", "question": "Total of each sales order (derived, not stored)",
     "concept": "VIEW replacing a derived column", "sql": "SELECT * FROM v_order_totals ORDER BY so_id DESC LIMIT 50;"},
]


def load_queries():
    """Read 06_queries.sql and return a list of dicts: id, title, question, concept, sql."""
    queries = []
    current = None
    with open(SQL_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            match = HEADER.match(line)
            if match:                                     # start of a new query block
                current = {"id": match.group(1), "title": match.group(2),
                           "question": "", "concept": "", "sql_lines": []}
                queries.append(current)
                continue
            if current is None or current.get("done"):
                continue                                  # text between queries - ignore
            if not current["sql_lines"] and line.startswith("-- Question:"):
                current["question"] = line.split(":", 1)[1].strip()
            elif not current["sql_lines"] and line.startswith("-- Concept"):
                current["concept"] = line.split(":", 1)[1].strip()
            elif line.strip():
                current["sql_lines"].append(line)
                if line.strip().endswith(";"):            # a ';' ends the query
                    current["done"] = True
    for q in queries:
        q["sql"] = "\n".join(q.pop("sql_lines"))
        q.pop("done", None)
    return queries + VIEW_REPORTS
