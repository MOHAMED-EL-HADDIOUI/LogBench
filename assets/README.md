# Visual Assets

This directory contains visual assets for documentation and marketing.

## Required Assets

| File | Description | Status |
|------|-------------|--------|
| `architecture.png` | System architecture diagram | Placeholder |
| `workflow.png` | Data flow diagram | Placeholder |
| `report-example.png` | Example report output | Placeholder |
| `dashboard.png` | Dashboard screenshot | Placeholder |
| `logo.png` | Project logo | Placeholder |

## Generating Assets

Assets should be generated from actual LogBench output:

```bash
# Generate a report to screenshot
logbench demo

# Capture report HTML
open reports/demo/report.html
```

## Guidelines

- Use consistent branding colors (#4C72B0 primary)
- Export at 2x resolution for retina displays
- Keep file sizes under 500KB
- Use PNG for diagrams, SVG for logos
