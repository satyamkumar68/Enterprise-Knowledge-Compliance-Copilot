import test from "node:test";
import assert from "node:assert/strict";
import { readAnswerStream } from "../src/answerStream.js";

function stream(...parts) {
  return new ReadableStream({
    start(controller) {
      for (const part of parts) controller.enqueue(new TextEncoder().encode(part));
      controller.close();
    },
  });
}

const partial = 'event: token\ndata: {"token":"Draft"}\n\n';

test("split events display a draft and return only the final response", async () => {
  const final = { answer: "Final", sources: [{ source_id: 1 }], abstained: false };
  const drafts = [];
  const result = await readAnswerStream(stream(partial, "event: do", "ne\r\n",
    "data: " + JSON.stringify(final) + "\r\n\r\n"), text => drafts.push(text));
  assert.deepEqual(drafts, ["Draft"]);
  assert.deepEqual(result, final);
});

test("custom errors, incomplete streams and malformed finals reject", async () => {
  await assert.rejects(readAnswerStream(stream(partial,
    'event: error\ndata: {"error":"Model interrupted"}\n\n')), /Model interrupted/);
  await assert.rejects(readAnswerStream(stream(partial)), /interrupted/);
  await assert.rejects(readAnswerStream(stream(partial, "data: broken\n\n")), SyntaxError);
  await assert.rejects(readAnswerStream(stream("event: done\ndata: {}\n\n")), /Invalid/);
});
