import { useState, useEffect } from "react";

import { Queue } from "./Queue";
import { File } from "./File";
import { useRecord } from "./useRecord";
import "./theme.css";
import "./app.css";

function Instructions({ back }: { readonly back: string }) {
  const instructions = useRecord("instructions");
  const wording = useRecord("policy-wording");
  return (
    <article className="instructions" tabIndex={-1}>
      <a href={back}>← Back to claims</a>
      <h1>Agent instructions</h1>
      <p className="plain">
        {instructions.error
          ? "Could not load instructions."
          : (instructions.data?.text ?? "Loading instructions…")}
      </p>
      <h2>Policy wording</h2>
      <p className="plain">
        {wording.error ? "Could not load policy wording." : wording.data?.text}
      </p>
    </article>
  );
}

export function App() {
  const [route, navigate] = useState(location.hash);
  const [back, setBack] = useState(
    location.hash === "#/instructions" ? "#/" : location.hash || "#/",
  );
  const [revision, refresh] = useState(0);
  const { data, error } = useRecord("claims", revision);
  const instructions = route === "#/instructions";
  const id = (instructions ? back : route).split("/").at(2);
  const selected = id ?? data?.at(0)?.claim_id;
  useEffect(() => {
    function change() {
      const next = location.hash;
      navigate(next);
      if (next !== "#/instructions") setBack(next || "#/");
    }
    window.addEventListener("hashchange", change);
    return () => {
      window.removeEventListener("hashchange", change);
    };
  }, []);
  useEffect(() => {
    if (route === "#/instructions")
      document.querySelector<HTMLElement>(".instructions")?.focus();
    else if (id) document.querySelector<HTMLElement>(".file")?.focus();
  }, [id, route]);
  return (
    <>
      <header>
        <div className="brand">
          <svg
            aria-hidden="true"
            width="32"
            height="32"
            viewBox="0 0 32 32"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M16 3v22a4 4 0 0 1-8 0" />
            <path
              fill="var(--green)"
              d="M2 18a14 14 0 0 1 28 0q-4-4-9 0-5-4-10 0-5-4-9 0Z"
            />
            <path d="M11 18Q11 8 16 4q5 4 5 14" />
          </svg>
          UnderCover
        </div>
        <nav>
          <a href="#/" aria-current={instructions ? undefined : "page"}>
            Claims
          </a>
          <a
            href="#/instructions"
            aria-current={instructions ? "page" : undefined}
          >
            Agent instructions
          </a>
        </nav>
      </header>
      <main>
        <div
          hidden={instructions}
          className={id ? "workspace open" : "workspace"}
        >
          {data ? (
            <Queue claims={data} selected={selected ?? ""} error={error} />
          ) : (
            <p>{error ? "Could not load claims." : "Loading claims…"}</p>
          )}
          {selected && (
            <File
              key={selected}
              id={selected}
              revision={revision}
              onSigned={() => {
                refresh((r) => r + 1);
              }}
            />
          )}
        </div>
        {instructions && <Instructions back={back} />}
      </main>
    </>
  );
}
