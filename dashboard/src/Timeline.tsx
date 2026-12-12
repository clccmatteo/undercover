import { useState } from "react";
import type { Claim } from "./api";
import { timestamp } from "./format";

export function Timeline({ claim }: { readonly claim: Claim }) {
  const [expanded, setExpanded] = useState(() => window.innerWidth >= 1280);
  const latest = claim.events.at(-1);
  if (!latest) return null;
  return (
    <aside aria-label="Claim activity">
      <button
        aria-expanded={expanded}
        onClick={() => {
          setExpanded(!expanded);
        }}
      >
        <span>{expanded ? "Hide activity" : "Show activity"}</span>
        {!expanded && claim.status !== "in_progress" && (
          <span className="latest">{latest.message}</span>
        )}
      </button>
      {expanded && (
        <ol>
          {claim.events.map((event) => (
            <li
              key={event.event_id}
              className={event === latest ? claim.status : ""}
            >
              <time
                dateTime={event.created_at}
                title={timestamp(event.created_at)}
              >
                {new Date(event.created_at).toLocaleTimeString("en-US", {
                  hour12: false,
                })}
              </time>
              <span>{event.message}</span>
            </li>
          ))}
        </ol>
      )}
    </aside>
  );
}
