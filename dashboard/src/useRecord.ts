import { useEffect, useState } from "react";
import {
  request,
  type Claim,
  type ClaimSummary,
  type Text,
  type Handler,
} from "./api";

interface Records {
  claims: ClaimSummary[];
  [path: `claims/${string}`]: Claim;
  handlers: Handler[];
  instructions: Text;
  "policy-wording": Text;
}

export function useRecord<Path extends keyof Records>(
  path: Path,
  revision = 0,
) {
  const [data, setData] = useState<Records[Path]>();
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    void request<Records[Path]>(path, { signal: controller.signal })
      .then((value) => {
        if (!controller.signal.aborted) {
          setData(value);
          setError(false);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => {
      controller.abort();
    };
  }, [path, revision]);
  return { data, error };
}
