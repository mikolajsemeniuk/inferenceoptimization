# Fetch arXiv abstract pages (not the API): python3 -I absget.py id1 id2 ...
import sys, time, urllib.request, re, html
for n, i in enumerate(sys.argv[1:]):
    if n: time.sleep(3)
    try:
        x = urllib.request.urlopen(urllib.request.Request("https://arxiv.org/abs/" + i, headers={"User-Agent": "Mozilla/5.0 (research-script)"}), timeout=40).read().decode("utf8", "ignore")
    except Exception as e:
        print(i, "ERROR", e); continue
    t = re.search(r'<meta name="citation_title" content="(.*?)"', x); d = re.search(r'<meta name="citation_date" content="(.*?)"', x)
    a = re.search(r'<meta name="citation_abstract" content="(.*?)"\s*/?>', x, re.S)
    print(i, d.group(1) if d else "?", html.unescape(t.group(1)) if t else "?")
    print("    " + (" ".join(html.unescape(a.group(1)).split())[:1300] if a else "no abstract")); print()
