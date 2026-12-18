import json
import re
from pathlib import Path
from .errors import ToolError

ROOT = Path(__file__).resolve().parent.parent

class Documentation:
    def __init__(self, root=None):
        self.root = Path(root or ROOT / "docs").resolve()
        self._search_entries = None

    def entries(self):
        for folder in ("guides", "tools", "api"):
            for path in sorted((self.root / folder).glob("*.md")):
                yield path.relative_to(self.root).as_posix(), path

    def search(self, query, limit=8):
        terms = re.findall(r"[\w]+", query.casefold())
        if not terms:
            return {"results": []}
        if self._search_entries is None:
            entries = []
            for key, path in self.entries():
                text = path.read_text(encoding="utf-8")
                title = next((l.lstrip('# ') for l in text.splitlines() if l.startswith('#')), key)
                entries.append((key, key.casefold(), title, title.casefold(), text, text.casefold()))
            self._search_entries = entries
        hits = []
        for key, lower_key, title, lower_title, text, lower in self._search_entries:
            if not all(t in lower or t in lower_key for t in terms):
                continue
            score = sum(20 * (t in lower_key) + 10 * (t in lower_title) + min(lower.count(t), 5) for t in terms)
            score += 8 if key.startswith('guides/') else 4 if key.startswith('tools/') else 0
            pos = max(0, lower.find(terms[0]) - 80)
            hits.append((score, {"id": key, "title": title, "snippet": text[pos:pos+350]}))
        hits.sort(key=lambda h:(-h[0], h[1]['id']))
        return {"results": [h[1] for h in hits[:limit]], "matches": len(hits)}

    def read(self, id, offset=0, length=10000):
        path = (self.root / id).resolve()
        if not path.is_relative_to(self.root) or path.suffix != '.md' or not path.is_file():
            raise ToolError("Unknown documentation id; use search_docs", "not_found")
        text = path.read_text(encoding="utf-8")
        end = min(len(text), offset+length)
        return {"id": id, "text": text[offset:end], "next_offset": end if end < len(text) else None, "total_chars": len(text)}
