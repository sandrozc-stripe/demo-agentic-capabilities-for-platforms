import json
import os
import uuid
from typing import List, Optional

import stripe
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from strands import Agent, tool
from strands.models.gemini import GeminiModel
from strands.session.file_session_manager import FileSessionManager

load_dotenv()
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

with open("config/agent.json", "r") as file:
    data = json.load(file)

from strands.models.gemini import GeminiModel

model = GeminiModel(
    client_args={
        "api_key": os.getenv("GEMINI_API_KEY"),
    },
    model_id=data["gemini_model_id"],
)

_current_session_id = str(uuid.uuid4())
session_manager = FileSessionManager(session_id=_current_session_id)


@tool
def list_products(account_id: str) -> str:
    """List available products from a connected account's Stripe catalog.
    Args:
        account_id: The Stripe connected account ID to list products for.
    """
    products = stripe.Product.list(stripe_account=account_id, active=True, limit=100)
    result = []
    for product in products.data:
        prices = stripe.Price.list(
            product=product.id, stripe_account=account_id, active=True, limit=1
        )
        price_info = None
        if prices.data:
            p = prices.data[0]
            price_info = {
                "id": p.id,
                "unit_amount": p.unit_amount,
                "currency": p.currency,
            }
        result.append(
            {
                "id": product.id,
                "name": product.name,
                "description": product.description or "",
                "price": price_info,
            }
        )
    return json.dumps(result)


@tool
def create_checkout_session(account_id: str, line_items: list) -> str:
    """Create a Checkout Session for direct charge on a connected account.
    Returns the client_secret for Embedded Checkout.
    Args:
        account_id: The Stripe connected account ID.
        line_items: A list of dicts with keys: price (the price_id string), quantity (int).
    """
    session = stripe.checkout.Session.create(
        line_items=line_items,
        mode="payment",
        ui_mode="embedded_page",
        redirect_on_completion="never",
        customer_email="sandrozc+test@stripe.com",
        stripe_account=account_id,
    )
    return json.dumps({"client_secret": session.client_secret})


class ProductItem(BaseModel):
    """A product from the catalog."""

    id: str = Field(description="The Stripe product ID")
    name: str = Field(description="Product name")
    description: str = Field(default="", description="Product description")
    price_id: Optional[str] = Field(default=None, description="The Stripe price ID")
    price_amount: Optional[int] = Field(default=None, description="Price in cents")
    price_currency: Optional[str] = Field(default=None, description="Currency code")


class ChatResponse(BaseModel):
    """Structured output for agent chat responses."""

    message: str = Field(description="The agent's response message to the user")
    client_secret: Optional[str] = Field(
        default=None,
        description="The Checkout Session client_secret returned by create_checkout_session. Leave empty/null if no checkout was created.",
    )
    products: Optional[List[ProductItem]] = Field(
        default=None,
        description="List of products returned by list_products tool. Only populate when the agent just called list_products. Leave null otherwise.",
    )


def _build_agent():
    return Agent(
        model=model,
        tools=[list_products, create_checkout_session],
        system_prompt=data["system_prompt"],
        session_manager=session_manager,
    )


agent = _build_agent()


def reset_session() -> str:
    """Reset the agent session by creating a new session ID and re-creating the agent."""
    global agent, session_manager, _current_session_id
    _current_session_id = str(uuid.uuid4())
    session_manager = FileSessionManager(session_id=_current_session_id)
    agent = _build_agent()
    return _current_session_id


def chat(account_id: str, user_message: str) -> dict:
    """Invoke the agent with a user message and return the response."""
    full_message = f"[Connected Account ID: {account_id}]\n\n{user_message}"
    result = agent(full_message, structured_output_model=ChatResponse)
    output: ChatResponse = result.structured_output

    response = {"message": output.message, "client_secret": None, "products": None}
    if output.client_secret:
        response["client_secret"] = output.client_secret
    if output.products:
        response["products"] = [p.model_dump() for p in output.products]

    return response
