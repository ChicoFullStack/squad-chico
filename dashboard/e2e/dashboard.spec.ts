import { expect, test } from "@playwright/test";
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";

const runtimeStatePath = path.resolve(
  "test-results",
  "runtime-squads",
  "test-squad",
  "state.json",
);

test.describe.serial("dashboard contract", () => {
  test("serves the isolated squad snapshot over HTTP", async ({ request }) => {
    const response = await request.get("/api/snapshot");
    expect(response.ok()).toBe(true);

    const snapshot = await response.json();
    expect(snapshot.type).toBe("SNAPSHOT");
    expect(snapshot.squads).toEqual([
      expect.objectContaining({ code: "test-squad", name: "Test Squad", icon: "🧪" }),
    ]);
    expect(snapshot.activeStates["test-squad"]).toEqual(
      expect.objectContaining({ status: "idle", step: { current: 0, total: 2, label: "" } }),
    );
  });

  test("sends the initial snapshot over WebSocket", async ({ page, baseURL }) => {
    const snapshot = await page.evaluate(async (url) => {
      const endpoint = new URL(url!);
      endpoint.protocol = endpoint.protocol === "https:" ? "wss:" : "ws:";
      endpoint.pathname = "/__squads_ws";

      return await new Promise<unknown>((resolve, reject) => {
        const socket = new WebSocket(endpoint);
        const timeout = window.setTimeout(() => {
          socket.close();
          reject(new Error("WebSocket snapshot timed out"));
        }, 5_000);

        socket.onmessage = (event) => {
          window.clearTimeout(timeout);
          socket.close();
          resolve(JSON.parse(event.data));
        };
        socket.onerror = () => {
          window.clearTimeout(timeout);
          reject(new Error("WebSocket connection failed"));
        };
      });
    }, baseURL);

    expect(snapshot).toEqual(
      expect.objectContaining({
        type: "SNAPSHOT",
        squads: [expect.objectContaining({ code: "test-squad" })],
      }),
    );
  });

  test("renders a stable dashboard shell", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("opensquad Dashboard")).toBeVisible();
    await expect(page.getByRole("button", { name: /Test Squad/ })).toBeVisible();
    await expect(page.getByTitle("Connected")).toBeVisible();

    await page.getByRole("button", { name: /Test Squad/ }).click();
    await expect(page.getByText("Step 0/2")).toBeVisible();
    await expect(page.getByTestId("office-canvas").locator("canvas")).toBeVisible();
    await expect(page).toHaveScreenshot("dashboard-idle.png", {
      mask: [page.getByTestId("office-canvas")],
    });
  });

  test("reflects state file updates through the live WebSocket", async ({ page }) => {
    const original = await readFile(runtimeStatePath, "utf-8");
    try {
      await page.goto("/");
      await page.getByRole("button", { name: /Test Squad/ }).click();

      const nextState = JSON.parse(original);
      nextState.status = "running";
      nextState.step = { current: 1, total: 2, label: "Generate content" };
      nextState.updatedAt = "2026-08-12T00:01:00-03:00";
      await writeFile(runtimeStatePath, `${JSON.stringify(nextState, null, 2)}\n`, "utf-8");

      await expect(page.getByText(/Step 1\/2/)).toContainText("Generate content");
    } finally {
      await writeFile(runtimeStatePath, original, "utf-8");
    }
  });

  test("hydrates a squad selected before the Phaser chunk finishes loading", async ({ page }) => {
    let releasePhaser: () => void = () => undefined;
    const phaserReleased = new Promise<void>((resolve) => {
      releasePhaser = resolve;
    });

    await page.route(/(\/assets\/phaser-.*\.js|\/node_modules\/\.vite\/deps\/phaser\.js)/, async (route) => {
      await phaserReleased;
      await route.continue();
    });

    await page.goto("/");
    await page.getByRole("button", { name: /Test Squad/ }).click();
    releasePhaser();

    await expect(page.getByTestId("office-canvas")).toHaveAttribute(
      "data-agent-count",
      "1",
      { timeout: 15_000 },
    );
  });
});
