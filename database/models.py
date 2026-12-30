import logging
from .schema import get_connection

logger = logging.getLogger(__name__)


def _safe_query(fetch_func):
    conn = None
    try:
        conn = get_connection()
        return fetch_func(conn)
    except Exception as e:
        logger.error("Database query failed: %s", e)
        if "comparison" in fetch_func.__name__ or "extraction" in fetch_func.__name__:
            return []
        return {} if "dict" in fetch_func.__name__ else []
    finally:
        if conn:
            conn.close()


def load_extraction_rules(slot=None):
    def _query(conn):
        if slot:
            rows = conn.execute(
                "SELECT * FROM extraction_rules WHERE is_active=1 AND slot=?",
                (slot,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM extraction_rules WHERE is_active=1"
            ).fetchall()
        return [dict(r) for r in rows]
    return _safe_query(_query)


def load_comparison_rules():
    def _query(conn):
        rows = conn.execute(
            "SELECT * FROM comparison_rules WHERE is_active=1"
        ).fetchall()
        return [dict(r) for r in rows]
    return _safe_query(_query)


def load_unit_dict():
    def _query(conn):
        rows = conn.execute("SELECT raw_unit, clean_unit FROM unit_dict").fetchall()
        return {r["raw_unit"]: r["clean_unit"] for r in rows}
    return _safe_query(_query)


def load_synonym_dict():
    def _query(conn):
        rows = conn.execute("SELECT raw_text, normalized FROM synonym_dict").fetchall()
        return {r["raw_text"]: r["normalized"] for r in rows}
    return _safe_query(_query)


def load_rejection_tags():
    def _query(conn):
        rows = conn.execute("SELECT tag FROM rejection_tags").fetchall()
        return [r["tag"] for r in rows]
    return _safe_query(_query)
