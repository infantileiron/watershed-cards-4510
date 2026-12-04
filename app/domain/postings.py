import hashlib
import json
import re
import unicodedata

TERM = re.compile(r"[a-z0-9]+|[\u3400-\u9fff]+")


def tokenize(text):
    if not isinstance(text, str):
        raise ValueError("关键词须为字符串")
    return TERM.findall(unicodedata.normalize("NFKC", text).casefold())


def keys(row):
    return sorted(set(tokenize(row["title"])) | {term for item in row["terms"] for term in tokenize(item)})


def digest(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def update_index(index, revision, ids):
    terms = {}
    for key, existing in index["terms"].items():
        current = set(existing) - ids
        if current:
            terms[key] = current
    checksums = {rid: value for rid, value in index["checksums"].items() if rid not in ids}
    for rid in sorted(ids & revision.keys()):
        row = revision[rid]
        checksums[rid] = digest(row)
        for key in keys(row):
            terms.setdefault(key, set()).add(rid)
    return {"terms": {key: sorted(ids) for key, ids in sorted(terms.items())}, "checksums": checksums}


def create_index(records):
    by_id = {row["id"]: row for row in records if not row.get("withdrawn")}
    return update_index({"terms": {}, "checksums": {}}, by_id, set(by_id))
