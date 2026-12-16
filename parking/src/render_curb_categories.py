"""Render a lightweight, searchable review of categorized native curb zones."""

from pathlib import Path
import json, html, csv, io


def render(summary, path):
    cats = summary["categories"]
    by_id = {c["id"]: c for c in cats}
    cards = "".join(
        f'<article style="border-color:{c["color"]}"><strong>{html.escape(c["label"])}</strong><b>{c["zone_records"]:,}</b><small>native zone records</small></article>'
        for c in cats
    )
    options = "".join(
        f'<option value="{c["id"]}">{html.escape(c["label"])}</option>' for c in cats
    )
    rows = "".join(
        f'<tr data-category="{r["category"]}"><td>{html.escape(r["code"])}</td><td><span style="background:{by_id[r["category"]]["color"]}"></span>{html.escape(by_id[r["category"]]["label"])}</td><td>{r["zone_records"]:,}</td></tr>'
        for r in summary["code_category_counts"]
    )
    text = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Curb parking categories | SPARKTACUS</title><style>
body{margin:0;background:#f5f1e8;color:#233344;font:16px/1.5 system-ui}main{max-width:1100px;margin:auto;padding:28px}a{color:#246586}h1{line-height:1.2}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px}article{background:white;border-left:10px solid;padding:16px;border-radius:6px}article b,article small{display:block}article b{font-size:30px}.note{background:#fff6df;border-left:5px solid #b67e23;padding:16px}select,input{font:inherit;padding:10px;max-width:100%;box-sizing:border-box}.controls{display:flex;gap:20px;flex-wrap:wrap;margin:24px 0}label{display:flex;flex-direction:column;gap:5px}table{width:100%;border-collapse:collapse;background:white}th,td{padding:10px;text-align:left;border-bottom:1px solid #ddd}td span{display:inline-block;width:14px;height:14px;margin-right:8px}section{margin:32px 0}.table-wrap{overflow:auto}small{color:#526174}
</style></head><body><main><nav><a href="index.html">← Parking map</a> · <a href="sign-classifications.html">Detailed sign types</a></nav><h1>Does this curb allow parking?</h1><p>Four categories applied to <strong>75,329 native parking-zone records</strong>.</p><div class="cards">CARDS</div><p class="note"><strong>These describe individual posted rules, not permission to park right now.</strong> A curb can have overlapping rules. Red restrictions apply during their recorded schedules; green rules still require payment, permits, or time limits. A blank or unmatched rule never means unrestricted parking.</p><section><h2>How to read the categories</h2><ul><li><strong>Parking prohibited:</strong> no parking, no standing, no stopping, bike-lane restrictions, or scheduled/event restrictions such as sweeping and snow emergencies.</li><li><strong>Parking permitted with conditions:</strong> paid, time-limited, or residential-permit rules supported by matched signs.</li><li><strong>Reserved / special use:</strong> accessible, residents-only, official, diplomatic, loading, bus, or other designated uses.</li><li><strong>Unknown:</strong> unmatched signs, unresolved exceptions, modifier-only plaques, ambiguous meanings, or incompatible categories.</li></ul><p>Schedules, user restrictions, exceptions, source IDs, and review flags remain attached in the categorized data. Existing parking ratios and reviewed road/access exclusions are unchanged.</p></section><section><h2>Coverage and timing</h2><ul>TIMING</ul><p>The separate segmented layer has UNKNOWN_SEG unmatched records. Another UNKNOWN_NOZONE NoZone records also remain unknown. These are not added to the 75,329-zone total, and record counts are not unique curb lengths.</p></section><section><h2>Filter categorized zones by sign code</h2><p>Totals below count zone records, not individual signs or parking spaces. A code can appear in more than one category when its sign attachment differs.</p><div class="controls"><label>Parking category<select id="category"><option value="all">All four categories</option>OPTIONS</select></label><label>Sign code<input id="code" type="search" placeholder="Search code"></label></div><p id="result" role="status"></p><div class="table-wrap"><table><thead><tr><th>Sign code</th><th>Curb-rule category</th><th>Zone records</th></tr></thead><tbody>ROWS</tbody></table></div></section><p>Method: <a href="https://github.com/openmobilityfoundation/curb-data-specification/tree/1.1.0/curbs">CDS-aligned rules</a> from <a href="https://maps2.dcgis.dc.gov/dcgis/rest/services/DDOT/Signworks/FeatureServer/3">DDOT Signworks native zones</a>. Display colors are project choices.</p><script>
const category=document.querySelector('#category'),code=document.querySelector('#code');
function filter(){let groups=0,count=0;for(const row of document.querySelectorAll('tbody tr')){const visible=(category.value==='all'||row.dataset.category===category.value)&&row.cells[0].textContent.toLowerCase().includes(code.value.toLowerCase());row.hidden=!visible;if(visible){groups++;count+=Number(row.cells[2].textContent.replaceAll(',',''))}}document.querySelector('#result').textContent=count.toLocaleString()+' zone records across '+groups+' code/category groups'}
category.addEventListener('change',filter);code.addEventListener('input',filter);filter();
</script></main></body></html>"""
    timing_labels = {
        "all_week_as_recorded": "All week as recorded; exceptions and overlapping rules still apply",
        "conditional_schedule": "Conditional schedule (sweeping, snow, school, or events)",
        "scheduled_hours": "Specified days or hours",
        "schedule_unresolved": "Schedule unresolved",
    }
    timing = "".join(
        f"<li>{html.escape(timing_labels.get(k,k))}: <strong>{v:,}</strong></li>"
        for k, v in summary["timing_counts"].items()
    )
    for key, value in {
        "CARDS": cards,
        "OPTIONS": options,
        "ROWS": rows,
        "TIMING": timing,
        "UNKNOWN_SEG": f'{summary["unknown_native_segment_records"]:,}',
        "UNKNOWN_NOZONE": f'{summary["unknown_nozone_records"]:,}',
    }.items():
        text = text.replace(key, value)
    Path(path).write_text(text)


if __name__ == "__main__":
    import sys

    render(json.loads(Path(sys.argv[1]).read_text()), sys.argv[2])
