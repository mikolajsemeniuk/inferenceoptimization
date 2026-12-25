# Verify arXiv ids through the public API and print title + date. Usage: python3 -I arxiv_ids.py id1 id2 ...
import sys, time, urllib.request, xml.etree.ElementTree as ET
ids = sys.argv[1:]
ns = {'a': 'http://www.w3.org/2005/Atom'}
for i in range(0, len(ids), 20):
    chunk = ids[i:i+20]
    url = 'https://export.arxiv.org/api/query?max_results=40&id_list=' + ','.join(chunk)
    req = urllib.request.Request(url, headers={'User-Agent': 'generic-research-client'})
    xml = urllib.request.urlopen(req, timeout=60).read()
    open('results/api/ids_%d.xml' % i, 'wb').write(xml)
    root = ET.fromstring(xml)
    found = {}
    for e in root.findall('a:entry', ns):
        t = e.find('a:title', ns)
        if t is None: continue
        eid = e.find('a:id', ns).text.rsplit('/', 1)[-1].split('v')[0]
        found[eid] = (e.find('a:published', ns).text[:10], ' '.join(t.text.split()))
    for c in chunk:
        print(c, *found.get(c, ('MISSING', '')), sep=' | ')
    time.sleep(3)
