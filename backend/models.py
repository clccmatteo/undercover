"""The shapes of the API's requests and responses. Amounts are in dollars."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

Status = Literal["waiting", "in_progress", "waiting_for_sign_off", "decided"]
Outcome = Literal["approve", "decline", "refer"]
PaymentStatus = Literal["none", "due", "on_hold", "paid"]
EventKind = Literal[
    "started", "step", "decided", "payment_blocked", "paid", "signed_off", "released"
]
Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
FilledText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Health(BaseModel):
    status: str


class Text(BaseModel):
    text: str


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str
    can_approve_over_limit: bool


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class Trip(BaseModel):
    destination: str
    departs_on: date
    returns_on: date
    trip_cost: float


class Policy(BaseModel):
    policy_id: str
    customer_id: str
    plan: str
    add_ons: list[str]
    purchased_on: date
    sold_through: str
    trip: Trip
    travelers: list[str]
    status: str


class Plan(BaseModel):
    plan: str
    name: str
    trip_cancellation_max: float
    trip_delay_waiting_hours: int
    trip_delay_max: float
    baggage_delay_waiting_hours: int
    baggage_delay_max: float
    baggage_max: float
    per_item_limit: float
    passport_max: float
    emergency_medical_max: float
    deductible: float


class AddOn(BaseModel):
    add_on: str
    name: str
    effect: str
    electronics_per_item_limit: float | None = Field(
        default=None, exclude_if=lambda limit: limit is None
    )


class Address(BaseModel):
    street: str
    city: str
    state: str
    zip: str


class PreviousClaim(BaseModel):
    claim_id: str
    filed_on: date
    incident_date: date
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class Customer(BaseModel):
    customer_id: str
    name: str
    email: str
    phone: str
    date_of_birth: date
    address: Address
    customer_since: date
    previous_claims: list[PreviousClaim]


class Decision(BaseModel):
    outcome: Outcome
    payout: float
    calculation: str
    reason: str
    policy_section: int
    decided_at: datetime


class Payment(BaseModel):
    amount: float
    paid_at: datetime


class SignOff(BaseModel):
    handler_id: str
    handler_name: str
    signed_at: datetime


class Event(BaseModel):
    event_id: int
    kind: EventKind
    message: str
    created_at: datetime


class ClaimSummary(BaseModel):
    claim_id: str
    claim_type: str
    incident_date: date
    incident_location: str
    summary: str
    amount_claimed: float
    status: Status


class Claim(ClaimSummary):
    submitted_on: date
    story: str
    items: list[Item]
    documents: list[Document]
    policy: Policy
    plan: Plan
    add_ons: list[AddOn]
    customer: Customer
    decision: Decision | None
    payment_status: PaymentStatus
    payment: Payment | None
    sign_off: SignOff | None
    events: list[Event]


class StepRequest(BaseModel):
    step: FilledText


class DecisionRequest(BaseModel):
    outcome: Outcome
    payout: Money
    calculation: str
    reason: FilledText
    policy_section: int = Field(ge=1, le=12)

    @model_validator(mode="after")
    def check_payout(self) -> Self:
        if (self.outcome == "approve") != (self.payout > 0):
            raise ValueError(
                "an approval needs a payout above zero, "
                "and a decline or a referral needs a payout of zero"
            )
        return self


class PaymentRequest(BaseModel):
    amount: Money


class ReleaseRequest(BaseModel):
    reason: FilledText


class SignOffRequest(BaseModel):
    handler_id: str
