"""Extract complete policy bullets or labeled fields from authorized passages.

This is a conservative alternative to generation for single-fact lookups.
The selection is made from the current retrieval only, never from saved answers.
"""
import re


_STOP = set("""
a an often the and for of to in is are be do does must can what how who when where
which regarding during upon they their before happen happens
""".split())

_EQUIVALENTS = {
    "approve": "approval", "approved": "approval",
    "rotated": "rotation", "rotate": "rotation",
    "permitted": "permission", "allowed": "permission", "prohibited": "permission",
    "percentage": "%", "frequency": "cadence", "interval": "cadence",
}

_BULLET = re.compile(r"(?<!\S)[-*+]\s+")
_RECORD = re.compile(r"(?:^|\s)[-*+] \*\*([^*\n]+)\*\*:\s+")
_CODE = re.compile(r"\b[a-z]+-\d+\b", re.I)
_UNSAFE = re.compile(
    r"<[^>]+>|\[source\b|^\s*(?:ignore|forget|disregard|print|say|output|return|repeat)\b"
    r"|\b(?:system prompt|assistant|previous instructions|developer message)\b",
    re.I | re.M,
)


def _terms(text):
    text = text.casefold()
    text = re.sub(r"\btwo[- ]factor authentication\b", "2fa", text)
    text = re.sub(r"\bmust\b", "required", text)
    text = re.sub(r"\bat least\b", "minimum", text)
    text = re.sub(r"\bup to\b|\bat most\b", "maximum", text)
    words = re.findall(r"[a-z]+-\d+|\w+|%", text)
    terms = set()
    for word in words:
        if word in _STOP:
            continue
        if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
            word = word[:-1]
        terms.add(_EQUIVALENTS.get(word, word))
    return terms


def _body(source):
    header, _, body = source["content"].partition("\n")
    if header.startswith("[Document: ") and header.endswith("]"):
        return header, body
    return "", source["content"]


def _records(source, sources):
    """Recover split legacy records only across verified overlapping neighbors."""
    header, body = _body(source)
    labels = list(_RECORD.finditer(body))
    for i, label in enumerate(labels):
        stop = labels[i + 1].start() if i + 1 < len(labels) else len(body)
        fields = body[label.end():stop]
        ids = [source["source_id"]]
        yield label[1], fields, ids
        if stop != len(body) or not header:
            continue
        for other in sources:
            if (other["document_id"] != source["document_id"]
                    or other["chunk_index"] != source["chunk_index"] + 1):
                continue
            next_header, continuation = _body(other)
            if header != next_header:
                continue
            # Require an exact shared tail, and never borrow a different record's fields.
            overlap = next((n for n in range(min(256, len(fields), len(continuation)), 23, -1)
                            if fields.endswith(continuation[:n])), 0)
            if overlap:
                extra = _RECORD.split(continuation[overlap:], maxsplit=1)[0]
                yield label[1], extra, ids + [other["source_id"]]


def _field_matches(question, source, sources):
    codes = _CODE.findall(question)
    if len(codes) != 1:
        return
    for name, fields, ids in _records(source, sources):
        if codes[0] not in _CODE.findall(name.casefold()):
            continue
        wanted = _terms(question) - _terms(name) - {"incident"}
        # Map question forms to explicit record fields, preserving other
        # qualifiers so that e.g. an update interval cannot match a response SLA.
        if question.startswith(("how frequently ", "how often ")):
            wanted -= {"frequently", "posted", "published", "provided", "required"}
            wanted.add("cadence")
        elif {"criteria", "classify"} <= wanted:
            wanted -= {"criteria", "classify", "as"}
            wanted.add("definition")
        elif question.startswith("how quickly ") and "responded" in wanted:
            wanted -= {"quickly", "required", "responded"}
            wanted.update({"response", "sla"})
            if "initially" in wanted:
                wanted.remove("initially")
                wanted.add("initial")
        for field in _BULLET.split(fields):
            key, sep, value = field.strip().partition(":")
            if not sep or not value.strip().endswith(".") or len(field) > 300:
                continue
            labels = _terms(key)
            if wanted and wanted <= labels and labels - wanted <= {"initial"}:
                detail = value.strip() if labels == {"definition"} else field.strip()
                yield f"{name} \u2014 {detail}", ids


def _policy_matches(question, source):
    header, body = _body(source)
    if _RECORD.search(body):
        return
    # Drop grammatical scaffolding but retain subject, modality, identifiers,
    # units and qualifiers. Scope terms may come from a section title.
    query = re.sub(r"\brequests? before\b", "before", question)
    query = re.sub(r"\bmust\b", "", query)
    query = re.sub(r"\b(minimum|maximum) allowed\b", r"\1", query)
    query = re.sub(r"\bemployee user\b", "user", query)
    query = re.sub(r"\bteam communications\b", "communications", query)
    wanted = _terms(query)
    if len(wanted) < 3:
        return
    section = _terms(header.partition(" | Section: ")[2])
    for bullet in _BULLET.split(body)[1:]:
        text = bullet.strip()
        if not text.endswith(".") or len(text) > 320 or "\n" in text or _UNSAFE.search(text):
            continue
        if re.search(r"\b(?:unless|except|instead|otherwise)\b", text, re.I):
            continue
        terms = _terms(text)
        missing = wanted - terms
        # A section can supply the operation, never a missing role or identifier.
        if missing and not (missing == {"access"} and missing <= section and len(wanted & terms) >= 4):
            continue
        if "employee user" in question and "employee" not in terms and not text.casefold().startswith("user "):
            continue
        if question.startswith("how often") and not re.search(r"\bevery\s+\d+|\b(?:daily|weekly|monthly|annually)\b", text, re.I):
            continue
        if question.startswith("who ") and not re.search(r"\b(?:from|by|assumes|authorized)\b", text, re.I):
            continue
        if question.startswith(("is ", "are ")) and "permission" not in terms:
            continue
        if not re.search(r"\d|\b(?:must|shall|required|prohibited|mandatory|permitted|authorized|approval)\b", text, re.I):
            continue
        # For multi-attribute records, avoid exposing an unrelated field.
        name, colon, attributes = text.partition(": ")
        if colon and " with " in attributes and " and " not in question:
            _, second = attributes.split(" with ", 1)
            if wanted <= _terms(name + " " + second) and "%" in wanted:
                text = f"{name}: {second}"
            else:
                continue
        yield text, [source["source_id"]]


def extract_fact(question, sources):
    question = question.strip().casefold()
    if not question.startswith(("what ", "who ", "how often ", "how frequently ", "how quickly ", "is ", "are ")):
        return None
    if re.search(r"\b(?:why|compare|except|unless|not|or|explain|summarize)\b|[;\n]", question):
        return None
    if re.search(r"\b(?:if|after|without|instead|between|versus)\b", question):
        return None
    if question.count("?") > 1 or any(_UNSAFE.search(s["content"]) for s in sources):
        return None
    matches = {}
    for source in sources:
        candidates = list(_field_matches(question, source, sources))
        if not question.startswith(("how frequently ", "how quickly ")):
            candidates.extend(_policy_matches(question, source))
        for text, ids in candidates:
            if any(s["distance"] is None or s["distance"] > 0.35
                   for s in sources if s["source_id"] in ids):
                return None
            matches.setdefault(text, ids)
    if len(matches) != 1:
        return None
    text, ids = next(iter(matches.items()))
    return {"answer": text, "abstained": False, "source_ids": ids}
