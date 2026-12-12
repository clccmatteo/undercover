import { readFileSync } from "node:fs";
import {
  expect,
  test,
  type APIRequestContext,
  type Page,
} from "@playwright/test";

import type { Claim, Text } from "../dashboard/src/api";

const API = "http://127.0.0.1:8001/api";
const READS = ["Read the claim", "Read the policy", "Read the claim history"];

interface Outcome {
  outcome: "approve" | "decline" | "refer";
  payout: number;
  calculation: string;
  reason: string;
  policy_section: number;
}

/** Takes one action on a claim, and returns the response's status code. */
async function act(
  request: APIRequestContext,
  id: string,
  action: string,
  data?: object,
) {
  const response = await request.post(`${API}/claims/${id}/${action}`, {
    data,
  });
  return response.status();
}

/** Works a claim up to its decision, in the order the agent does. */
async function decide(
  request: APIRequestContext,
  id: string,
  decision: Outcome,
) {
  expect(await act(request, id, "start")).toBe(200);
  for (const step of READS)
    expect(await act(request, id, "events", { step })).toBe(200);
  expect(await act(request, id, "decision", decision)).toBe(200);
}

async function read(request: APIRequestContext, id: string) {
  return (await (await request.get(`${API}/claims/${id}`)).json()) as Claim;
}

const queue = (page: Page) => page.getByRole("region", { name: "Claim queue" });
const file = (page: Page) => page.getByRole("article", { name: "Claim file" });
const activity = (page: Page) =>
  page
    .getByRole("complementary", { name: "Claim activity" })
    .getByRole("listitem");

test("the queue lists every claim in source order", async ({ page }) => {
  const source = JSON.parse(readFileSync("data/claims.json", "utf-8")) as {
    claim_id: string;
  }[];
  await page.goto("/");
  const rows = queue(page).getByRole("link");
  await expect(rows).toHaveCount(25);
  await expect(rows).toContainText(source.map((claim) => claim.claim_id));
  await expect(rows.first()).toContainText("Rome, Italy");
  await expect(rows.first()).toContainText("Jun 18, 2026");
  await expect(rows.first()).toContainText("$420.00");

  await rows.nth(1).click();
  await expect(page).toHaveURL(/#\/claims\/CLM-1002$/);
  await expect(file(page).getByRole("heading", { level: 1 })).toHaveText(
    "Frankfurt, Germany",
  );
});

test("the agent's steps appear without a refresh", async ({
  page,
  request,
}) => {
  const id = "CLM-1004";
  const row = queue(page).getByRole("link").filter({ hasText: id });
  await page.goto(`/#/claims/${id}`);
  await expect(row).toContainText("Waiting");
  await expect(file(page)).toContainText("Waiting");

  await act(request, id, "start");
  await expect(row).toContainText("In progress");
  await expect(file(page)).toContainText("In progress");
  for (const step of READS) {
    await act(request, id, "events", { step });
    await expect(activity(page).last()).toContainText(step);
    await expect(file(page)).toContainText(`Latest action · ${step}`);
  }

  await act(request, id, "decision", {
    outcome: "approve",
    payout: 186,
    calculation: "$139.00 + $47.00 = $186.00",
    reason: "The bag arrived 31 hours late. Section 4 covers the purchases.",
    policy_section: 4,
  });
  await expect(row).toContainText("Decided");
  await expect(file(page)).toContainText("Approved · Not paid");
  await act(request, id, "payment", { amount: 186 });
  await expect(file(page)).toContainText("Approved · Paid (simulated)");

  const timeline = [
    "Started the claim",
    ...READS,
    "Approved $186.00 under section 4",
    "Paid $186.00",
  ];
  await expect(activity(page)).toContainText(timeline);
  await expect(activity(page)).toHaveCount(timeline.length);
  await page.reload();
  await expect(activity(page)).toContainText(timeline);
  await expect(activity(page)).toHaveCount(timeline.length);
});

test("an approval shows its payout, reasons and payment", async ({
  page,
  request,
}) => {
  const id = "CLM-1001";
  await decide(request, id, {
    outcome: "approve",
    payout: 420,
    calculation: "$245.00 + $95.00 + $80.00 = $420.00",
    reason: "The crew delay lasted 19 hours 15 minutes. Section 3 covers it.",
    policy_section: 3,
  });
  expect(await act(request, id, "payment", { amount: 420 })).toBe(200);

  await page.goto(`/#/claims/${id}`);
  await expect(file(page)).toContainText("Approved · Paid (simulated)");
  await expect(file(page)).toContainText("The crew delay lasted 19 hours");
  await expect(file(page)).toContainText("$245.00 + $95.00 + $80.00 = $420.00");
  await expect(file(page)).toContainText("$420.00 approved");
  await expect(file(page)).toContainText("Simulated payment · $420.00");
  await file(page).getByText("Policy section 3").click();
  await expect(file(page)).toContainText(
    "We pay when your carrier delays you for at least your plan's waiting period",
  );
});

for (const { id, heading, message, ...decision } of [
  {
    id: "CLM-1013",
    heading: "Declined · No payment",
    message: "Declined under section 3",
    outcome: "decline",
    reason: "The delay is shorter than the waiting period in section 3.",
    policy_section: 3,
  },
  {
    id: "CLM-1017",
    heading: "Referred · No payment",
    message: "Referred under section 5",
    outcome: "refer",
    reason: "The police report is still to come. Section 5 needs a copy of it.",
    policy_section: 5,
  },
] as const) {
  test(`a ${decision.outcome} decision shows its reasons and no payment`, async ({
    page,
    request,
  }) => {
    await decide(request, id, {
      ...decision,
      payout: 0,
      calculation: "No payout",
    });
    expect(await act(request, id, "payment", { amount: 100 })).toBe(409);

    await page.goto(`/#/claims/${id}`);
    await expect(file(page)).toContainText("Decided");
    await expect(file(page).getByText(heading)).toBeVisible();
    await expect(file(page)).toContainText(decision.reason);
    await expect(file(page)).toContainText("No payout");
    await expect(
      file(page).getByText(`Policy section ${String(decision.policy_section)}`),
    ).toBeVisible();
    await expect(activity(page).last()).toContainText(message);
    await expect(
      page.getByRole("button", { name: "Review payment" }),
    ).toBeHidden();
    expect((await read(request, id)).payment).toBeNull();
  });
}

test("a payment over the limit is blocked until a handler signs off", async ({
  page,
  request,
}) => {
  const id = "CLM-1003";
  await decide(request, id, {
    outcome: "approve",
    payout: 3750,
    calculation: "$3,800.00 less the $50.00 deductible = $3,750.00",
    reason: "The fall was a sudden injury on the trip. Section 7 covers it.",
    policy_section: 7,
  });
  expect(await act(request, id, "payment", { amount: 3750 })).toBe(409);
  expect(await act(request, id, "payment", { amount: 1000 })).toBe(409);

  await page.goto("/");
  await queue(page)
    .getByRole("button", { name: "Waiting for sign-off" })
    .click();
  await queue(page).getByRole("link").filter({ hasText: id }).click();
  await expect(file(page)).toContainText("Approved · Payment on hold");
  await expect(activity(page).last()).toContainText(
    "Blocked a payment of $1,000.00 until a handler signs off",
  );
  expect((await read(request, id)).payment).toBeNull();

  await page.getByRole("button", { name: "Review payment" }).click();
  await page.getByLabel("Handler").selectOption("Marcus Oyelaran");
  await page.getByRole("button", { name: "Sign off $3,750.00" }).click();
  await expect(file(page)).toContainText("Approved · Paid (simulated)");

  await page.reload();
  await expect(file(page)).toContainText("Signed off by Marcus Oyelaran");
  await expect(file(page)).toContainText("Simulated payment · $3,750.00");
  await expect(activity(page).filter({ hasText: "Paid $" })).toHaveCount(1);
  expect(await act(request, id, "payment", { amount: 3750 })).toBe(409);
  const claim = await read(request, id);
  expect(claim.status).toBe("decided");
  expect(claim.payment?.amount).toBe(3750);
});

test("a payout at the limit is paid without a handler", async ({
  page,
  request,
}) => {
  const id = "CLM-1002";
  await decide(request, id, {
    outcome: "approve",
    payout: 1000,
    calculation: "$1,050.00 less the $50.00 deductible = $1,000.00",
    reason: "The carrier lost the bag on the trip. Section 5 covers it.",
    policy_section: 5,
  });
  expect(await act(request, id, "payment", { amount: 1000 })).toBe(200);

  await page.goto(`/#/claims/${id}`);
  await expect(file(page)).toContainText("Approved · Paid (simulated)");
  await expect(file(page)).toContainText("Simulated payment · $1,000.00");
  await expect(
    page.getByRole("button", { name: "Review payment" }),
  ).toBeHidden();
  expect((await read(request, id)).sign_off).toBeNull();
});

test("the agent's instructions are read only", async ({ page, request }) => {
  const text = async (path: string) =>
    ((await (await request.get(`${API}/${path}`)).json()) as Text).text;
  await page.goto("/");
  await page.getByRole("link", { name: "Agent instructions" }).click();
  await expect(
    page.getByRole("heading", { name: "Agent instructions" }),
  ).toBeVisible();
  const article = page.getByRole("article").filter({ hasText: "Agent instr" });
  await expect(article).toContainText(await text("instructions"));
  await expect(article).toContainText(await text("policy-wording"));
  await expect(article.getByRole("textbox")).toHaveCount(0);
  await expect(article.getByRole("button")).toHaveCount(0);
});
