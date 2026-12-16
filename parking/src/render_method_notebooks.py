"""Render executed method notebooks into portable HTML plus source downloads."""

from pathlib import Path
import argparse, json, html, re, shutil


def inline(text):
    text = html.escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\[([^]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def markdown(text):
    rows = []
    in_list = False
    for line in text.splitlines():
        if line.startswith("- "):
            if not in_list:
                rows.append("<ul>")
                in_list = True
            rows.append("<li>" + inline(line[2:]) + "</li>")
            continue
        if in_list:
            rows.append("</ul>")
            in_list = False
        if not line.strip():
            continue
        if line.startswith("#"):
            n = min(6, len(line) - len(line.lstrip("#")))
            rows.append(f"<h{n}>" + inline(line[n:].strip()) + f"</h{n}>")
        else:
            rows.append("<p>" + inline(line) + "</p>")
    if in_list:
        rows.append("</ul>")
    return "".join(rows)


STYLE = "body{font:16px/1.6 system-ui;background:#f5f1e8;color:#243343;margin:0}main{max-width:1100px;margin:auto;padding:28px}a{color:#246586}h1{line-height:1.2}pre,code{font:12px/1.5 ui-monospace,monospace}pre{white-space:pre-wrap;overflow:auto;background:#fff;padding:14px;border:1px solid #dedbd3;border-radius:5px}details{margin:18px 0}summary{cursor:pointer;font-weight:600}.output{overflow:auto;margin:16px 0}table{border-collapse:collapse;background:#fff;font-size:13px}th,td{padding:7px;text-align:left;border:1px solid #ddd;vertical-align:top}td a{overflow-wrap:anywhere}img{max-width:100%}nav{display:flex;gap:18px;flex-wrap:wrap}.notice{border-left:4px solid #b67e23;padding:12px;background:#fff6df}li{margin:5px 0}"


def render(source, destination, audit_path):
    source = Path(source)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    pages = []
    for path in sorted(source.glob("*.ipynb")):
        nb = json.loads(path.read_text())
        title = "".join(nb["cells"][0]["source"]).splitlines()[0].lstrip("# ").strip()
        parts = []
        for cell in nb["cells"]:
            text = "".join(cell.get("source", []))
            if cell["cell_type"] == "markdown":
                parts.append(markdown(text))
                continue
            if cell["cell_type"] != "code":
                continue
            if cell.get("execution_count") is None:
                raise ValueError("Unexecuted code cell in " + path.name)
            parts.append(
                "<details><summary>Calculation code (executed)</summary><pre>"
                + html.escape(text)
                + "</pre></details>"
            )
            for output in cell.get("outputs", []):
                if output["output_type"] == "error":
                    raise ValueError("Notebook error in " + path.name)
                data = output.get("data", {})
                if "text/html" in data:
                    parts.append(
                        '<div class="output">' + "".join(data["text/html"]) + "</div>"
                    )
                elif "image/png" in data:
                    parts.append(
                        '<img alt="Calculated figure" src="data:image/png;base64,'
                        + "".join(data["image/png"])
                        + '">'
                    )
                else:
                    content = output.get("text", data.get("text/plain", []))
                    content = "".join(content) if isinstance(content, list) else content
                    if content:
                        parts.append("<pre>" + html.escape(content) + "</pre>")
        name = path.stem + ".html"
        body = (
            '<nav><a href="index.html">All math notebooks</a><a href="../curb-rule-map.html">Return to map</a><a download href="'
            + path.name
            + '">Download notebook</a></nav>'
            + "".join(parts)
        )
        (destination / name).write_text(
            '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'
            + html.escape(title)
            + "</title><style>"
            + STYLE
            + "</style><main>"
            + body
            + "</main></html>"
        )
        shutil.copyfile(path, destination / path.name)
        pages.append((name, title))
    audit = json.loads(Path(audit_path).read_text())
    notice = f"The shared-interval model changes the default total from {audit['previous_geometry_union_length_m']/1000:,.1f} km to {audit['default_selected_length_m']/1000:,.1f} km. The previous geometry-only method could count shifted copies separately. Notebook 02 explains the correction, proportional-placement assumption, and retained exclusions."
    links = "".join(
        '<li><a href="' + name + '">' + html.escape(title) + "</a></li>"
        for name, title in pages
    )
    body = (
        '<nav><a href="../curb-rule-map.html">Return to map</a></nav><h1>How the parking rule map is calculated</h1><p>Five executed notebooks cover the full frozen model. Read the rendered results here or download each notebook to run inside the project checkout.</p><p class="notice">'
        + html.escape(notice)
        + "</p><ol>"
        + links
        + "</ol><p>The current notebooks supersede the earlier geometry-only combination totals. Historical notebooks remain in the repository for audit and comparison.</p>"
    )
    (destination / "index.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Parking methods notebooks</title><style>'
        + STYLE
        + "</style><main>"
        + body
        + "</main></html>"
    )
    print("Rendered", len(pages), "executed notebooks")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("destination")
    p.add_argument("audit")
    a = p.parse_args()
    render(a.source, a.destination, a.audit)
