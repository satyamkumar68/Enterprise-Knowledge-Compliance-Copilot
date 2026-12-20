from collections import OrderedDict
from hashlib import sha256
import json
from threading import Lock
from time import monotonic


class AnswerCache:
    """Bounded process-local cache for validated model output only."""

    def __init__(self, capacity=128, ttl=300):
        self.capacity = capacity
        self.ttl = ttl
        self._entries = OrderedDict()
        self._lock = Lock()

    @staticmethod
    def key(principal, question, model, sources):
        # Called only after fresh permission-filtered retrieval. Source order
        # matters because the model refers to chunks by their ordinal IDs.
        evidence = [
            (s["document_id"], s["chunk_index"], s["filename"], s["content"])
            for s in sources
        ]
        data = json.dumps([principal, question, model, evidence], ensure_ascii=False)
        return sha256(data.encode()).digest()

    def get(self, key):
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None
            expiry, content = entry
            if expiry <= monotonic():
                del self._entries[key]
                return None
            self._entries.move_to_end(key)
            return content

    def put(self, key, content):
        with self._lock:
            self._entries[key] = (monotonic() + self.ttl, content)
            self._entries.move_to_end(key)
            if len(self._entries) > self.capacity:
                self._entries.popitem(last=False)


answer_cache = AnswerCache()
