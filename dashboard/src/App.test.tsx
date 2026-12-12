import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import claims from "../../data/claims.json";
import policies from "../../data/policies.json";
import customers from "../../data/customers.json";
import plans from "../../data/plans.json";
import type { Claim, ClaimSummary } from "./api";
import { App } from "./App";

const rome: Claim = {
  ...claims[0],
  status: "waiting",
  customer: customers[0],
  policy: policies[0],
  plan: plans.plans[1],
  add_ons: [],
  payment: null,
  sign_off: null,
  decision: null,
  payment_status: "none",
  events: [],
};
const pending: Claim = {
  ...rome,
  ...claims[2],
  customer: customers[2],
  policy: policies[2],
  status: "waiting_for_sign_off",
  payment_status: "on_hold",
  decision: {
    outcome: "approve",
    payout: 1000.01,
    policy_section: 7,
    reason: "Synthetic approval.",
    calculation: "Test payout.",
    decided_at: "2026-07-07T10:00:00Z",
  },
};
const routes = (claim: Claim) => ({
  claims: [claim],
  ["claims/" + claim.claim_id]: claim,
  handlers: [
    { handler_id: "1", name: "Dana", can_approve_over_limit: true },
    { handler_id: "2", name: "Lee", can_approve_over_limit: false },
  ],
  "policy-wording": {
    text: "## 7. Emergency Medical\nCovered expenses.\n## 8. Add-ons",
  },
  instructions: { text: "Read the records.\nCheck the policy." },
});
function setup(responses: Record<string, unknown>) {
  const fetchMock = vi.fn((url: string, options?: RequestInit) => {
    const data = responses[url.slice(5)];
    return Promise.resolve(
      data === undefined || options?.method === "POST"
        ? Response.json({ detail: "Unavailable" }, { status: 409 })
        : Response.json(data),
    );
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);
  return fetchMock;
}
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  history.replaceState(null, "", "/");
});
it("reports loading and failure", async () => {
  setup({});
  expect(screen.getByText("Loading claims…")).toBeDefined();
  expect(await screen.findByText("Could not load claims.")).toBeDefined();
});
it("explains an empty queue", async () => {
  setup({ claims: [] });
  expect(await screen.findByText("No claims in the queue.")).toBeDefined();
});
it("shows all states, US dollars and a reversible filter", async () => {
  const rows: ClaimSummary[] = [
    rome,
    { ...claims[1], status: "in_progress", amount_claimed: 1250 },
    pending,
    { ...claims[3], status: "decided" },
  ];
  setup({ ...routes(rome), claims: rows });
  expect(await screen.findByText("Maya Patel")).toBeDefined();
  expect(screen.getAllByText("Waiting")).toHaveLength(2);
  expect(screen.getByText("In progress")).toBeDefined();
  expect(screen.getByText("Decided")).toBeDefined();
  expect(screen.getByText("$1,250.00")).toBeDefined();
  const filter = screen.getByRole("button", { name: /Waiting for sign-off 1/ });
  fireEvent.click(filter);
  expect(screen.queryByText("In progress")).toBeNull();
  expect(screen.getByText("Lisbon, Portugal")).toBeDefined();
  fireEvent.click(filter);
  expect(screen.getByText("In progress")).toBeDefined();
});
it("keeps the hold after a failed sign-off and returns focus on cancel", async () => {
  const fetchMock = setup(routes(pending));
  fireEvent.click(await screen.findByText("Review payment"));
  const select = screen.getByRole("combobox");
  expect(await screen.findByText("Dana")).toBeDefined();
  expect(screen.queryByText("Lee")).toBeNull();
  fireEvent.change(select, { target: { value: "1" } });
  const button = screen.getByText("Sign off $1,000.01");
  fireEvent.click(button);
  expect(button.hasAttribute("disabled")).toBe(true);
  expect(await screen.findByRole("alert")).toBeDefined();
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/claims/CLM-1003/sign-off",
    expect.objectContaining({ method: "POST", body: '{"handler_id":"1"}' }),
  );
  expect(screen.getByText("Approved · Payment on hold")).toBeDefined();
  fireEvent.click(screen.getByText("Cancel"));
  await waitFor(() => {
    expect(document.activeElement).toBe(screen.getByText("Review payment"));
  });
});
it("shows the signed receipt when the payment leaves the filter", async () => {
  const responses = routes(pending);
  const mock = setup(responses);
  fireEvent.click(await screen.findByText("Review payment"));
  await screen.findByText("Dana");
  fireEvent.click(
    screen.getByRole("button", { name: /Waiting for sign-off 1/ }),
  );
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "1" } });
  const time = "2026-07-08T10:00:00Z";
  const paid: Claim = {
    ...pending,
    status: "decided",
    payment_status: "paid",
    payment: { amount: 1000.01, paid_at: time },
    sign_off: { handler_id: "1", handler_name: "Dana", signed_at: time },
  };
  Object.assign(responses, routes(paid));
  mock.mockResolvedValueOnce(Response.json(paid));
  fireEvent.click(screen.getByText("Sign off $1,000.01"));
  expect(await screen.findByText(/Signed off by Dana/)).toBeDefined();
  expect(screen.getByText(/No payments are waiting/)).toBeDefined();
  expect(screen.queryByText("Review payment")).toBeNull();
});
it("opens the read-only instructions with the wording", async () => {
  history.replaceState(null, "", "#/instructions");
  setup(routes(rome));
  expect(await screen.findByText(/Check the policy/)).toBeDefined();
  expect(screen.getByText(/Covered expenses/)).toBeDefined();
  expect(screen.queryByRole("textbox")).toBeNull();
});

it("refreshes the file and queue only while visible, retaining open evidence", async () => {
  const responses = routes(rome);
  const mock = setup(responses);
  const receipt = await screen.findByText("Hotel receipt");
  fireEvent.click(receipt);
  const updated: Claim = {
    ...rome,
    status: "in_progress",
    events: [
      {
        event_id: 1,
        kind: "started",
        created_at: "2026-07-07T10:00:00Z",
        message: "Started the claim",
      },
    ],
  };
  Object.assign(responses, routes(updated));
  const hidden = vi.spyOn(document, "hidden", "get").mockReturnValue(true);
  try {
    fireEvent(document, new Event("visibilitychange"));
    const count = mock.mock.calls.length;
    vi.useFakeTimers();
    await vi.advanceTimersByTimeAsync(4000);
    expect(mock).toHaveBeenCalledTimes(count);
    hidden.mockReturnValue(false);
    fireEvent(document, new Event("visibilitychange"));
    await vi.advanceTimersByTimeAsync(2000);
    expect(mock).toHaveBeenCalledTimes(count + 4);
  } finally {
    vi.useRealTimers();
    hidden.mockRestore();
  }
  expect(await screen.findAllByText("In progress")).toHaveLength(2);
  expect(receipt.closest("details")?.open).toBe(true);
  fireEvent.click(screen.getByText("Show activity"));
  expect(screen.getAllByRole("listitem")).toHaveLength(1);
});
it("distinguishes an unpaid approval from a hold", async () => {
  setup(routes({ ...pending, status: "decided", payment_status: "due" }));
  expect(await screen.findByText("Approved · Not paid")).toBeDefined();
  expect(screen.queryByText("Review payment")).toBeNull();
});
