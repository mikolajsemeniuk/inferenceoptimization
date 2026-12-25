# Keyword search on the arXiv API. Usage: python3 -I arxiv_search.py 'all:"shared prefix" AND all:speculative' ...
import sys, time, urllib.request, urllib.parse, xml.etree.ElementTree as ET
ns = {'a': 'http://www.w3.org/2005/Atom'}
for n, q in enumerate(sys.argv[1:]):
    url = 'https://export.arxiv.org/api/query?sortBy=submittedDate&sortOrder=descending&max_results=12&search_query=' + urllib.parse.quote(q)
    req = urllib.request.Request(url, headers={'User-Agent': 'generic-research-client'})
    try:
        xml = urllib.request.urlopen(req, timeout=60).read()
    except Exception as e:
        print('##', q, 'ERROR', e); time.sleep(5); continue
    root = ET.fromstring(xml)
    print('##', q)
    for e in root.findall('a:entry', ns):
        eid = e.find('a:id', ns).text.rsplit('/', 1)[-1]
        print('  ', eid, e.find('a:published', ns).text[:10], ' '.join(e.find('a:title', ns).text.split())[:150])
    time.sleep(3.2)
