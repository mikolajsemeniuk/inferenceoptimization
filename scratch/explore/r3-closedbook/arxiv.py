# arXiv API search helper: python3 -I arxiv.py "query 1" "query 2" ...  (prints id, date, title; -a adds abstracts)
import sys, time, urllib.request, urllib.parse, re
args = [a for a in sys.argv[1:] if a != "-a"]; ab = "-a" in sys.argv
for qi, qs in enumerate(args):
    if qi: time.sleep(3.2)
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"search_query": qs, "max_results": 12, "sortBy": "relevance"})
    try:
        x = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-script/1.0"}), timeout=40).read().decode()
    except Exception as e:
        print("##", qs, "ERROR", e); continue
    print("##", qs)
    for e in re.findall(r"<entry>(.*?)</entry>", x, re.S):
        i = re.search(r"<id>http://arxiv.org/abs/(.*?)</id>", e).group(1); t = " ".join(re.search(r"<title>(.*?)</title>", e, re.S).group(1).split())
        d = re.search(r"<published>(.*?)T", e).group(1)
        print(f"  {i:14s} {d} {t}")
        if ab: print("      " + " ".join(re.search(r"<summary>(.*?)</summary>", e, re.S).group(1).split())[:700])
