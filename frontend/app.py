from __future__ import annotations

import requests
import streamlit as st


API_URL = "http://127.0.0.1:8000"
DEMO_ORDERS = [
    "I want two classic burgers, one coke, and masala fries.",
    "Please add three cheese pizzas and two cold coffees.",
    "Cancel the pizza and add one veg sandwich.",
    "Can I get one paneer tikka pizza, two brownies, and a cola?",
]


st.set_page_config(page_title="RVA Cafe Voice Orders", page_icon="RVA", layout="wide")


def api_get(path: str, **params):
    response = requests.get(f"{API_URL}{path}", params=params, timeout=10)
    response.raise_for_status()
    return response.json()


def api_post(path: str, payload: dict):
    response = requests.post(f"{API_URL}{path}", json=payload, timeout=15)
    response.raise_for_status()
    return response.json()


def transcribe_audio(audio_file):
    files = {"file": (audio_file.name, audio_file.getvalue(), audio_file.type or "audio/wav")}
    response = requests.post(f"{API_URL}/transcribe", files=files, timeout=30)
    response.raise_for_status()
    return response.json()["transcript"]


def render_cart(order: dict):
    if not order["items"]:
        st.warning("No menu item matched this transcript.")
        return

    for item in order["items"]:
        cols = st.columns([3, 1, 1, 1])
        cols[0].write(item["name"].title())
        cols[1].write(f"x {item['quantity']}")
        cols[2].write(f"INR {item['unit_price']}")
        cols[3].write(f"INR {item['total']}")

    st.divider()
    st.metric("Subtotal", f"INR {order['subtotal']}")


def render_history():
    try:
        history = api_get("/history", limit=10)["items"]
    except requests.RequestException:
        st.info("Start the FastAPI backend to view transcript history.")
        return

    if not history:
        st.caption("No transcripts stored yet.")
        return

    for record in history:
        title = f"{record['created_at'][:19]} | INR {record['subtotal']}"
        with st.expander(title):
            st.write(record["input"])
            st.write(record["response"])


st.title("RVA Cafe Voice Order Assistant")
st.caption("Voice-first restaurant ordering with text fallback, intent detection, cart extraction, and transcript replay.")

with st.sidebar:
    st.header("Backend")
    try:
        health = api_get("/health")
        st.success(f"API status: {health['status']}")
    except requests.RequestException:
        st.error("FastAPI is not running on 127.0.0.1:8000")

    st.header("Demo Orders")
    selected_demo = st.selectbox("Load example", [""] + DEMO_ORDERS)
    if selected_demo:
        st.session_state["transcript"] = selected_demo

    st.header("History")
    render_history()


left, right = st.columns([0.58, 0.42])

with left:
    st.subheader("Order Transcript")

    default_text = st.session_state.get("transcript", "")
    transcript = st.text_area(
        "Type or edit the recognized order",
        value=default_text,
        height=140,
        placeholder="Example: I want two classic burgers, one coke, and masala fries.",
    )

    st.session_state["transcript"] = transcript

    audio = None
    if hasattr(st, "audio_input"):
        audio = st.audio_input("Record from microphone")

    upload = st.file_uploader("Or upload WAV/AIFF/FLAC audio", type=["wav", "aiff", "aif", "flac"])
    audio_source = audio or upload

    if audio_source and st.button("Transcribe Audio"):
        try:
            detected_text = transcribe_audio(audio_source)
            st.session_state["transcript"] = detected_text
            st.success("Audio transcribed. Review the text, then submit the order.")
            st.rerun()
        except requests.HTTPError as exc:
            detail = exc.response.json().get("detail", str(exc))
            st.warning(f"Could not transcribe audio: {detail}")
        except requests.RequestException as exc:
            st.error(f"Speech-to-text request failed: {exc}")

    customer_name = st.text_input("Customer name", placeholder="Optional")

    submit = st.button("Submit Order", type="primary", use_container_width=True)

with right:
    st.subheader("Menu")
    try:
        menu = api_get("/menu")
        st.caption(f"{menu['restaurant']} | Currency: {menu['currency']}")
        for item in menu["items"]:
            veg_label = "Veg" if item["veg"] else "Non-veg"
            st.write(f"{item['name'].title()} - INR {item['price']} ({veg_label})")
    except requests.RequestException:
        st.info("Menu loads after the backend starts.")


if submit:
    if not st.session_state.get("transcript", "").strip():
        st.warning("Enter or transcribe an order first.")
    else:
        try:
            order = api_post(
                "/order",
                {
                    "text": st.session_state["transcript"],
                    "source": "streamlit",
                    "customer_name": customer_name or None,
                },
            )
            st.subheader("Structured Cart")
            st.write(order["response"])
            st.progress(order["confidence"], text=f"Intent: {order['intent']} | Confidence: {order['confidence']}")
            render_cart(order)
            if order["warnings"]:
                for warning in order["warnings"]:
                    st.warning(warning)
        except requests.RequestException as exc:
            st.error(f"Order request failed: {exc}")

