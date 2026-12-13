"""Inline data/metrics.json into src/template.html -> index.html (a single deployable file)."""
import json
t = open("src/template.html").read()
t = t.replace("/*CHARTJS*/", open("src/vendor/chart.umd.js").read())  # Chart.js v4.4.1 (MIT), inlined so the page works offline
open("index.html", "w").write(t.replace("/*METRICS*/", json.dumps(json.load(open("data/metrics.json")))))
print("built index.html")
