import hashlib
import json
import sys

def sha1_bytes(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()

def create_node(label: str, payload: str, links: dict | None = None) -> dict:
    node = {
        "label": label,
        "payload": payload,
        "links": links or {},
    }
    canonical = json.dumps(node, sort_keys=True, separators=(",", ":")).encode("utf-8")
    node["cid_sha1"] = sha1_bytes(canonical)
    return node

# Example leaf node tagged with SHA1396000arc
leaf = create_node(
    label="SHA1396000arc",
    payload="tone_2000hz_10s_48000hz",
)

# Example parent node linking to the leaf
root = create_node(
    label="arc_root",
    payload="merkle_dag_snapshot",
    links={"child_0": leaf["cid_sha1"]},
)

print("Leaf node:")
print(json.dumps(leaf, indent=2))
print("\nRoot node:")
print(json.dumps(root, indent=2))
