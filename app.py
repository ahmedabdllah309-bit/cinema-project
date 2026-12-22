"""
Cinema & Theater Concession Stand System (Project 18)
Run:  pip install streamlit pandas
      streamlit run app.py
"""
import json
import math
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

DATA_FILE = "data.json"
LOW_STOCK = 10

DEFAULT_DATA = {
    "items": {
        "Popcorn": {"price": 40, "stock": 50},
        "Cola": {"price": 25, "stock": 60},
        "Nachos": {"price": 45, "stock": 30},
        "Water": {"price": 10, "stock": 80},
        "Chocolate": {"price": 20, "stock": 40},
    },
    "combos": {
        "Movie Combo": {"items": {"Popcorn": 1, "Cola": 1}, "price": 55},
        "Family Combo": {"items": {"Popcorn": 2, "Cola": 2, "Nachos": 1}, "price": 140},
    },
    "sales": [],
}


# ---------- Data layer ----------
def load_data():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return json.loads(json.dumps(DEFAULT_DATA))


def save_data(data):
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except OSError as e:
        st.error(f"Could not save data: {e}")


# ---------- Business logic ----------
def line_price(line, data):
    source = data["items"] if line["type"] == "item" else data["combos"]
    return source[line["name"]]["price"] * line["qty"]


def cart_total(cart, data):
    return sum(line_price(l, data) for l in cart)


def required_stock(cart, data):
    need = {}
    for l in cart:
        if l["type"] == "item":
            need[l["name"]] = need.get(l["name"], 0) + l["qty"]
        else:
            for it, q in data["combos"][l["name"]]["items"].items():
                need[it] = need.get(it, 0) + q * l["qty"]
    return need


def checkout(cart, data):
    if not cart:
        raise ValueError("Cart is empty.")
    need = required_stock(cart, data)
    for it, q in need.items():
        if data["items"][it]["stock"] < q:
            raise ValueError(f"Not enough stock for {it} (available: {data['items'][it]['stock']}).")
    for it, q in need.items():  # automatic inventory reduction
        data["items"][it]["stock"] -= q
    total = cart_total(cart, data)
    data["sales"].append({
        "time": datetime.now(ZoneInfo("Africa/Cairo")).strftime("%Y-%m-%d %H:%M:%S"),
        "lines": ", ".join(f"{l['qty']}x {l['name']}" for l in cart),
        "total": total,
    })
    save_data(data)
    return total


# ---------- UI ----------
st.set_page_config(page_title="Concession Stand", page_icon="🍿", layout="wide")
st.title("🍿 Cinema & Theater Concession Stand")

if "cart" not in st.session_state:
    st.session_state.cart = []
data = load_data()  # read the file on every rerun, so all users see the same stock

tab_pos, tab_inv, tab_combo, tab_rev = st.tabs(["🧾 POS", "📦 Inventory", "🎁 Combos", "💰 Revenue"])

# --- POS ---
with tab_pos:
    col1, col2 = st.columns([2, 1])
    with col1:
        kind = st.radio("Type", ["Single item", "Combo"], horizontal=True)
        if kind == "Single item":
            name = st.selectbox("Item", list(data["items"]))
            ltype = "item"
            st.caption(f"Price: {data['items'][name]['price']} EGP | Stock: {data['items'][name]['stock']}")
        else:
            name = st.selectbox("Combo", list(data["combos"])) if data["combos"] else None
            ltype = "combo"
            if name:
                c = data["combos"][name]
                st.caption(f"Price: {c['price']} EGP | Contains: {c['items']}")
        qty = st.number_input("Quantity", min_value=1, value=1, step=1)
        if st.button("➕ Add to cart") and name:
            st.session_state.cart.append({"type": ltype, "name": name, "qty": int(qty)})
            st.rerun()
    with col2:
        st.subheader("Cart")
        for l in st.session_state.cart:
            st.write(f"{l['qty']}x {l['name']} — {line_price(l, data)} EGP")
        st.markdown(f"### Total: {cart_total(st.session_state.cart, data)} EGP")
        b1, b2 = st.columns(2)
        if b1.button("✅ Checkout"):
            try:
                total = checkout(st.session_state.cart, data)
                st.session_state.cart = []
                st.session_state.message = f"Sale completed: {total} EGP"
                st.rerun()  # refresh the stock and cart on screen
            except ValueError as e:
                st.error(str(e))
        if "message" in st.session_state:
            st.success(st.session_state.pop("message"))
        if b2.button("🗑️ Clear"):
            st.session_state.cart = []
            st.rerun()

# --- Inventory ---
with tab_inv:
    df = pd.DataFrame(
        [{"Item": k, "Price": v["price"], "Stock": v["stock"]} for k, v in data["items"].items()]
    )
    st.dataframe(df, hide_index=True)
    for k, v in data["items"].items():
        if v["stock"] <= LOW_STOCK:
            st.warning(f"⚠️ Low stock: {k} ({v['stock']} left)")

    st.subheader("Restock")
    r_item = st.selectbox("Item to restock", list(data["items"]), key="restock_item")
    r_qty = st.number_input("Amount", min_value=1, value=10, key="restock_qty")
    if st.button("Restock"):
        data["items"][r_item]["stock"] += int(r_qty)
        save_data(data)
        st.rerun()

    st.subheader("Add new item")
    n_name = st.text_input("Name")
    n_price = st.text_input("Price")
    n_stock = st.text_input("Initial stock")
    if st.button("Add item"):
        try:
            n_name = n_name.strip()
            if not n_name:
                raise ValueError("Name is required.")
            if n_name in data["items"]:
                raise ValueError("Item already exists.")
            price, stock = float(n_price), int(n_stock)
            if not math.isfinite(price) or price <= 0 or stock < 0:
                raise ValueError("Price must be greater than 0 and stock cannot be negative.")
            data["items"][n_name] = {"price": price, "stock": stock}
            save_data(data)
            st.rerun()
        except ValueError as e:
            st.error(f"Invalid input: {e}")

# --- Combos ---
with tab_combo:
    for cname, c in data["combos"].items():
        st.write(f"**{cname}** — {c['price']} EGP — {c['items']}")
    st.subheader("Create combo")
    c_name = st.text_input("Combo name")
    c_items = st.multiselect("Items (1 of each)", list(data["items"]))
    c_price = st.text_input("Combo price")
    if st.button("Create combo"):
        try:
            if not c_name.strip() or not c_items:
                raise ValueError("Name and at least one item are required.")
            if c_name.strip() in data["combos"]:
                raise ValueError("Combo already exists.")
            price = float(c_price)
            if not math.isfinite(price) or price <= 0:
                raise ValueError("Price must be greater than 0.")
            data["combos"][c_name.strip()] = {"items": {i: 1 for i in c_items}, "price": price}
            save_data(data)
            st.rerun()
        except ValueError as e:
            st.error(f"Invalid input: {e}")

# --- Revenue ---
with tab_rev:
    sales = pd.DataFrame(data["sales"])
    if sales.empty:
        st.info("No sales yet.")
    else:
        m1, m2 = st.columns(2)
        m1.metric("Total revenue (EGP)", f"{sales['total'].sum():.2f}")
        m2.metric("Number of sales", len(sales))
        sales["day"] = sales["time"].str[:10]
        st.bar_chart(sales.groupby("day")["total"].sum())
        st.dataframe(sales[["time", "lines", "total"]], hide_index=True)
        st.download_button("⬇️ Download log (CSV)", sales.to_csv(index=False), "revenue_log.csv")
