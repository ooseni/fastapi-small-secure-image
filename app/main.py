"""Quotes API: a tiny read-only service for practising small, secure Docker images."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


class Quote(BaseModel):
    id: int
    text: str
    author: str


QUOTES: list[Quote] = [
    Quote(
        id=1,
        text="Simplicity is prerequisite for reliability.",
        author="Edsger W. Dijkstra",
    ),
    Quote(
        id=2,
        text="Premature optimization is the root of all evil.",
        author="Donald Knuth",
    ),
    Quote(
        id=3,
        text="Talk is cheap. Show me the code.",
        author="Linus Torvalds",
    ),
]

app = FastAPI(title="Quotes API", version="1.0.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/quotes")
def list_quotes() -> list[Quote]:
    return QUOTES


@app.get("/quotes/{quote_id}")
def get_quote(quote_id: int) -> Quote:
    for quote in QUOTES:
        if quote.id == quote_id:
            return quote
    raise HTTPException(status_code=404, detail="Quote not found")
