# Stripe Connect Demo -- Platform with Reseller Onboarding

A demo app showcasing a platform that allows resellers (connected accounts) to onboard via Stripe Connect embedded onboarding and manage their product catalogues.

## What it does

- **Create connected accounts** with a business name via an inline form
- **Embedded onboarding** using Stripe Connect.js
- **Product catalogue** -- a pre-configured list of platform products that can be added to any connected account with one click
- **Account management** -- view onboarding status, list products, and delete accounts (removes from both Stripe and the local database)

### Architecture

- Connected accounts are created using controller properties with `stripe_dashboard: none` and `requirement_collection: application`, which enables fully inline embedded onboarding with `disable_stripe_user_authentication`
- Account metadata is stored locally in SQLite and synced with Stripe on each page load
- Products and prices are created on connected accounts using the `stripe_account` header

## File structure

```
demo_connect_agentic/
├── app.py                  # Flask backend (routes + DB)
├── templates/
│   └── index.html          # Single-page frontend
├── static/
│   └── style.css           # Styling
├── config/
│   ├── logo.svg            # Platform logo displayed in the header
│   └── catalogue.json      # Pre-defined product catalogue
├── requirements.txt        # Python dependencies
├── .env.example            # Template for API keys
└── .gitignore
```

## Setup

### 1. Install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure API keys

Copy the example env file and fill in your Stripe **test mode** keys:

```bash
cp .env.example .env
```

Edit `.env`:

```
STRIPE_SECRET_KEY=sk_test_...
STRIPE_PUBLISHABLE_KEY=pk_test_...
```

You can find these in the [Stripe Dashboard](https://dashboard.stripe.com/test/apikeys).

### 3. Customize the config folder

**`config/logo.svg`** -- Replace with your platform's logo. It displays in the page header.

**`config/catalogue.json`** -- Edit the product catalogue. Each entry has three fields:

```json
{
  "product_name": "Product Name",
  "description": "Product description text",
  "price": 19.99
}
```

Prices are in USD. The backend converts dollars to cents when creating Stripe prices.

### 4. Run the app

```bash
source venv/bin/activate
python app.py
```

Open http://localhost:5000 in your browser.

## Usage

1. Click **+ New Reseller** in the sidebar
2. Enter a business name and click **Create & Start Onboarding**
3. Complete the embedded onboarding form (use [Stripe test data](https://docs.stripe.com/connect/testing) for verification)
4. After onboarding, the product catalogue appears -- click **+** next to any product to add it to the reseller's account
5. Added products and prices are created on the connected account and visible in the Stripe Dashboard

## API routes

| Route | Method | Purpose |
|---|---|---|
| `/` | GET | Serve the dashboard |
| `/api/create-account` | POST | Create a connected account |
| `/api/account-session` | POST | Create an AccountSession for embedded onboarding |
| `/api/accounts` | GET | List accounts (syncs status from Stripe) |
| `/api/accounts/<id>` | DELETE | Delete account from Stripe and local DB |
| `/api/accounts/<id>/products` | GET | List products for a connected account |
| `/api/accounts/<id>/products` | POST | Create a product + price on a connected account |
| `/api/catalogue` | GET | Return the platform product catalogue |
| `/config/<filename>` | GET | Serve config files (logo) |
