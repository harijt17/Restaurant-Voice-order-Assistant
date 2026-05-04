from fastapi import FastAPI
from pydantic import BaseModel
import json
import os

app = FastAPI()

class OrderRequest(BaseModel):
    text: str

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MENU_PATH = os.path.join(BASE_DIR, "data", "menu.json")

with open(MENU_PATH) as f:
    menu = json.load(f)["items"]

@app.get("/")
def home():
    return {"message": "API is running"}

@app.post("/order")
def process_order(request: OrderRequest):
    user_text = request.text.lower()

    order_items = []

    for item in menu:
        if item in user_text:
            order_items.append({
                "name": item,
                "quantity": 1
            })

    return {
        "input": request.text,
        "items": order_items
    }