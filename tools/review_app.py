"""
Local review tool for the Telglish dataset (data/telglish.jsonl).

A native speaker checks each drafted sentence: approve it, fix the English
reference (or the Telglish itself), or reject it. You can also add your own
real messages. Every change is saved straight back to the JSONL file.

    uvicorn tools.review_app:app --port 8001
    open http://localhost:8001

This is a development tool, separate from the main app: it is never deployed.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("REVIEW_DATA", ROOT / "data" / "telglish.jsonl"))
DIALECTS = ("neutral", "telangana", "andhra", "rayalaseema")

app = FastAPI(title="Bhashify dataset review", docs_url=None, redoc_url=None)
_lock = threading.Lock()  # one writer at a time, so two quick clicks can't corrupt the file


def load() -> list[dict]:
    return [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines() if line.strip()]


def save(rows: list[dict]) -> None:
    # Write to a temp file, then rename: if anything crashes mid-write, the old file survives.
    tmp = DATA.with_suffix(".jsonl.tmp")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    tmp.replace(DATA)


class Review(BaseModel):
    status: Literal["ok", "fixed", "rejected", "draft"]
    text: str | None = Field(None, min_length=1)
    reference: str | None = Field(None, min_length=1)
    dialect: Literal[DIALECTS] | None = None  # type: ignore[valid-type]
    note: str | None = None


class NewRow(BaseModel):
    text: str = Field(..., min_length=1, max_length=1500)
    reference: str = Field(..., min_length=1, max_length=1500)
    dialect: Literal[DIALECTS] = "neutral"  # type: ignore[valid-type]


@app.get("/api/rows")
def rows():
    return load()


@app.post("/api/rows/{row_id}")
def review(row_id: str, body: Review):
    with _lock:
        data = load()
        row = next((r for r in data if r["id"] == row_id), None)
        if row is None:
            raise HTTPException(404, f"No row {row_id}")
        row["status"] = body.status
        row["reviewed"] = body.status != "draft"   # a human has now looked at it
        for key in ("text", "reference", "dialect"):
            value = getattr(body, key)
            if value is not None:
                row[key] = value.strip() if isinstance(value, str) else value
        if body.note:
            row["note"] = body.note.strip()
        save(data)
        return row


@app.post("/api/rows")
def add(body: NewRow):
    """Your own real messages go to the TEST split: real data makes the score honest."""
    with _lock:
        data = load()
        key = " ".join(body.text.lower().split())
        if any(" ".join(r["text"].lower().split()) == key for r in data):
            raise HTTPException(409, "That sentence is already in the dataset")
        n = 1 + sum(r["id"].startswith("real-") for r in data)
        row = {"id": f"real-{n:02d}", "text": body.text.strip(), "reference": body.reference.strip(),
               "category": "real", "dialect": body.dialect, "split": "test",
               "status": "ok", "reviewed": True, "source": "user"}
        data.append(row)
        save(data)
        return row


@app.get("/", include_in_schema=False)
def page():
    return FileResponse(Path(__file__).with_name("review.html"))
