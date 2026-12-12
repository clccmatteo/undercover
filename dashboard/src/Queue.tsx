import { useLayoutEffect, useRef, useState } from "react";
import type { ClaimSummary, Status } from "./api";
import { date, usd } from "./format";

const labels = {
  waiting: "Waiting",
  in_progress: "In progress",
  waiting_for_sign_off: "Waiting for sign-off",
  decided: "Decided",
};
export function State({ status }: { readonly status: Status }) {
  return (
    <span className="state">
      <span className={"marker " + status} />
      {labels[status]}
    </span>
  );
}
export function Queue({
  claims,
  selected,
  error,
}: {
  readonly claims: ClaimSummary[];
  readonly selected: string;
  readonly error: boolean;
}) {
  const [filtered, filter] = useState(false);
  const list = useRef<HTMLDivElement>(null);
  const position = useRef(0);
  const pending = claims.filter((c) => c.status === "waiting_for_sign_off");
  useLayoutEffect(() => {
    if (list.current) list.current.scrollTop = filtered ? 0 : position.current;
  }, [filtered]);
  return (
    <section className="queue" aria-label="Claim queue">
      <div className="spread heading">
        <h1>
          Claims <code>· {claims.length}</code>
        </h1>
        <button
          aria-pressed={filtered}
          onClick={() => {
            if (!filtered && list.current)
              position.current = list.current.scrollTop;
            filter(!filtered);
          }}
        >
          <span className="marker waiting_for_sign_off" />
          Waiting for sign-off <code>{pending.length}</code>
        </button>
      </div>
      <div className="list" ref={list}>
        {error && <p role="alert">Could not refresh claims. Retrying…</p>}
        {!claims.length && <p>No claims in the queue.</p>}
        {filtered && !pending.length && (
          <p>No payments are waiting for sign-off.</p>
        )}
        {(filtered ? pending : claims).map((c) => (
          <a
            key={c.claim_id}
            className="row"
            aria-current={c.claim_id === selected ? "page" : undefined}
            href={"#/claims/" + c.claim_id}
          >
            <strong>{c.incident_location}</strong>
            <time>{date(c.incident_date)}</time>
            <span className="group">
              <code>{c.claim_id}</code>
              <State status={c.status} />
            </span>
            <span className="money">{usd(c.amount_claimed)}</span>
          </a>
        ))}
      </div>
    </section>
  );
}
