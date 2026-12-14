// The notes a page leaves before the app goes elsewhere (leave.ts): called with the address the app is about to show,
// after every check let it go; removed by the function registering returns.
import assert from "node:assert/strict";
import test from "node:test";
import { guardLeaving, leaving, mayLeave, noteLeaving } from "../src/leave.ts";

test("a registered note hears the address the app is about to show, once per departure", () => {
  const heard: string[] = [];
  const remove = noteLeaving((to) => heard.push(to.pathname + to.search));
  leaving(new URL("http://localhost/events/analyze"));
  leaving(new URL("http://localhost/events/analyze?inbox=fed-monetary%3Aabc"));
  remove();
  leaving(new URL("http://localhost/events/analyze"));
  assert.deepEqual(heard, ["/events/analyze", "/events/analyze?inbox=fed-monetary%3Aabc"]);
});

test("with no note registered, a departure does nothing", () => {
  assert.doesNotThrow(() => leaving(new URL("http://localhost/")));
});

test("notes and leave checks are apart: a note never stops the app, a check never hears a departure", () => {
  const heard: string[] = [];
  const removeNote = noteLeaving((to) => heard.push(to.pathname));
  const removeCheck = guardLeaving(() => null);
  assert.equal(mayLeave("/events/analyze", () => false), true);
  assert.deepEqual(heard, []);
  removeNote();
  removeCheck();
});
