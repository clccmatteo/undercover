import { Timeline } from "./Timeline";
import { Records } from "./Records";
import type { Claim } from "./api";
import { State } from "./Queue";
import { date, title, usd } from "./format";
import { useRecord } from "./useRecord";
import { Decision } from "./Decision";

function Evidence({ claim }: { readonly claim: Claim }) {
  const opening =
    new Intl.Segmenter("en", { granularity: "sentence" })
      .segment(claim.story)
      .containing(0)?.segment ?? "";
  return (
    <div className="evidence">
      <h2>{claim.customer.name}</h2>
      <blockquote>“{opening.trim()}”</blockquote>
      <p>{claim.story.slice(opening.length)}</p>
      <h2>
        Documents <code>· {claim.documents.length}</code>
      </h2>
      {claim.documents.map((doc) => (
        <details key={doc.name}>
          <summary>{doc.name}</summary>
          <p className="plain">{doc.content}</p>
        </details>
      ))}
      <h2>Items claimed</h2>
      {claim.items.map((item) => (
        <div className="spread item" key={item.description}>
          <span>{item.description}</span>
          <span className="money">{usd(item.amount)}</span>
        </div>
      ))}
    </div>
  );
}

export function File({
  id,
  revision,
  onSigned,
}: {
  readonly id: string;
  readonly revision: number;
  readonly onSigned: () => void;
}) {
  const { data: claim, error } = useRecord(
    `claims/${encodeURIComponent(id)}`,
    revision,
  );
  return (
    <article tabIndex={-1} className="file" aria-label="Claim file">
      <a className="back" href="#/">
        ← Back to claims
      </a>
      {error && <p role="alert">Could not load this claim.</p>}
      {claim ? (
        <>
          <div className="spread heading">
            <div className="group">
              <code>{claim.claim_id}</code>
              {title(claim.claim_type)}
            </div>
            <span aria-live="polite">
              <State status={claim.status} />
            </span>
          </div>
          <div className="spread place">
            <h1>{claim.incident_location}</h1>
            <span>
              <span className="money">{usd(claim.amount_claimed)}</span> claimed
            </span>
          </div>
          <div className="group dates">
            <span>Incident {date(claim.incident_date)}</span>
            <span>Submitted {date(claim.submitted_on)}</span>
          </div>
          {claim.status === "in_progress" && claim.events.length > 0 && (
            <p className="current">
              Latest action · {claim.events.at(-1)?.message}
            </p>
          )}
          {claim.decision && <Decision claim={claim} onSigned={onSigned} />}
          <div className="review">
            <Timeline claim={claim} />
            <div>
              <Evidence claim={claim} />
              <Records claim={claim} />
            </div>
          </div>
        </>
      ) : (
        !error && <p>Loading claim…</p>
      )}
    </article>
  );
}
