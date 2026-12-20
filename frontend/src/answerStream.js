export async function readAnswerStream(body, onChunk, onSources) {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let answer = "";
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) throw new Error("Answer stream interrupted. Please retry.");

      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split(/\r?\n\r?\n/);
      buffer = blocks.pop();
      for (const block of blocks) {
        const lines = block.split(/\r?\n/);
        const data = lines.filter(line => line.startsWith("data:"))
          .map(line => line.slice(5).trimStart()).join("\n");
        if (!data) continue;
        const event = JSON.parse(data);
        const type = lines.find(line => line.startsWith("event:"))?.slice(6).trim() || event.event;
        if (type === "error" || event.error) {
          throw new Error(event.error || "Streaming generation error.");
        }
        if (type === "start") onSources?.(event.sources);
        if (type === "token") {
          answer += event.token;
          onChunk?.(answer);
        }
        if (type === "done") {
          if (typeof event.answer !== "string" || !event.answer.trim() ||
              typeof event.abstained !== "boolean" || !Array.isArray(event.sources) ||
              (!event.abstained && !event.sources.length)) {
            throw new Error("Invalid final answer. Please retry.");
          }
          return event;
        }
      }
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
