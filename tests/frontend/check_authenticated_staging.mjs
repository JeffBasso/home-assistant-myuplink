import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { pathToFileURL } from "node:url";

const { chromium } = await import(pathToFileURL(process.env.PLAYWRIGHT_MODULE));
const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const { origin, token } = JSON.parse(Buffer.concat(chunks).toString());
const output = "artifacts/authenticated-staging";
await mkdir(output, { recursive: true });
const browser = await chromium.launch();

try {
  for (const [layout, width, height] of [["desktop", 1440, 1050], ["mobile", 390, 844]]) {
    const page = await browser.newPage({ viewport: { width, height } });
    await page.route("**/*", (route) => {
      const url = new URL(route.request().url());
      return url.origin === origin ? route.continue() : route.abort();
    });
    await page.addInitScript(({ origin, token }) => {
      if (location.origin !== origin) return;
      localStorage.setItem("hassTokens", JSON.stringify({
        hassUrl: origin, access_token: token, expires_in: 1800, expires: Date.now() + 1800000,
      }));
      localStorage.setItem("selectedLanguage", "en");
    }, { origin, token });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    try {
      await page.goto(origin + "/lovelace/staging");
      await page.getByRole("heading", { name: "Synthetic Equipment" }).waitFor({ timeout: 25000 });
      await page.getByRole("heading", { name: "Equipment diagnostics" }).waitFor();
      await page.getByRole("heading", { name: "Simulated water heater" }).waitFor();
      assert.equal(await page.locator("climatemaster-hvac-card .zone").count(), 1);
      await page.screenshot({ path: `${output}/${layout}.png`, fullPage: true });
      assert.equal(new URL(page.url()).pathname, "/lovelace/staging");
    } catch (error) {
      console.error(JSON.stringify({ layout, path: new URL(page.url()).pathname, errors,
        body: (await page.locator("body").innerText()).slice(0, 300) }));
      throw error;
    } finally {
      await page.close();
    }
  }
} finally {
  await browser.close();
}
