// The Data Hub is the administrator's: the client build (src/client/**) never imports a Data Hub module and its own
// routing has no /data page, so a user session can neither open the page nor load its code.
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, resolve, dirname } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { matchClientPath } from "../src/client/paths.ts";

const clientDir = resolve(dirname(fileURLToPath(import.meta.url)), "../src/client");
const files = (dir: string): string[] => readdirSync(dir).flatMap((name) => {
  const path = join(dir, name);
  return statSync(path).isDirectory() ? files(path) : [path];
});

test("no client source mentions a Data Hub module or page", () => {
  const sources = files(clientDir).filter((path) => /\.(ts|tsx)$/.test(path));
  assert.ok(sources.length >= 15);
  for (const path of sources) {
    const text = readFileSync(path, "utf8");
    assert.ok(!/dataHub|DataHub|DataSeries|Hub[A-Z][a-z]+|components\/Hub[A-Z]/.test(text), `${path} names the Data Hub`);
    assert.ok(!/["'`]\/data(?:["'`/])/.test(text), `${path} names a /data address`);
    assert.ok(!/\/api\/data/.test(text), `${path} names a /api/data address`);
  }
});

test("the client's routing has no /data page", () => {
  for (const path of ["/data", "/data/", "/data/series/eia%3ARBRTE"]) {
    assert.deepEqual(matchClientPath(path), { view: "not-found" }, path);
  }
});
