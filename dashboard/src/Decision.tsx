import { useState, useRef } from "react";
import { request, type Claim } from "./api";
import { useRecord } from "./useRecord";
import { usd, timestamp } from "./format";

function focusHandler(node: HTMLSelectElement | null) {
  node?.focus();
}
function Review({
  id,
  amount,
  onSigned,
}: {
  readonly id: string;
  readonly amount: number;
  readonly onSigned: () => void;
}) {
  const [review, setReview] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const { data, error: failed } = useRecord("handlers");
  const button = useRef<HTMLButtonElement>(null);
  async function sign(handler: string) {
    setSending(true);
    try {
      await request<Claim>("claims/" + id + "/sign-off", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ handler_id: handler }),
      });
      onSigned();
    } catch {
      setError(
        "Could not confirm sign-off. Check the payment status before trying again.",
      );
      setSending(false);
    }
  }
  return review ? (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        const handler = new FormData(event.currentTarget).get("handler");
        if (typeof handler === "string") void sign(handler);
      }}
    >
      <label>
        Handler
        <select name="handler" required defaultValue="" ref={focusHandler}>
          <option value="" disabled>
            Choose a handler
          </option>
          {data
            ?.filter((h) => h.can_approve_over_limit)
            .map((h) => (
              <option key={h.handler_id} value={h.handler_id}>
                {h.name}
              </option>
            ))}
        </select>
      </label>
      <button className="primary" disabled={sending || !data}>
        Sign off {usd(amount)}
      </button>
      <button
        type="button"
        disabled={sending}
        onClick={() => {
          setReview(false);
          requestAnimationFrame(() => button.current?.focus());
        }}
      >
        Cancel
      </button>
      {(failed || error) && (
        <p role="alert">{failed ? "Could not load handlers." : error}</p>
      )}
    </form>
  ) : (
    <button
      className="primary"
      ref={button}
      onClick={() => {
        setReview(true);
      }}
    >
      Review payment
    </button>
  );
}
const headings = {
  approve: "Approved",
  decline: "Declined",
  refer: "Referred",
};
const payments = {
  none: "No payment",
  on_hold: "Payment on hold",
  due: "Not paid",
  paid: "Paid (simulated)",
};
export function Decision({
  claim,
  onSigned,
}: {
  readonly claim: Claim;
  readonly onSigned: () => void;
}) {
  const { data, error } = useRecord("policy-wording");
  const d = claim.decision;
  if (!d) return null;
  const section = data?.text
    .split(/^## /m)
    .find((s) => s.startsWith(String(d.policy_section) + "."));
  return (
    <section className="decision">
      <h2>
        {headings[d.outcome]} · {payments[claim.payment_status]}
      </h2>
      <p>{d.reason}</p>
      <details>
        <summary>Policy section {d.policy_section}</summary>
        <p className="plain">
          {error ? "Could not load policy wording." : section}
        </p>
      </details>
      <p>{d.calculation}</p>
      {d.outcome === "approve" && (
        <div className="spread">
          <strong>
            <span className="money">{usd(d.payout)}</span> approved
          </strong>
          {claim.payment_status === "on_hold" && (
            <Review id={claim.claim_id} amount={d.payout} onSigned={onSigned} />
          )}
        </div>
      )}
      {claim.sign_off && (
        <p>
          Signed off by {claim.sign_off.handler_name} ·{" "}
          {timestamp(claim.sign_off.signed_at)}
        </p>
      )}
      {claim.payment && (
        <p>
          Simulated payment · {usd(claim.payment.amount)} ·{" "}
          {timestamp(claim.payment.paid_at)}
        </p>
      )}
    </section>
  );
}
