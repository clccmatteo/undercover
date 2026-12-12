import type { Claim } from "./api";
import { date, usd, title } from "./format";

function Terms({ plan }: { readonly plan: Claim["plan"] }) {
  const terms = {
    "Trip cancellation": usd(plan.trip_cancellation_max),
    "Trip delay":
      usd(plan.trip_delay_max) +
      " after " +
      String(plan.trip_delay_waiting_hours) +
      " hours",
    "Baggage delay":
      usd(plan.baggage_delay_max) +
      " after " +
      String(plan.baggage_delay_waiting_hours) +
      " hours",
    Baggage: usd(plan.baggage_max),
    "Per item": usd(plan.per_item_limit),
    Passport: usd(plan.passport_max),
    "Emergency medical": usd(plan.emergency_medical_max),
    Deductible: usd(plan.deductible),
  };
  return (
    <details>
      <summary>{plan.name} limits and deductible</summary>
      <dl>
        {Object.entries(terms).map(([label, value]) => (
          <div key={label} className="spread">
            <dt>{label}</dt>
            <dd className="money">{value}</dd>
          </div>
        ))}
      </dl>
    </details>
  );
}

export function Records({ claim }: { readonly claim: Claim }) {
  const { policy, plan, customer, add_ons } = claim;
  const { trip } = policy;
  const { address } = customer;
  return (
    <>
      <h2>Policy and trip</h2>
      <p>
        <code>{policy.policy_id}</code> · {plan.name} · {title(policy.status)}
      </p>
      <p>
        Purchased {date(policy.purchased_on)} through {policy.sold_through}
      </p>
      <p>
        {trip.destination} · {date(trip.departs_on)} – {date(trip.returns_on)} ·{" "}
        <span className="money">{usd(trip.trip_cost)}</span>
      </p>
      <p>Travelers · {policy.travelers.join(", ")}</p>
      <p>Add-ons · {add_ons.map((a) => a.name).join(", ") || "None"}</p>
      {add_ons.map((a) => (
        <details key={a.add_on}>
          <summary>{a.name}</summary>
          <p>
            {a.effect}{" "}
            {a.electronics_per_item_limit && usd(a.electronics_per_item_limit)}
          </p>
        </details>
      ))}
      <Terms plan={plan} />
      <h2>Customer history</h2>
      <p>
        <code>{customer.customer_id}</code> · Customer since{" "}
        {date(customer.customer_since)}
      </p>
      <details>
        <summary>Customer details</summary>
        <p>
          {customer.name} · Born {date(customer.date_of_birth)}
        </p>
        <p>
          {customer.email} · {customer.phone}
        </p>
        <p>
          {address.street}, {address.city}, {address.state} {address.zip}
        </p>
      </details>
      <details>
        <summary>Previous claims · {customer.previous_claims.length}</summary>
        {!customer.previous_claims.length && <p>No previous claims.</p>}
        {customer.previous_claims.map((c) => (
          <div key={c.claim_id}>
            <p>
              <code>{c.claim_id}</code> · {title(c.claim_type)} ·{" "}
              {title(c.outcome)} · {usd(c.amount_paid)} paid
            </p>
            <p>
              Incident {date(c.incident_date)} · Filed {date(c.filed_on)}
            </p>
            <p>{c.summary}</p>
          </div>
        ))}
      </details>
    </>
  );
}
