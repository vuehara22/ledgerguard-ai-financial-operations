import { expect, test } from "@playwright/test";

test("dashboard renders computed invoice volume and activity", async ({ page }) => {
  const metrics = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/dashboard" && response.ok(),
  );

  await page.goto("/demo");
  const response = await metrics;
  const dashboard = await response.json();
  expect(dashboard.invoices_processed).toBeGreaterThanOrEqual(100);
  expect(Number(dashboard.invoice_volume)).toBeGreaterThan(0);
  expect(dashboard.activity.length).toBeGreaterThan(0);
  await expect(page.getByText(/invoices processed/i).first()).toBeVisible();
  await expect(page.getByText(/invoice volume/i).first()).toBeVisible();
  const visibleVolume = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" })
    .format(Number(dashboard.invoice_volume));
  await expect(page.getByText(visibleVolume, { exact: true })).toBeVisible();
});

test("guided audit connects extraction, matching, policy evidence, decision, and history", async ({ page }) => {
  await page.goto("/demo");
  await page.getByRole("button", { name: "Start Guided Demo" }).click();
  await page.getByRole("button", { name: "Open Sample Invoice" }).click();
  const extracted = page.waitForResponse((response) =>
    /\/samples\/[^/]+\/extract$/.test(new URL(response.url()).pathname) && response.ok(),
  );
  await page.getByRole("button", { name: "Extract Invoice Fields" }).click();
  expect((await (await extracted).json()).number).toBeTruthy();

  const auditResponse = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/audits/run" && response.ok(),
  );
  await page.getByRole("button", { name: "Run Financial Audit" }).click();
  const audit = await (await auditResponse).json();

  expect(audit.invoice.id).toBe("sample-risk");
  expect(audit.stages).toHaveLength(10);
  expect(audit.approval_id).toBeTruthy();
  expect(audit.findings.some((finding: { category: string }) =>
    /duplicate/i.test(finding.category),
  )).toBeTruthy();
  expect(audit.findings.some((finding: { category: string }) =>
    /bank|account/i.test(finding.category),
  )).toBeTruthy();
  await expect(page.getByRole("heading", { name: "Goods Receipt", exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Purchase Order", exact: true })).toBeVisible();

  const policyResponse = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/policies/search" && response.ok(),
  );
  await page.getByRole("button", { name: "Find Policy Evidence" }).click();
  const policy = await (await policyResponse).json();
  expect(policy.abstained).toBe(false);
  expect(policy.results.length).toBeGreaterThan(0);
  await page.getByRole("button", { name: "Review Approval" }).click();
  await expect(page.getByRole("button", { name: "Approve", exact: true })).toBeDisabled();
  await page.getByRole("button", { name: "Escalate", exact: true }).click();
  await page.getByRole("textbox", { name: "Decision reason" }).fill(
    "Independently verify the changed synthetic remittance reference.",
  );

  const decisionResponse = page.waitForResponse((response) =>
    /\/approvals\/[^/]+\/decision$/.test(new URL(response.url()).pathname) && response.ok(),
  );
  await page.getByRole("button", { name: "Submit Decision" }).click();
  expect(await (await decisionResponse).json()).toMatchObject({ state: "Escalated" });

  const eventsResponse = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/audit-events" && response.ok(),
  );
  await page.getByRole("button", { name: "View Audit Trail" }).click();
  const events = await (await eventsResponse).json();
  expect(events.some((event: { invoice_id: string; new_state: string }) =>
    event.invoice_id === "sample-risk" && /escalated/i.test(event.new_state),
  )).toBeTruthy();
  await expect(page.getByText("Independently verify the changed synthetic remittance reference.", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "View Business Impact" }).click();
  await expect(page.getByText(/payback/i).first()).toBeVisible();
  await expect(page.getByText("$188,400.00", { exact: true })).toBeVisible();
  await page.getByRole("spinbutton", { name: "Monthly invoice volume" }).fill("100");
  await expect(page.getByText("1,200 invoices", { exact: true })).toBeVisible();
  await page.getByRole("spinbutton", { name: "Monthly invoice volume" }).fill("0");
  await expect(page.getByText("No payback at this benefit", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Sandbox", exact: true }).click();
  const resetResponse = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/demo/reset" && response.ok(),
  );
  await page.getByRole("button", { name: "Reset Demo", exact: true }).click();
  expect(await (await resetResponse).json()).toMatchObject({ status: "reset" });
  await expect(page.getByRole("heading", { name: "Financial Operations Overview" })).toBeVisible();
});

test("dashboard makes a failed backend request visible", async ({ page }) => {
  await page.route("**/api/v1/dashboard", (route) =>
    route.fulfill({ status: 503, json: { detail: "Dashboard temporarily unavailable" } }),
  );
  await page.goto("/demo");
  await expect(page.getByRole("alert").filter({ hasText: "Dashboard temporarily unavailable" })).toBeVisible();
});

test("invoice inbox opens a clean invoice and reconciles the three records", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Launch Interactive Demo" }).first().click();
  const invoicesResponse = page.waitForResponse((response) =>
    new URL(response.url()).pathname === "/api/v1/invoices" && response.ok(),
  );
  await page.getByRole("link", { name: "Invoice Inbox", exact: true }).click();
  const invoices: { id: string; number: string }[] = await (await invoicesResponse).json();
  const clean = invoices.find((invoice) => invoice.id === "sample-clean");
  expect(clean).toBeDefined();
  await page.getByRole("button", { name: `Open ${clean?.number}`, exact: true }).click();
  await expect(page.getByRole("heading", { name: "Three-way comparison" })).toBeVisible();

  const response = page.waitForResponse((result) =>
    new URL(result.url()).pathname === "/api/v1/audits/run" && result.ok(),
  );
  await page.getByRole("button", { name: "Run Financial Audit", exact: true }).click();
  const audit = await (await response).json();
  expect(audit).toMatchObject({ status: "Matched", findings: [], discrepancies: [], approval_id: null });
  await expect(page.getByText("No findings to display.", { exact: true })).toBeVisible();
});
