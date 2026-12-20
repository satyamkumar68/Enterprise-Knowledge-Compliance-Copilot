// Resolve only explicit, same-family identifier substitutions. Never send
// previous answers or evidence back to the API as context.
export function resolveFollowUp(text, previous) {
  if (previous?.status !== "success" || previous.abstained) return text;
  const match = /^(?:(?:what|how) about|and)\s+([a-z]+)-(\d+)\??$/i.exec(text);
  if (!match) return text;
  const prior = previous.resolvedQuestion || previous.question;
  const identifiers = prior.match(/\b[a-z]+-\d+\b/gi) || [];
  if (identifiers.length !== 1) return text;
  const prefix = identifiers[0].split("-")[0];
  if (prefix.toLowerCase() !== match[1].toLowerCase()) return text;
  return prior.replace(identifiers[0], prefix + "-" + match[2]);
}
