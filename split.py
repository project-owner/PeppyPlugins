import json
import os


def main():
    repo_root = os.path.dirname(os.path.abspath(__file__))
    root_index = os.path.join(repo_root, "plugins.json")

    if not os.path.isfile(root_index):
        print(f"No root plugins.json found at {root_index}")
        return

    with open(root_index, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        print("Root plugins.json is not a JSON object.")
        return

    for category, entries in data.items():
        if not isinstance(entries, list):
            continue
        cat_dir = os.path.join(repo_root, category)
        os.makedirs(cat_dir, exist_ok=True)
        out_path = os.path.join(cat_dir, "plugins.json")
        with open(out_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(entries, f, indent=2, ensure_ascii=False)
        print(f"Created {out_path} ({len(entries)} items)")

    os.remove(root_index)
    print(f"Removed root {root_index}")


if __name__ == "__main__":
    main()
