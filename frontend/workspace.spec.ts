import { test, expect } from "@playwright/test";
test("draft, export, review, chat", async ({ page }) => {
  await page.goto(process.env.TEST_BASE_URL ?? "http://127.0.0.1:8765");
  await page.locator("select").selectOption("rti_application");
  for (const input of await page
    .locator("form input:visible, form textarea:visible")
    .all())
    await input.fill("Fictional example");
  await page.getByText("Prepare preview →").click();
  await expect(page.getByLabel("Draft preview")).toHaveValue(/RTI Application/);
  await expect(page.getByText("Download DOCX ↓")).toBeDisabled();
  await page.getByLabel("I reviewed the facts", { exact: false }).check();
  const downloaded = page.waitForEvent("download");
  await page.getByText("Download DOCX ↓").click();
  const file = await downloaded;
  await page.getByRole("button", { name: "Review", exact: true }).click();
  await page.locator("[type=file]").setInputFiles({
    name: "sample.docx",
    mimeType: "application/octet-stream",
    buffer: await (
      await import("node:fs/promises")
    ).readFile(await file.path()),
  });
  await expect(page.getByLabel("Corrected text")).toHaveValue(
    /RTI Application/,
  );
  await page.getByRole("checkbox").check();
  const pdf = page.waitForEvent("download");
  await page.getByText("Download PDF ↓").click();
  expect((await pdf).suggestedFilename()).toContain(".pdf");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await page.getByLabel("Your question").fill("NALSA helpline");
  await page.getByText("Ask a question →").click();
  await expect(page.locator("pre")).toContainText("15100");
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(() => document.body.scrollWidth <= innerWidth),
  ).toBeTruthy();
});
test("Gemini wording is opt-in and reviewable", async ({ page }) => {
  let calls = 0;
  await page.route("**/api/v1/provider", (route) =>
    route.fulfill({ json: { provider: "Gemini" } }),
  );
  await page.route("**/api/v1/documents/wording", (route) => {
    calls++;
    return route.fulfill({ json: { suggestion: "I paid 20." } });
  });
  await page.goto(process.env.TEST_BASE_URL ?? "http://127.0.0.1:8765");
  await page.locator("select").selectOption("affidavit");
  const input = page.getByLabel("Statements of fact");
  await input.fill("Paid 20.");
  await page.getByText("Improve wording with Gemini").click();
  expect(calls).toBe(0);
  await page.getByText("Send passage to Gemini").click();
  await expect(page.getByText("Accept wording")).toBeVisible();
  await expect(input).toHaveValue("Paid 20.");
  await page.getByText("Accept wording").click();
  await expect(input).toHaveValue("I paid 20.");
  expect(calls).toBe(1);
});
test("salary calculation preserves paise and handles two months", async ({
  page,
}) => {
  await page.goto(process.env.TEST_BASE_URL ?? "http://127.0.0.1:8765");
  await page.locator("select").selectOption("salary_notice");
  await page.getByText("Calculate unpaid salary · optional").click();
  await page.getByText("Add month").click();
  for (const [i, m] of ["2026-01", "2026-02"].entries()) {
    await page.locator("input[type=month]").nth(i).fill(m);
    await page.getByLabel("Salary due").nth(i).fill("30000.15");
    await page
      .getByLabel("Amount paid")
      .nth(i)
      .fill(i ? "0" : "10000.10");
  }
  await page.getByText("Apply calculation").click();
  await expect(page.getByLabel("Amount outstanding")).toHaveValue(
    "INR 50000.20",
  );
});

test("consumer question gives specific official provisions without AI", async ({
  page,
}) => {
  await page.goto(process.env.TEST_BASE_URL ?? "http://127.0.0.1:8765");
  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await page.getByText("Try a sample question").click();
  await page.getByRole("button", { name: /An online seller/ }).click();
  await page.getByText("Ask a question →").click();
  await expect(page.getByRole("link", { name: /Rule 6/ })).toHaveAttribute(
    "href",
    /^https:\/\/consumeraffairs.gov.in\//,
  );
  await expect(page.getByText("What to clarify")).toBeVisible();
  await expect(page.getByText("Practical next steps")).toBeVisible();
});

test("review type switch preserves draft state, voting works, and no favicon 404", async ({
  page,
}) => {
  const notFoundUrls: string[] = [];
  page.on("response", (res) => {
    if (res.status() === 404) notFoundUrls.push(res.url());
  });
  await page.goto(process.env.TEST_BASE_URL ?? "http://127.0.0.1:8765");
  await page.getByLabel("Date", { exact: true }).fill("20-12-2026");
  await page.getByRole("button", { name: "Review", exact: true }).click();
  await page.locator("select").selectOption("affidavit");
  await page.getByRole("button", { name: "Draft", exact: true }).click();
  await expect(page.getByLabel("Date", { exact: true })).toHaveValue("20-12-2026");

  await page.getByRole("button", { name: "Ask", exact: true }).click();
  await page.getByLabel("Your question").fill("My employer in Delhi withheld my salary");
  await page.getByText("Ask a question →").click();
  await expect(page.getByLabel("Active case context")).toContainText("Delhi");
  await page.getByRole("button", { name: "Helpful" }).click();
  await expect(page.getByRole("button", { name: "Helpful" })).toBeDisabled();
  expect(notFoundUrls.filter((u) => u.includes("favicon"))).toEqual([]);
});

