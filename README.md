<<<<<<< HEAD
# Restaurant Voice Order Assistant

Voice-first restaurant ordering demo built with FastAPI and Streamlit. The app accepts a typed transcript, microphone recording, or uploaded audio file, detects restaurant order intent, extracts menu items into a structured cart, and stores transcripts for replay.

## Features

- FastAPI backend with order, menu, speech-to-text, health, and history endpoints
- Streamlit frontend for text fallback, microphone/audio input, cart display, menu browsing, and transcript replay
- Lightweight NLP extraction for quantities, aliases, intent, INR pricing, and confirmation responses
- Optional speech-to-text using `SpeechRecognition`
- JSONL transcript storage in `data/transcripts.jsonl`
- Pytest tests for core backend behavior

## Project Structure

```text
backend/
  main.py              FastAPI app and NLP logic
frontend/
  app.py               Streamlit demo interface
data/
  menu.json            Restaurant master menu data
tests/
  test_backend.py      Backend tests
requirements.txt       Python dependencies
```

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

If the existing `.venv` does not work, recreate it with a working Python installation.

## Run

Start the API:

```powershell
uvicorn backend.main:app --reload
```

Start the Streamlit app in another terminal:

```powershell
streamlit run frontend/app.py
```

Open the Streamlit URL shown in the terminal, usually `http://localhost:8501`.

## Demo Orders

- `I want two classic burgers, one coke, and masala fries.`
- `Please add three cheese pizzas and two cold coffees.`
- `Cancel the pizza and add one veg sandwich.`
- `Can I get one paneer tikka pizza, two brownies, and a cola?`

## API Endpoints

- `GET /health` checks backend status
- `GET /menu` returns restaurant menu data
- `POST /order` extracts structured cart items from transcript text
- `POST /transcribe` transcribes WAV, AIFF, or FLAC audio when speech recognition is available
- `GET /history` lists saved transcripts
- `GET /history/{order_id}` replays one transcript

## Testing

```powershell
pytest
```

## Notes

Speech-to-text is intentionally lightweight. If audio transcription is unavailable because the service or package is missing, the typed transcript fallback still supports the complete order extraction workflow.
=======
# Restaurant-Voice-order-Assistant
>>>>>>> 6cb8c0ae78a4307a7a3d99cca50dac6f6b757d21
