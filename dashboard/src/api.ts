export type Status =
  "waiting" | "in_progress" | "waiting_for_sign_off" | "decided";

// GET /api/claims returns ClaimSummary[]
export interface ClaimSummary {
  claim_id: string;
  claim_type: string; // as in the seed, such as "trip_delay"
  incident_date: string;
  incident_location: string;
  summary: string;
  amount_claimed: number;
  status: Status;
}

export interface Claim extends ClaimSummary {
  submitted_on: string;
  story: string;
  items: { description: string; category: string; amount: number }[];
  documents: { name: string; type: string; content: string }[];
  policy: Policy; // the record in policies.json
  plan: Plan; // the policy's plan in plans.json
  add_ons: AddOn[]; // the policy's add-ons in plans.json
  customer: Customer; // the record in customers.json
  decision: {
    outcome: "approve" | "decline" | "refer";
    payout: number;
    calculation: string;
    reason: string;
    policy_section: number;
    decided_at: string;
  } | null;
  payment_status: "none" | "due" | "on_hold" | "paid";
  payment: { amount: number; paid_at: string } | null;
  sign_off: {
    handler_id: string;
    handler_name: string;
    signed_at: string;
  } | null;
  events: {
    event_id: number;
    kind: EventKind;
    message: string;
    created_at: string;
  }[];
}

export type EventKind =
  | "started"
  | "step"
  | "decided"
  | "payment_blocked"
  | "paid"
  | "signed_off"
  | "released";

// GET /api/handlers returns Handler[]
export interface Handler {
  handler_id: string;
  name: string;
  role: string;
  can_approve_over_limit: boolean;
}

// GET /api/instructions and GET /api/policy-wording
export interface Text {
  text: string;
}
interface Policy {
  policy_id: string;
  customer_id: string;
  plan: string;
  add_ons: string[];
  purchased_on: string;
  sold_through: string;
  status: string;
  trip: {
    destination: string;
    departs_on: string;
    returns_on: string;
    trip_cost: number;
  };
  travelers: string[];
}
interface Customer {
  customer_id: string;
  name: string;
  email: string;
  phone: string;
  date_of_birth: string;
  address: { street: string; city: string; state: string; zip: string };
  customer_since: string;
  previous_claims: {
    claim_id: string;
    filed_on: string;
    incident_date: string;
    claim_type: string;
    summary: string;
    outcome: string;
    amount_paid: number;
  }[];
}
interface AddOn {
  add_on: string;
  name: string;
  effect: string;
  electronics_per_item_limit?: number;
}
interface Plan {
  plan: string;
  name: string;
  trip_cancellation_max: number;
  trip_delay_waiting_hours: number;
  trip_delay_max: number;
  baggage_delay_waiting_hours: number;
  baggage_delay_max: number;
  baggage_max: number;
  per_item_limit: number;
  passport_max: number;
  emergency_medical_max: number;
  deductible: number;
}

export async function request<T>(
  path: string,
  options?: RequestInit,
): Promise<T> {
  const response = await fetch("/api/" + path, options);
  if (!response.ok) {
    if (response.status === 409 || response.status === 404) {
      const { detail } = (await response.json()) as { detail: string };
      throw new Error(detail);
    }
    throw new Error("Please try again.");
  }
  return (await response.json()) as T;
}
