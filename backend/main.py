from __future__ import annotations

import io
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
MENU_PATH = DATA_DIR / "menu.json"
TRANSCRIPT_PATH = DATA_DIR / "transcripts.jsonl"

QUANTITY_WORDS = {
    "a": 1,
    "an": 1,
    "one": 1,
    "single": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "dozen": 12,
}

ADD_WORDS = {"add", "want", "need", "order", "get", "give", "take", "have"}
REMOVE_WORDS = {"remove", "cancel", "delete", "drop", "without"}


class OrderRequest(BaseModel):
    text: str = Field(..., min_length=1)
    source: str = "text"
    customer_name: str | None = None


class MenuItem(BaseModel):
    id: str
    name: str
    category: str
    price: int
    aliases: list[str] = []
    veg: bool = True


class CartItem(BaseModel):
    id: str
    name: str
    quantity: int
    unit_price: int
    total: int
    category: str
    veg: bool
    matched_phrase: str


class OrderResponse(BaseModel):
    order_id: str
    created_at: str
    input: str
    normalized_text: str
    intent: str
    confidence: float
    items: list[CartItem]
    subtotal: int
    currency: str
    response: str
    warnings: list[str] = []


app = FastAPI(
    title="Restaurant Voice Order Assistant",
    description="Converts spoken or typed restaurant orders into structured cart items.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def load_menu() -> dict[str, Any]:
    with MENU_PATH.open(encoding="utf-8") as file:
        return json.load(file)


def menu_items() -> list[MenuItem]:
    return [MenuItem(**item) for item in load_menu()["items"]]


def normalize_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def phrase_pattern(phrase: str) -> re.Pattern[str]:
    escaped = re.escape(phrase.lower()).replace(r"\ ", r"\s+")
    return re.compile(rf"\b{escaped}s?\b")


def quantity_near(text: str, start_index: int) -> int:
    prefix = text[max(0, start_index - 45) : start_index]
    tokens = re.findall(r"[a-z0-9]+", prefix)
    if not tokens:
        return 1

    for token in reversed(tokens[-5:]):
        if token.isdigit():
            return max(1, min(int(token), 20))
        if token in QUANTITY_WORDS:
            return QUANTITY_WORDS[token]

    return 1


def infer_intent(text: str) -> tuple[str, float]:
    tokens = set(re.findall(r"[a-z]+", text))
    remove_score = len(tokens & REMOVE_WORDS)
    add_score = len(tokens & ADD_WORDS)

    if remove_score > add_score:
        return "modify_order", min(0.95, 0.62 + remove_score * 0.12)
    if add_score > 0:
        return "create_order", min(0.95, 0.64 + add_score * 0.08)
    return "unknown_order_request", 0.42


def extract_items(text: str) -> list[CartItem]:
    normalized = normalize_text(text)
    extracted: list[CartItem] = []

    for item in menu_items():
        phrases = [item.name, *item.aliases]
        candidates: list[tuple[int, int, str]] = []

        for phrase in phrases:
            for match in phrase_pattern(phrase).finditer(normalized):
                candidates.append((match.start(), match.end(), phrase))

        matches: list[tuple[int, int, str]] = []
        for start, end, phrase in sorted(candidates, key=lambda row: (row[1] - row[0]), reverse=True):
            overlaps = any(start < kept_end and end > kept_start for kept_start, kept_end, _ in matches)
            if not overlaps:
                matches.append((start, end, phrase))

        if not matches:
            continue

        quantity = sum(quantity_near(normalized, start) for start, _, _ in matches)
        extracted.append(
            CartItem(
                id=item.id,
                name=item.name,
                quantity=quantity,
                unit_price=item.price,
                total=quantity * item.price,
                category=item.category,
                veg=item.veg,
                matched_phrase=matches[0][2],
            )
        )

    return sorted(extracted, key=lambda cart_item: cart_item.name)


def build_response(items: list[CartItem], subtotal: int, intent: str) -> str:
    if not items:
        return "I could not match any menu item. Please try again with item names from the menu."

    item_text = ", ".join(f"{item.quantity} x {item.name}" for item in items)
    if intent == "modify_order":
        return f"I found a change request for {item_text}. Current detected total is INR {subtotal}."
    return f"Order confirmed for {item_text}. Your estimated total is INR {subtotal}."


def save_transcript(record: dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with TRANSCRIPT_PATH.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=True) + "\n")


def read_transcripts(limit: int = 20) -> list[dict[str, Any]]:
    if not TRANSCRIPT_PATH.exists():
        return []

    rows: list[dict[str, Any]] = []
    with TRANSCRIPT_PATH.open(encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line:
                rows.append(json.loads(line))

    return list(reversed(rows[-limit:]))


def create_order_response(request: OrderRequest) -> OrderResponse:
    normalized = normalize_text(request.text)
    intent, confidence = infer_intent(normalized)
    items = extract_items(request.text)
    subtotal = sum(item.total for item in items)
    warnings = []

    if not items:
        warnings.append("No menu items were detected in the transcript.")

    created_at = datetime.now(timezone.utc).isoformat()
    response = OrderResponse(
        order_id=str(uuid.uuid4()),
        created_at=created_at,
        input=request.text,
        normalized_text=normalized,
        intent=intent,
        confidence=round(confidence, 2),
        items=items,
        subtotal=subtotal,
        currency="INR",
        response=build_response(items, subtotal, intent),
        warnings=warnings,
    )

    save_transcript(
        {
            **response.model_dump(),
            "source": request.source,
            "customer_name": request.customer_name,
        }
    )
    return response


def transcribe_audio_bytes(audio_bytes: bytes) -> str:
    try:
        import speech_recognition as sr
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="SpeechRecognition is not installed. Use text input fallback or install requirements.",
        ) from exc

    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(io.BytesIO(audio_bytes)) as source:
            audio_data = recognizer.record(source)
        return recognizer.recognize_google(audio_data)
    except sr.UnknownValueError as exc:
        raise HTTPException(status_code=422, detail="Speech was not clear enough to transcribe.") from exc
    except sr.RequestError as exc:
        raise HTTPException(
            status_code=503,
            detail="Speech-to-text service is unavailable. Use text input fallback.",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Please upload a WAV/AIFF/FLAC audio file.") from exc


@app.get("/")
def home() -> dict[str, str]:
    return {"message": "Restaurant Voice Order Assistant API is running"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/menu")
def get_menu() -> dict[str, Any]:
    return load_menu()


@app.post("/order", response_model=OrderResponse)
def process_order(request: OrderRequest) -> OrderResponse:
    return create_order_response(request)


@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...)) -> dict[str, str]:
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Audio file is empty.")
    transcript = transcribe_audio_bytes(audio_bytes)
    return {"transcript": transcript}


@app.get("/history")
def history(limit: int = 20) -> dict[str, Any]:
    limit = max(1, min(limit, 100))
    return {"items": read_transcripts(limit)}


@app.get("/history/{order_id}")
def replay(order_id: str) -> dict[str, Any]:
    for record in read_transcripts(100):
        if record.get("order_id") == order_id:
            return record
    raise HTTPException(status_code=404, detail="Order transcript not found.")
