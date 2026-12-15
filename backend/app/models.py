from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

STATUSES = ["Packing", "Dispatched", "Delivered", "Exception"]
NEXT = {"Packing": ["Dispatched", "Exception"], "Dispatched": ["Delivered", "Exception"],
        "Exception": ["Packing"], "Delivered": []}
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Qty = Annotated[int, Field(strict=True, ge=1, le=10000)]

class OrderIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customerName: Text
    product: Text
    quantity: Qty
    address: Text

class OrderEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    customerName: Text = None
    product: Text = None
    quantity: Qty = None
    address: Text = None

class StatusChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["Packing", "Dispatched", "Delivered", "Exception"]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""

class Login(BaseModel):
    username: str
    password: str
