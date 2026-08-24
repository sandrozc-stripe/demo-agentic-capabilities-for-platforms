import json
import os
import sqlite3

import stripe
from dotenv import load_dotenv
from flask import Flask, g, jsonify, render_template, request, send_from_directory

load_dotenv()

app = Flask(__name__)

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")
PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY")
DATABASE = "app.db"
CONFIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("""
        CREATE TABLE IF NOT EXISTS accounts (
            id TEXT PRIMARY KEY,
            email TEXT,
            business_name TEXT,
            charges_enabled BOOLEAN DEFAULT 0,
            details_submitted BOOLEAN DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
    db.commit()
    db.close()


@app.route("/")
def index():
    return render_template("index.html", publishable_key=PUBLISHABLE_KEY)


@app.route("/api/create-account", methods=["POST"])
def create_account():
    data = request.get_json() or {}
    business_name = data.get("business_name", "").strip()
    try:
        account = stripe.Account.create(
            controller={
                "fees": {"payer": "application"},
                "losses": {"payments": "application"},
                "stripe_dashboard": {"type": "none"},
                "requirement_collection": "application",
            },
            capabilities={
                "card_payments": {"requested": True},
                "transfers": {"requested": True},
            },
            country="US",
            business_profile={"name": business_name} if business_name else None,
        )
    except stripe.error.StripeError as e:
        return jsonify({"error": str(e)}), 400
    db = get_db()
    db.execute(
        "INSERT INTO accounts (id, email, business_name) VALUES (?, ?, ?)",
        (account.id, "", business_name),
    )
    db.commit()
    return jsonify({"account_id": account.id})


@app.route("/api/accounts/<account_id>", methods=["DELETE"])
def delete_account(account_id):
    try:
        stripe.Account.delete(account_id)
    except stripe.error.InvalidRequestError:
        pass  # Account may already be deleted on Stripe
    db = get_db()
    db.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
    db.commit()
    return jsonify({"deleted": True})


@app.route("/api/account-session", methods=["POST"])
def create_account_session():
    data = request.get_json()
    account_id = data["account"]
    try:
        account_session = stripe.AccountSession.create(
            account=account_id,
            components={
                "account_onboarding": {
                    "enabled": True,
                    "features": {
                        "disable_stripe_user_authentication": True,
                    },
                },
                "payments": {
                    "enabled": True,
                    "features": {
                        "refund_management": True,
                        "dispute_management": True,
                    },
                },
            },
        )
    except stripe.error.StripeError as e:
        return jsonify({"error": str(e)}), 400
    return jsonify({"client_secret": account_session.client_secret})


def get_account_email(acct):
    return getattr(acct, "email", None) or ""


def get_account_business_name(acct):
    profile = getattr(acct, "business_profile", None)
    return getattr(profile, "name", None) or ""


@app.route("/api/accounts", methods=["GET"])
def list_accounts():
    db = get_db()
    rows = db.execute("SELECT * FROM accounts ORDER BY created_at DESC").fetchall()
    accounts = []
    for row in rows:
        try:
            acct = stripe.Account.retrieve(row["id"])
            email = get_account_email(acct)
            business_name = get_account_business_name(acct)
            db.execute(
                "UPDATE accounts SET charges_enabled = ?, details_submitted = ?, email = ?, business_name = ? WHERE id = ?",
                (
                    acct.charges_enabled,
                    acct.details_submitted,
                    email,
                    business_name,
                    row["id"],
                ),
            )
            accounts.append(
                {
                    "id": row["id"],
                    "email": email,
                    "business_name": business_name,
                    "charges_enabled": acct.charges_enabled,
                    "details_submitted": acct.details_submitted,
                }
            )
        except stripe.error.PermissionError:
            accounts.append(dict(row))
    db.commit()
    return jsonify(accounts)


@app.route("/api/accounts/<account_id>/products", methods=["GET"])
def list_products(account_id):
    products = stripe.Product.list(stripe_account=account_id, active=True, limit=100)
    result = []
    for product in products.data:
        prices = stripe.Price.list(
            product=product.id, stripe_account=account_id, active=True, limit=1
        )
        price_data = None
        if prices.data:
            p = prices.data[0]
            price_data = {
                "id": p.id,
                "unit_amount": p.unit_amount,
                "currency": p.currency,
            }
        result.append(
            {
                "id": product.id,
                "name": product.name,
                "description": product.description or "",
                "price": price_data,
            }
        )
    return jsonify(result)


@app.route("/api/accounts/<account_id>/products", methods=["POST"])
def create_product(account_id):
    data = request.get_json()
    name = data["name"]
    description = data.get("description", "")
    price_dollars = float(data["price"])
    amount_cents = int(round(price_dollars * 100))

    product = stripe.Product.create(
        name=name,
        description=description,
        stripe_account=account_id,
    )
    price = stripe.Price.create(
        product=product.id,
        unit_amount=amount_cents,
        currency="usd",
        stripe_account=account_id,
        metadata={"is_default": "true"},
    )
    return jsonify(
        {
            "id": product.id,
            "name": product.name,
            "description": product.description or "",
            "price": {
                "id": price.id,
                "unit_amount": price.unit_amount,
                "currency": price.currency,
            },
        }
    )


@app.route("/api/accounts/<account_id>/agent/chat", methods=["POST"])
def agent_chat(account_id):
    import time
    from agent.agent import chat as agent_chat_fn

    data = request.get_json()
    user_message = data.get("message", "")
    try:
        start = time.time()
        app.logger.info(f"Agent chat request for {account_id}: {user_message[:80]}")
        result = agent_chat_fn(account_id, user_message)
        app.logger.info(f"Agent chat response in {time.time() - start:.1f}s")
        return jsonify(result)
    except Exception as e:
        app.logger.error(f"Agent chat error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/api/agent/reset-session", methods=["POST"])
def agent_reset_session():
    from agent.agent import reset_session

    new_id = reset_session()
    return jsonify({"session_id": new_id})


@app.route("/config/<path:filename>")
def serve_config(filename):
    return send_from_directory(CONFIG_DIR, filename)


_catalogue_cache = None


def load_catalogue():
    global _catalogue_cache
    if _catalogue_cache is None:
        catalogue_path = os.path.join(CONFIG_DIR, "catalogue.json")
        with open(catalogue_path) as f:
            _catalogue_cache = json.load(f)
    return _catalogue_cache


@app.route("/api/catalogue", methods=["GET"])
def get_catalogue():
    return jsonify(load_catalogue())


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000, threaded=True)
