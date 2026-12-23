"""print full abstracts for arXiv ids: python3 -I arxiv_abs.py 2606.31580 ..."""
import sys, urllib.request, re, time
url = 'http://export.arxiv.org/api/query?id_list=' + ','.join(sys.argv[1:]) + '&max_results=50'
x = ''
for _ in range(4):
    try:
        x = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'research-script'}), timeout=60).read().decode(); break
    except Exception as e:
        time.sleep(5)
for e in re.findall(r'<entry>(.*?)</entry>', x, re.S):
    g = lambda t: re.sub(r'\s+', ' ', (re.search(rf'<{t}>(.*?)</{t}>', e, re.S) or [None, ''])[1]).strip()
    print(f"### {g('id').split('/abs/')[-1]} {g('published')[:10]} | {g('title')}\n{g('summary')}\n")
