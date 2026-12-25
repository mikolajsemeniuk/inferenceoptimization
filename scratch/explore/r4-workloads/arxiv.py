# arXiv API helper: verify ids, run keyword searches. Generic client name, no personal data.
# Usage: python3 -I arxiv.py ids 2402.05099 2402.14808 ...
#        python3 -I arxiv.py q 'all:"shared prefix" AND all:decode' [max]
import sys, time, urllib.request, urllib.parse, re, html, hashlib, os
API = "https://export.arxiv.org/api/query?"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "api")
def get(params):
    url = API + urllib.parse.urlencode(params)
    key = os.path.join(OUT, hashlib.md5(url.encode()).hexdigest() + ".xml")
    if os.path.exists(key):
        return open(key, encoding="utf-8").read()
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-script/1.0"})
            txt = urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
            open(key, "w", encoding="utf-8").write(txt)
            time.sleep(3.1)
            return txt
        except Exception as e:
            time.sleep(8 * (attempt + 1))
    return ""
def entries(txt):
    res = []
    for e in re.findall(r"<entry>(.*?)</entry>", txt, flags=re.S):
        g = lambda tag: html.unescape(re.sub(r"\s+", " ", (re.search(rf"<{tag}>(.*?)</{tag}>", e, flags=re.S) or [None, ""])[1])).strip()
        res.append({"id": g("id").split("/abs/")[-1], "title": g("title"), "published": g("published")[:10], "summary": g("summary")})
    return res
mode = sys.argv[1]
if mode == "ids":
    ids = sys.argv[2:]
    for i in range(0, len(ids), 20):
        for e in entries(get({"id_list": ",".join(ids[i:i+20]), "max_results": 20})):
            print(f"{e['id']:16s} {e['published']}  {e['title']}")
elif mode == "abs":
    for e in entries(get({"id_list": ",".join(sys.argv[2:]), "max_results": 20})):
        print(f"## {e['id']} {e['published']} {e['title']}\n{e['summary']}\n")
else:
    q = sys.argv[2]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 15
    for e in entries(get({"search_query": q, "max_results": n, "sortBy": "submittedDate", "sortOrder": "descending"})):
        print(f"{e['id']:16s} {e['published']}  {e['title']}")
