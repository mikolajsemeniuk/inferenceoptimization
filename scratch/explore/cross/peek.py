import json,sys
def short(v):
    s=json.dumps(v,ensure_ascii=False)
    return s if len(s)<300 else s[:200]+' ... '+s[-100:]+' [len %d]'%len(s)
for p in sys.argv[2:]:
    print('=====',p)
    with open(p) as f:
        lines=f.readlines()
    print('rows',len(lines))
    for i in [int(x) for x in sys.argv[1].split(',')]:
        r=json.loads(lines[i])
        for k,v in r.items(): print('  ',k,':',short(v))
        print()
