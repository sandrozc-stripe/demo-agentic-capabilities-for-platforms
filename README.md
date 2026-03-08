# Stripe Connect Demo -- Platform with Reseller Onboarding & Agent Checkout

A demo app showcasing a platform that allows resellers (connected accounts) to onboard via Stripe Connect embedded onboarding, manage their product catalogues, and enable AI-powered product discovery and checkout through a concierge agent.

## What it does

- **Create connected accounts** with a business name via an inline form
- **Embedded onboarding** using Stripe Connect.js
- **Product catalogue** -- a pre-configured list of platform products that can be added to any connected account with one click
- **Agent concierge** -- a chat-based AI agent (powered by Strands + Gemini) that lists a connected account's products and creates Stripe Embedded Checkout sessions for direct charges
- **Embedded payments** -- view transaction history for each connected account using the Stripe Connect Payments component
- **Account management** -- view onboarding status, list products, and delete accounts (removes from both Stripe and the local database)

### Architecture

- Connected accounts are created using controller properties with `stripe_dashboard: none` and `requirement_collection: application`, which enables fully inline embedded onboarding with `disable_stripe_user_authentication`
- Account metadata is stored locally in SQLite and synced with Stripe on each page load
- Products and prices are created on connected accounts using the `stripe_account` header
- The agent uses Strands Agents SDK with Gemini as the LLM, with two tools: `list_products` and `create_checkout_session`
- Checkout uses Stripe Embedded Checkout with `ui_mode: "embedded"` and `redirect_on_completion: "never"` for direct charges on connected accounts
- The frontend uses hash-based routing so each step has a persistent URL that survives page refresh

## File structure

```
demo_connect_agentic/
├── app.py                  # Flask backend (routes + DB)
├── agent/
│   ├── __init__.py
│   └── agent.py            # Strands agent with Stripe tools
├── templates/
│   └── index.html          # Single-page frontend
├── static/
│   └── style.css           # Styling (Stripe Connect default theme)
├── config/
│   ├── agent.json          # Agent system prompt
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

Copy the example env file and fill in your keys:

```bash
cp .env.example .env
```

Edit `.env`:

```
STRIPE_SECRET_KEY=sk_test_...
STRIPE_PUBLISHABLE_KEY=pk_test_...
GEMINI_API_KEY=...
```

- Stripe keys: [Stripe Dashboard](https://dashboard.stripe.com/test/apikeys) (test mode)
- Gemini API key: [Google AI Studio](https://aistudio.google.com/apikey) (free tier)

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

**`config/agent.json`** -- Customize the agent's system prompt to change its behavior and personality.

### 4. Run the app

```bash
source venv/bin/activate
python app.py
```

Open http://localhost:5000 in your browser.

## Walkthrough

### Step 1 -- Landing page

Open the app. The dashboard shows a sidebar with a **+ New Reseller** button.

![Landing page](images/step_1.png)

### Step 2 -- Create a connected account

Click **+ New Reseller**. Enter a business name for the reseller.

![Create form](images/step_2.png)

### Step 3 -- Submit the form

Fill in the business name and click **Create & Start Onboarding**.

![Fill business name](images/step_3.png)

### Step 4 -- Embedded onboarding

The Stripe Connect embedded onboarding form loads. Complete it using [Stripe test data](https://docs.stripe.com/connect/testing).

![Onboarding](images/step_4.png)

### Step 5 -- Product catalog

After onboarding, the product catalog appears. The top table shows products already on the account. The bottom table is the available catalogue -- click **+** to add products to the reseller.

![Product catalog](images/step_5.png)

### Step 6 -- Agent concierge

Click **Step 4 (Agent Discovery & Purchase)** in the stepper. The chat panel opens on the right with the concierge agent. The main area shows the account's products and a Payments component.

![Agent chat open](images/step_6.png)

### Step 7 -- Browse products via the agent

Ask the agent about available products. It returns them in a scrollable carousel. Click a product card to populate the chat input.

![Product carousel](images/step_7.png)

### Step 8 -- Checkout

Tell the agent which product you want to buy. It confirms your selection, then creates an Embedded Checkout session rendered inline in the chat.

![Embedded Checkout](images/step_8.png)

### Step 9 -- Payment confirmation

After completing the payment, a success message appears in the checkout. The payment was charged directly on the connected account.

![Payment success](images/step_9.png)

### Step 10 -- Payment in dashboard

Click **Refresh** on the Payments component. The transaction now appears with status "Succeeded".

![Payment in Payments component](images/step_10.png)

## API routes

| Route | Method | Purpose |
|---|---|---|
| `/` | GET | Serve the dashboard |
| `/api/create-account` | POST | Create a connected account |
| `/api/account-session` | POST | Create an AccountSession for embedded components |
| `/api/accounts` | GET | List accounts (syncs status from Stripe) |
| `/api/accounts/<id>` | DELETE | Delete account from Stripe and local DB |
| `/api/accounts/<id>/products` | GET | List products for a connected account |
| `/api/accounts/<id>/products` | POST | Create a product + price on a connected account |
| `/api/accounts/<id>/agent/chat` | POST | Send a message to the concierge agent |
| `/api/agent/reset-session` | POST | Reset the agent's conversation session |
| `/api/catalogue` | GET | Return the platform product catalogue |
| `/config/<filename>` | GET | Serve config files (logo, agent config) |
