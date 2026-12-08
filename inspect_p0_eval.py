import json

with open("/mnt/d/vlsipak/research_paces_p0_rigorous/p0_quantization_evaluation.json") as f:
    d = json.load(f)

print("Top keys:", list(d.keys()))
for k in d.keys():
    if isinstance(d[k], list):
        print(f"Key '{k}': list with {len(d[k])} items")
        if len(d[k]) > 0 and isinstance(d[k][0], dict):
            print(f"  Item 0 keys: {list(d[k][0].keys())}")
            if "name" in d[k][0]:
                print(f"  Item 0 name: {d[k][0]['name']}")
            if "policy" in d[k][0]:
                print(f"  Item 0 policy: {d[k][0]['policy']}")
