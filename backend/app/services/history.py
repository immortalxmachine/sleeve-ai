"""Prediction history repository (SQLite)."""
import json
import sqlite3
from pathlib import Path
from typing import Any

from app.core.db import connect
from app.core.errors import NotFoundError


def _row_to_dict(row: sqlite3.Row, low_threshold: float) -> dict[str, Any]:
    d = dict(row)
    d["predictions"] = json.loads(d["predictions"])
    d["image_url"] = f"/api/images/{d['image_file']}"
    d["low_confidence"] = d["confidence"] is None or d["confidence"] < low_threshold
    d["task"] = "classification"
    d.pop("image_file")
    return d


def insert(db_path: Path, record: dict[str, Any]) -> None:
    rec = dict(record)
    rec["predictions"] = json.dumps(rec["predictions"])
    cols = ", ".join(rec)
    placeholders = ", ".join(f":{k}" for k in rec)
    with connect(db_path) as conn:
        conn.execute(f"INSERT INTO predictions ({cols}) VALUES ({placeholders})", rec)


def get(db_path: Path, pred_id: str, low_threshold: float) -> dict[str, Any]:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM predictions WHERE id = ?", (pred_id,)).fetchone()
    if row is None:
        raise NotFoundError("Prediction not found.")
    return _row_to_dict(row, low_threshold)


def list_page(db_path: Path, limit: int, offset: int, cls: str | None,
              low_threshold: float) -> tuple[list[dict[str, Any]], int]:
    where, args = "", []
    if cls:
        where, args = "WHERE top_class = ?", [cls]
    with connect(db_path) as conn:
        total = conn.execute(f"SELECT COUNT(*) FROM predictions {where}", args).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM predictions {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            [*args, limit, offset],
        ).fetchall()
    return [_row_to_dict(r, low_threshold) for r in rows], total


def delete(db_path: Path, pred_id: str) -> str:
    with connect(db_path) as conn:
        row = conn.execute("SELECT image_file FROM predictions WHERE id = ?", (pred_id,)).fetchone()
        if row is None:
            raise NotFoundError("Prediction not found.")
        conn.execute("DELETE FROM predictions WHERE id = ?", (pred_id,))
    return row["image_file"]


def stats(db_path: Path, low_threshold: float) -> dict[str, Any]:
    with connect(db_path) as conn:
        total, avg = conn.execute(
            "SELECT COUNT(*), AVG(confidence) FROM predictions"
        ).fetchone()
        low = conn.execute(
            "SELECT COUNT(*) FROM predictions WHERE confidence IS NULL OR confidence < ?",
            (low_threshold,),
        ).fetchone()[0]
        by_class = conn.execute(
            "SELECT top_class, COUNT(*) AS n FROM predictions WHERE top_class IS NOT NULL "
            "GROUP BY top_class ORDER BY n DESC"
        ).fetchall()
    return {
        "total_predictions": total,
        "average_confidence": avg,
        "low_confidence_count": low,
        "by_class": [{"class_name": r[0], "count": r[1]} for r in by_class],
    }
