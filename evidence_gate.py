"""Hash-bound evidence validation. External authenticity remains a separate gate."""
import hashlib
import json
import re
from pathlib import Path

SHA256 = re.compile(r"[0-9a-f]{64}\Z")


def sha256_file(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read_evidence(root, reference):
    """Read only a contained regular file with a matching SHA-256."""
    if root is None or not isinstance(reference, dict):
        raise ValueError('evidence_root_or_reference_missing')
    digest = reference.get('sha256', '')
    if not isinstance(digest, str) or not SHA256.fullmatch(digest):
        raise ValueError('invalid_evidence_sha256')
    base = Path(root).resolve()
    rel = Path(reference.get('path', ''))
    if rel.is_absolute():
        raise ValueError('absolute_evidence_path')
    path = (base / rel).resolve()
    if not path.is_relative_to(base) or not path.is_file():
        raise ValueError('missing_or_outside_evidence_file')
    if sha256_file(path) != digest:
        raise ValueError('evidence_sha256_mismatch')
    return path


def read_json(root, reference):
    return json.loads(read_evidence(root, reference).read_text(encoding='utf-8'))


def canonical_sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
