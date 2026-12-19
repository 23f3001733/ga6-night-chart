import os, re, json, base64, urllib.request, urllib.parse

link = os.environ["GA6_CHART_LINK"]
key = os.environ["GEMINI_API_KEY"]

if os.path.exists("report.json"):
    print("report.json already exists, stopping"); raise SystemExit

def get(u):
    req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
    r = urllib.request.urlopen(req, timeout=30)
    return r.read(), r.headers.get("Content-Type", "")

try:
    body, ctype = get(link)
except Exception as e:
    print("could not open chart:", e); raise SystemExit

parts = []
if ctype.startswith("image/") and "svg" not in ctype:
    parts.append({"inline_data": {"mime_type": ctype.split(";")[0],
                                  "data": base64.b64encode(body).decode()}})
else:
    text = body.decode("utf-8", "ignore")
    if "No chart currently available" in text:
        print("chart closed"); raise SystemExit
    m = re.search(r'data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)', text)
    s = re.search(r'<img[^>]+src="([^"]+)"', text)
    if m:
        parts.append({"inline_data": {"mime_type": "image/" + m.group(1), "data": m.group(2)}})
    elif s:
        img, t = get(urllib.parse.urljoin(link, s.group(1)))
        parts.append({"inline_data": {"mime_type": t.split(";")[0] or "image/png",
                                      "data": base64.b64encode(img).decode()}})
    else:
        parts.append({"text": "Chart page content:\n" + text[:60000]})

prompt = ("This is a revenue chart with 12 dates labelled D01 to D12. Read the exact revenue "
          "for each date in whole dollars. Use gridlines and axis labels carefully. "
          'Return ONLY JSON like {"assignment":"<ID shown on the chart>","values":{"D01":12345,...,"D12":67890}} '
          "with integers only.")
parts.append({"text": prompt})

req = urllib.request.Request(
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key=" + key,
    data=json.dumps({"contents": [{"parts": parts}]}).encode(),
    headers={"Content-Type": "application/json"})
try:
    out = json.load(urllib.request.urlopen(req, timeout=120))
    reply = out["candidates"][0]["content"]["parts"][0]["text"]
    data = json.loads(re.search(r"\{.*\}", reply, re.S).group(0))
    vals = {f"D{i:02d}": int(data["values"][f"D{i:02d}"]) for i in range(1, 13)}
    assignment = str(data["assignment"])
except Exception as e:
    print("could not read chart:", e); raise SystemExit

json.dump({"assignment": assignment, "values": vals}, open("report.json", "w"))
open("README.md", "w").write("Report for the GA6 night chart question. Files: report.json, extract.txt.\n")
open("extract.txt", "w").write(
    "1. Open the GA6 chart link (kept as a private secret).\n"
    "2. Send the chart to a vision AI and read the assignment ID and D01-D12 in whole dollars.\n"
    "3. Write report.json, README.md, extract.txt.\n"
    "4. Commit, push, and submit the permalink with the full commit ID.\n"
    "Script: fetch.py run by GitHub Actions every 5 minutes.\n")
print("report saved")
