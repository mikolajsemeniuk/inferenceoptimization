"""Prior-art helper: query the public arXiv API (no key) and print id, date, title, first 300 chars of the abstract.
usage: python3 -I arxiv.py 'all:"early exit" AND all:reasoning AND all:load' [max]"""
import sys, urllib.request, urllib.parse, re, time
q = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 12
url = 'http://export.arxiv.org/api/query?' + urllib.parse.urlencode({'search_query': q, 'start': 0, 'max_results': n, 'sortBy': 'relevance'})
for attempt in range(3):
    try:
        x = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'research-script'}), timeout=40).read().decode(); break
    except Exception as e:
        x = ''; time.sleep(4)
es = re.findall(r'<entry>(.*?)</entry>', x, re.S)
print(f'## {q}  ({len(es)} results)')
for e in es:
    g = lambda t: re.sub(r'\s+', ' ', (re.search(rf'<{t}>(.*?)</{t}>', e, re.S) or [None, ''])[1]).strip()
    print(f"- {g('id').split('/abs/')[-1]} {g('published')[:10]} | {g('title')} | {g('summary')[:300]}")
