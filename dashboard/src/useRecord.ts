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
    let pending = false;
    const controller = new AbortController();
    async function read() {
      if (pending) return;
      pending = true;
      try {
        const value = await request<Records[Path]>(path, {
          signal: controller.signal,
        });
        if (!controller.signal.aborted) {
          setData(value);
          setError(false);
        }
      } catch {
        if (!controller.signal.aborted) setError(true);
      } finally {
        pending = false;
      }
    }
    const live = path === "claims" || path.startsWith("claims/");
    let timer: number | undefined;
    function sync() {
      window.clearInterval(timer);
      if (!live || !document.hidden) void read();
      if (live && !document.hidden)
        timer = window.setInterval(() => {
          void read();
        }, 2000);
    }
    sync();
    if (live) document.addEventListener("visibilitychange", sync);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      document.removeEventListener("visibilitychange", sync);
    };
  }, [path, revision]);
  return { data, error };
}
