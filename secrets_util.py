"""Small helper the setup scripts use to save settings into .streamlit/secrets.toml."""
import json
import tomllib
from pathlib import Path

PATH = Path(__file__).resolve().parent / ".streamlit" / "secrets.toml"


def load():
    return tomllib.loads(PATH.read_text("utf-8")) if PATH.exists() else {}


def _val(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return json.dumps(str(v))


def update(values):
    data = load()
    for k, v in values.items():
        if isinstance(v, dict):
            data.setdefault(k, {}).update(v)
        else:
            data[k] = v
    lines = ["# Private settings - never upload this file to GitHub.", ""]
    tables = []
    for k, v in data.items():
        (tables.append((k, v)) if isinstance(v, dict) else lines.append(f"{k} = {_val(v)}"))
    for name, table in tables:
        lines += ["", f"[{name}]"] + [f"{json.dumps(str(k))} = {_val(v)}" for k, v in table.items()]
    PATH.parent.mkdir(exist_ok=True)
    PATH.write_text("\n".join(lines) + "\n", "utf-8")
    print(f"Saved to {PATH}")
