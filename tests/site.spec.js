import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const fakeKey = "test-only-not-a-real-key";
const providerURL = "https://openrouter.ai/api/v1/chat/completions";

async function configureModel(page) {
  await page.locator("#provider").selectOption("openrouter");
  await expect(page.locator("#baseUrl")).toHaveValue(
    "https://openrouter.ai/api/v1",
  );
  await page.locator("#apiKey").fill(fakeKey);
  await page.getByRole("button", { name: "Save connection" }).click();
  await expect(page.locator("#connText")).toHaveText("Model configured");
}

test("the drink menu loads local assets without runtime errors", async ({
  page,
}) => {
  const errors = [];
  const missing = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "warning") errors.push(message.text());
  });
  page.on("response", (response) => {
    if (response.status() >= 400) missing.push(response.url());
  });
  await page.goto("/");
  await page.evaluate(() => document.fonts.ready);
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Iced Matcha",
  );
  await expect(page.locator("#glassImg")).toBeVisible();
  await expect
    .poll(() =>
      page
        .locator("#glassImg")
        .evaluate((image) => image.complete && image.naturalWidth > 0),
    )
    .toBe(true);
  expect(errors).toEqual([]);
  expect(missing).toEqual([]);
});

test("drinks switch with arrows, tabs and keyboard", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("#drinkName")).toHaveText("Iced Matcha");
  await page.getByRole("button", { name: "Next drink" }).click();
  await expect(page.locator("#drinkName")).toHaveText("Hojicha Latte");
  await expect(page.locator("#drinkTag")).toHaveText("HOT");
  await page.keyboard.press("ArrowRight");
  await expect(page.locator("#drinkName")).toHaveText("Yuzu Sencha Tonic");
  await page.keyboard.press("ArrowLeft");
  await expect(page.locator("#drinkName")).toHaveText("Hojicha Latte");
  await page.getByRole("button", { name: "Matcha" }).click();
  await expect(page.locator("#drinkName")).toHaveText("Iced Matcha");
  await expect(page.locator(".tab").first()).toHaveAttribute(
    "aria-current",
    "true",
  );
});

test("the order dialog runs customize, review, pay, print and tear", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Make it yours" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.locator("#dialogTitle")).toHaveText("Make it yours");
  await page.locator(".extra[value='Vanilla']").check();
  await page.getByRole("button", { name: "Increase quantity" }).click();
  await expect(page.locator("#reviewTotal")).toHaveText("€11.60");
  await page.getByRole("button", { name: /Review order/ }).click();
  await expect(page.locator("#sumTotal")).toHaveText("€11.60");
  await expect(page.locator("#sumLines")).toContainText("Vanilla");
  await page.getByRole("button", { name: "Pay", exact: true }).click();
  await expect(page.locator("#lcdText")).toContainText("PAID");
  await page.getByRole("button", { name: "ENTER" }).click();
  await expect(page.locator("#lcdText")).toContainText("READY / TEAR HERE");
  await page.getByRole("button", { name: "ENTER" }).click();
  await expect(page.locator("#lcdText")).toContainText("DONE / THANKS");
  await page.getByRole("button", { name: "Back to the menu" }).click();
  await expect(page.getByRole("dialog")).not.toBeVisible();
});

test("layouts stay inside the viewport from small phones to desktop", async ({
  page,
}) => {
  for (const file of ["/", "/chat.html"]) {
    await page.goto(file);
    for (const width of [320, 390, 650, 768, 1024, 1440]) {
      await page.setViewportSize({ width, height: 900 });
      await page.evaluate(async () => {
        await document.fonts.ready;
        await new Promise((resolve) =>
          requestAnimationFrame(() => requestAnimationFrame(resolve)),
        );
      });
      const size = await page.evaluate(() => ({
        actual: document.documentElement.scrollWidth,
        expected: innerWidth,
      }));
      expect(size.actual, `${file} at ${width}px`).toBeLessThanOrEqual(
        size.expected,
      );
    }
  }
});

test("the colour theme persists on the chat page", async ({ page }) => {
  await page.goto("/chat.html");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByRole("button", { name: "Switch to dark mode" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.getByRole("button", { name: "Switch to light mode" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
});

test("the assistant keeps the draft when no key is configured", async ({
  page,
}) => {
  const posts = [];
  page.on("request", (request) => {
    if (request.method() === "POST") posts.push(request.url());
  });
  await page.goto("/chat.html");
  await page
    .getByRole("button", { name: "Let’s plan a one-minute reel." })
    .click();
  const draft = await page.locator("#input").inputValue();
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.locator("#status")).toContainText("Add a key first");
  await expect(page.locator("#input")).toHaveValue(draft);
  await expect(page.locator("#apiKey")).toBeFocused();
  expect(posts).toEqual([]);
});

test("the assistant configures a model, renders a mocked stream and forgets its key", async ({
  page,
}) => {
  let payload;
  await page.route(providerURL, async (route) => {
    expect(route.request().headers().authorization).toBe("Bearer " + fakeKey);
    payload = route.request().postDataJSON();
    await route.fulfill({
      status: 200,
      contentType: "text/event-stream",
      headers: { "access-control-allow-origin": "*" },
      body: 'data: {"choices":[{"delta":{"content":"A **clear brief** helps.\\n\\n"}}]}\n\ndata: {"choices":[{"delta":{"content":"Share your idea and deadline. <script>window.bad = true</script>"}}]}\n\ndata: [DONE]',
    });
  });
  await page.goto("/chat.html");
  await configureModel(page);
  await page.reload();
  await expect(page.locator("#apiKey")).toHaveValue(fakeKey);
  await page.locator("#input").fill("Help me shape a brief.");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.locator("#status")).toContainText("Reply from");
  await expect(page.locator("#turnCount")).toHaveText("2 messages");
  await expect(page.locator(".msg--ai strong")).toHaveText("clear brief");
  await expect(page.locator(".msg--ai")).toContainText(
    "<script>window.bad = true</script>",
  );
  expect(await page.evaluate(() => window.bad)).toBeUndefined();
  expect(payload.messages.at(-1).content).toBe("Help me shape a brief.");
  await page.getByRole("button", { name: "New chat" }).click();
  await expect(page.locator("#turnCount")).toHaveText("0 messages");
  await expect(page.locator("#logEmpty")).toBeVisible();
  await page.getByRole("button", { name: "Forget key" }).click();
  await expect(page.locator("#apiKey")).toHaveValue("");
  expect(
    await page.evaluate(
      () => JSON.parse(localStorage.getItem("nevin-assistant-v1")).key,
    ),
  ).toBe("");
});

test("the assistant gives a useful provider error and leaves the message ready to retry", async ({
  page,
}) => {
  await page.route(providerURL, (route) =>
    route.fulfill({
      status: 401,
      contentType: "application/json",
      body: '{"error":{"message":"Invalid test key"}}',
    }),
  );
  await page.goto("/chat.html");
  await configureModel(page);
  await page.locator("#input").fill("My test brief");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.locator("#status")).toContainText("That key was rejected");
  await expect(page.locator("#input")).toHaveValue("My test brief");
  await expect(page.locator("#sendBtn")).toBeEnabled();
});

test("custom provider URLs must be safe browser-accessible HTTPS endpoints", async ({
  page,
}) => {
  await page.goto("/chat.html");
  await page.locator("#provider").selectOption("custom");
  await page.locator("#modelName").fill("test-model");
  await page.locator("#apiKey").fill(fakeKey);
  for (const base of [
    "http://localhost:8080/v1",
    "https://localhost/v1",
    "https://user:password@example.com/v1",
  ]) {
    await page.locator("#baseUrl").fill(base);
    await page.getByRole("button", { name: "Save connection" }).click();
    await expect(page.locator("#settingsStatus")).toHaveAttribute(
      "data-state",
      "error",
    );
    await expect(page.locator("#connBadge")).toHaveAttribute(
      "data-state",
      "idle",
    );
  }
});

for (const file of ["/", "/chat.html"]) {
  for (const theme of file === "/" ? ["light"] : ["light", "dark"]) {
    test(`${file} has no automated WCAG AA violations in ${theme} mode`, async ({
      page,
    }) => {
      await page.goto(file);
      if (theme === "dark")
        await page.getByRole("button", { name: "Switch to dark mode" }).click();
      const audit = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
        .analyze();
      expect(audit.violations).toEqual([]);
    });
  }
}

test("the menu remains readable without JavaScript", async ({
  browser,
}) => {
  const context = await browser.newContext({
    javaScriptEnabled: false,
    viewport: { width: 390, height: 844 },
  });
  const page = await context.newPage();
  await page.goto("http://127.0.0.1:4173/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.locator(".fallback")).toContainText("Iced Matcha");
  await page.goto("http://127.0.0.1:4173/chat.html");
  await expect(page.locator(".chat-noscript")).toBeVisible();
  await expect(page.locator("#composer")).toBeHidden();
  await context.close();
});
