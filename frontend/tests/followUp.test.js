import test from "node:test";
import assert from "node:assert/strict";
import { resolveFollowUp } from "../src/followUp.js";

const prior = { status: "success", question: "What is the Sev-1 SLA?", answer: "private" };

test("follow-ups reuse only the prior question with a new code", () => {
  assert.equal(resolveFollowUp("What about sev-2?", prior), "What is the Sev-2 SLA?");
  assert.equal(resolveFollowUp("And Sev-3?", { ...prior, resolvedQuestion: "Sev-2 duration?" }), "Sev-3 duration?");
});

test("standalone, ambiguous or unrelated questions are unchanged", () => {
  for (const previous of [undefined, { ...prior, abstained: true }, { ...prior, status: "error" },
    { ...prior, question: "Compare Sev-1 and Sev-2" }]) {
    assert.equal(resolveFollowUp("And Sev-3?", previous), "And Sev-3?");
  }
  assert.equal(resolveFollowUp("And HR-2?", prior), "And HR-2?");
  assert.equal(resolveFollowUp("What is Sev-2?", prior), "What is Sev-2?");
});
