import assert from "node:assert/strict";
import { mkdir } from "node:fs/promises";
import { pathToFileURL } from "node:url";

const { chromium } = await import(pathToFileURL(process.env.PLAYWRIGHT_MODULE));
const browser = await chromium.launch();

async function assertFitsViewport(page, label) {
  const dimensions = await page.evaluate(() => ({
    viewport: innerWidth,
    document: document.documentElement.scrollWidth,
  }));
  assert.ok(dimensions.document <= dimensions.viewport, `${label}: ${JSON.stringify(dimensions)}`);
}
await mkdir("artifacts", { recursive: true });

try {
  for (const [name, viewport] of Object.entries({
    desktop: { width: 1440, height: 1100 },
    mobile: { width: 390, height: 844 },
  })) {
    const page = await browser.newPage({ viewport });
    const errors = [];
    page.on("pageerror", (error) => { errors.push(error.message); console.error(error); });
    await page.goto("http://127.0.0.1:8765/demo/climatemaster_hvac.html");
    await page.getByRole("heading", { name: "Downstairs HVAC" }).waitFor({ timeout: 10000 });
    assert.equal(await page.locator("climatemaster-hvac-card .zone").count(), 5);
    await page.screenshot({ path: `artifacts/climatemaster-${name}.png`, fullPage: true });
    const zone = page.locator("climatemaster-hvac-card .zone").first();
    await page.locator('.equipment-mode[data-mode="cool"]').click();
    assert.equal(await page.locator('.equipment-mode[data-mode="cool"]').getAttribute("aria-pressed"), "true");
    await zone.getByRole("button", { name: "Increase Living Room temperature setpoint" }).click();
    assert.match(await zone.locator(".temp-target").innerText(), /72°F/);
    await assertFitsViewport(page, `HVAC ${name}`);

    await page.goto("http://127.0.0.1:8765/demo/climatemaster_diagnostics_dhw.html");
    await page.getByRole("heading", { name: "Equipment diagnostics" }).waitFor();
    await page.locator("climatemaster-dhw-card article").first().waitFor();
    await assertFitsViewport(page, `Diagnostics and DHW ${name}`);
    await page.screenshot({ path: `artifacts/climatemaster-diagnostics-dhw-${name}.png`, fullPage: true });
    assert.deepEqual(errors, []);
    await page.close();
  }
} finally {
  await browser.close();
}
