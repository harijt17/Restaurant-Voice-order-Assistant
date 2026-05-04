import streamlit as st
import requests

st.title("🍔 Restaurant Order Assistant")

user_input = st.text_input("Enter your order:")

if st.button("Submit Order"):
    if user_input:
        try:
            response = requests.post(
                "http://127.0.0.1:8000/order",
                json={"text": user_input}
            )

            data = response.json()

            st.subheader("🧾 Order Summary")
            if data["items"]:
                for item in data["items"]:
                    st.write(f"{item['quantity']} x {item['name']}")
            else:
                st.warning("No valid items found in menu.")

        except Exception as e:
            st.error(f"Error: {e}")
    else:
        st.warning("Please enter an order.")