import { createRequire } from "node:module";
import test from "node:test";
import assert from "node:assert/strict";
const core = createRequire(import.meta.url)("../extension/core.js");

const data = {
  humanOnly: ["i certify"],
  rules: [
    { key: "auth", match: ["authorized to work"], value: "Yes" },
    { key: "sponsor", match: ["require visa sponsorship"], value: "No" },
    { key: "state", match: ["state"], value: "Example State" },
  ],
};
test("the longest phrase wins when two rules match", () => {
  const label = "Are you authorized to work here, or will you require visa sponsorship?";
  assert.equal(core.decide(label, data).rule.key, "sponsor");
});
test("whole words only", () => assert.equal(core.decide("Personal statement", data).reason, "no saved answer"));
test("attestations are left for a person", () => assert.equal(core.decide("I certify I am authorized to work", data).reason, "needs a person"));
test("a tie between different answers is not guessed", () => {
  const tie = { rules: [{ match: ["city"], value: "A" }, { match: ["town"], value: "B" }] };
  assert.equal(core.decide("City or town", tie).reason, "two saved answers match");
});
test("options: exact, then alternatives, then a clear prefix, never closest", () => {
  assert.equal(core.pickOption(["No", "Yes"], { value: "Yes" }), 1);
  assert.equal(core.pickOption(["Male", "Prefer not to say"], { value: "Decline", options: ["Prefer not to say"] }), 1);
  assert.equal(core.pickOption(["Yes, now", "No"], { value: "Yes" }), 0);
  assert.equal(core.pickOption(["Yes, now", "Yes, later"], { value: "Yes" }), -1);
  assert.equal(core.pickOption(["Japan", "Jordan"], { value: "United States" }), -1);
});
test("forward-moving buttons are recognised", () => {
  for (const t of ["Submit application", "Save and Continue", "Next", "Apply now", "Create Account"]) assert.ok(core.forbidden(t), t);
  assert.ok(!core.forbidden("Select One"));
});
