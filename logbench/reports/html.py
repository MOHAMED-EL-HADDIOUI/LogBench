"""HTML report generation."""

from __future__ import annotations

import html
from pathlib import Path

from logbench.models import Report


class HTMLReporter:
    """Generate HTML evaluation reports."""

    def __init__(self, output_dir: str = "reports") -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(self, report: Report, chart_paths: list[str] | None = None) -> str:
        """Generate HTML report. Returns output file path."""
        charts_html = ""
        if chart_paths:
            for cp in chart_paths:
                import base64

                p = Path(cp)
                if p.exists():
                    data = p.read_bytes()
                    b64 = base64.b64encode(data).decode()
                    ext = p.suffix.lstrip(".")
                    mime = {"png": "image/png", "jpg": "image/jpeg"}.get(ext, "image/png")
                    charts_html += f'<img src="data:{mime};base64,{b64}" style="max-width:100%;margin:10px 0;" />\n'

        html_doc = f"""\
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'">
    <title>{html.escape(report.title)}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 1200px; margin: 0 auto; padding: 20px; background: #f5f5f5; }}
        h1 {{ color: #333; border-bottom: 2px solid #4C72B0; padding-bottom: 10px; }}
        h2 {{ color: #4C72B0; margin-top: 30px; }}
        table {{ border-collapse: collapse; width: 100%; margin: 10px 0; background: white; }}
        th, td {{ border: 1px solid #ddd; padding: 8px 12px; text-align: left; }}
        th {{ background: #4C72B0; color: white; }}
        tr:nth-child(even) {{ background: #f9f9f9; }}
        .metric {{ display: inline-block; background: white; border-radius: 8px; padding: 15px 25px; margin: 5px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); text-align: center; }}
        .metric .value {{ font-size: 2em; font-weight: bold; color: #4C72B0; }}
        .metric .label {{ color: #666; font-size: 0.9em; }}
        .edge {{ background: #fff3cd; border-left: 4px solid #ffc107; padding: 10px; margin: 5px 0; border-radius: 4px; }}
        pre {{ background: white; padding: 15px; border-radius: 8px; overflow-x: auto; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
    </style>
</head>
<body>
    <h1>{html.escape(report.title)}</h1>
    <p><em>Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M:%S')}</em></p>

    <div>
        <div class="metric"><div class="value">{report.total_traces:,}</div><div class="label">Total Traces</div></div>
        <div class="metric"><div class="value">{report.unique_intents}</div><div class="label">Unique Intents</div></div>
        <div class="metric"><div class="value">{report.total_clusters}</div><div class="label">Clusters</div></div>
        <div class="metric"><div class="value">{report.edge_cases}</div><div class="label">Edge Cases</div></div>
        <div class="metric"><div class="value">{report.avg_judge_score:.1f}</div><div class="label">Avg Score</div></div>
        <div class="metric"><div class="value">{report.hallucination_pct:.1%}</div><div class="label">Hallucination %</div></div>
    </div>

    {charts_html}

    <h2>Sections</h2>
    {"".join(f"<h3>{html.escape(name)}</h3><pre>{html.escape(content)}</pre>" for name, content in report.sections.items())}
</body>
</html>"""

        output_path = self.output_dir / f"report_{report.period}.html"
        output_path.write_text(html_doc, encoding="utf-8")
        return str(output_path)
