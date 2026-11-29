"""
db.py - the ONLY place that talks to MySQL.

Three small helpers, all using raw SQL (no ORM):
    query(sql, params)          -> list of rows (each row is a dict)
    query_one(sql, params)      -> one row (dict) or None
    execute(sql, params)        -> runs INSERT/UPDATE/DELETE, commits, returns last insert id
    call_procedure(name, args)  -> runs a stored procedure, returns its OUT values

Parameterized queries: we NEVER build SQL with string concatenation.
We write %s placeholders and pass the values separately, e.g.
    query("SELECT * FROM product WHERE product_id = %s", (5,))
The connector escapes the values, which prevents SQL injection.
"""
import os

import mysql.connector
from dotenv import load_dotenv

load_dotenv()   # reads the .env file into environment variables


def get_connection():
    """Open a new connection using the settings from .env"""
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "stocksense"),
    )


def query(sql, params=None):
    """Run a SELECT and return all rows as a list of dictionaries."""
    conn = get_connection()
    try:
        cur = conn.cursor(dictionary=True)    # dictionary=True -> row["column_name"]
        cur.execute(sql, params or ())
        return cur.fetchall()
    finally:
        conn.close()                          # always close, even if an error happened


def query_one(sql, params=None):
    """Run a SELECT and return only the first row (or None)."""
    rows = query(sql, params)
    return rows[0] if rows else None


def query_with_columns(sql):
    """Used by the Reports page: returns (column_names, rows-as-tuples)."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql)
        rows = cur.fetchall()
        columns = [d[0] for d in cur.description]
        return columns, rows
    finally:
        conn.close()


def execute(sql, params=None):
    """Run INSERT / UPDATE / DELETE, COMMIT, and return the new auto-increment id."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql, params or ())
        conn.commit()
        return cur.lastrowid
    except Exception:
        conn.rollback()                       # undo on error
        raise                                 # let the caller show the error
    finally:
        conn.close()


def call_procedure(name, args):
    """CALL a stored procedure. Returns the argument list with OUT params filled in."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        result = cur.callproc(name, args)     # e.g. callproc("place_sales_order", (1, 1, '[...]', 0))
        conn.commit()
        return result
    finally:
        conn.close()
