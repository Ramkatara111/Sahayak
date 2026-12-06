import hashlib
import json
from pathlib import Path

import numpy as np

from config import EMBED_MODEL
from llm import client

DATA = Path(__file__).parent / "data"
CACHE_FILE = DATA / "embeddings.npz"
BATCH = 50
_cache = {}


def scheme_text(s):
    return (f"{s['name']}. {s['description']} Benefits: {s['benefits']} "
            f"Tags: {', '.join(s.get('tags', []))}.")


def _corpus_hash(texts):
    """Hash of every scheme's embedded text + the model, so ANY edit triggers a rebuild."""
    h = hashlib.sha256(EMBED_MODEL.encode())
    for t in texts:
        h.update(t.encode("utf-8"))
    return h.hexdigest()


def embed(texts):
    out = []
    for i in range(0, len(texts), BATCH):
        res = client().models.embed_content(model=EMBED_MODEL, contents=texts[i:i + BATCH])
        out.extend(e.values for e in res.embeddings)
    return np.array(out, dtype="float32")


def load_schemes():
    return json.loads((DATA / "schemes.json").read_text(encoding="utf-8"))


def _index():
    if "idx" in _cache:
        return _cache["idx"]
    schemes = load_schemes()
    texts = [scheme_text(s) for s in schemes]
    digest = _corpus_hash(texts)
    vecs = None
    if CACHE_FILE.exists():
        cached = np.load(CACHE_FILE)
        if str(cached["hash"]) == digest:
            vecs = cached["vecs"]
    if vecs is None:
        vecs = embed(texts)
        np.savez(CACHE_FILE, vecs=vecs, hash=np.array(digest))
    vecs = vecs / np.linalg.norm(vecs, axis=1, keepdims=True)
    _cache["idx"] = (schemes, vecs)
    return _cache["idx"]


def profile_to_text(p):
    parts = []
    if p.get("age") is not None:
        parts.append(f"{p['age']}-year-old")
    for key in ("gender", "marital_status", "occupation"):
        if p.get(key):
            parts.append(p[key])
    if p.get("category"):
        parts.append(f"{p['category']} category")
    if p.get("state"):
        parts.append(f"from {p['state']}")
    if p.get("area"):
        parts.append(f"({p['area'].lower()} area)")
    if p.get("income") is not None:
        parts.append(f"annual family income {p['income']} rupees")
    if p.get("study_level") and p["study_level"] != "Not studying":
        parts.append(f"studying {p['study_level']}")
    if p.get("disability_percent"):
        parts.append(f"with {p['disability_percent']}% disability")
    if p.get("is_pregnant_or_lactating"):
        parts.append("pregnant or breastfeeding")
    return ", ".join(parts)


def retrieve(profile, k=None):
    """Rank ALL schemes by semantic similarity to the profile.
    Returns (ranked_schemes, used_ranking). Nothing is dropped, so an eligible scheme
    can never be missed because of ranking. If the embedding API fails, we fall
    back to corpus order and the rule engine still produces the correct result."""
    try:
        schemes, vecs = _index()
        q = embed([profile_to_text(profile)])[0]
        q = q / np.linalg.norm(q)
        order = np.argsort(-(vecs @ q))
        ranked, used = [schemes[i] for i in order], True
    except Exception:
        ranked, used = load_schemes(), False
    return (ranked[:k] if k else ranked), used
