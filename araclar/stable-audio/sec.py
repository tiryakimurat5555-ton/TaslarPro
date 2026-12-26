# Her ses için en yüksek puanlı adayı seçer: python sec.py <secilen.json> <puan.json ...>. elle.txt: "<ad> <aday no>" satırları seçimi ezer.
import sys, json, os, collections
D = {}
for f in sys.argv[2:]: D.update(json.load(open(f)))
E = {}
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'elle.txt')
if os.path.exists(p): E = dict(l.split()[:2] for l in open(p) if l.strip() and l[0] != '#')
G = collections.defaultdict(list)
def puan(d):
    p = d['puan']
    if d['sinif'] not in ('ortam', 'dongu', 'adim', 'kosu'):
        p -= .15 * max(0, d['pes'] - 50) / 50           # telefonda duyulmaz
        p -= .10 * max(0, d['tiz'] - 40) / 60           # kulak tırmalar
    return p
for k, d in D.items(): G[d['ad']].append((puan(d), k, d))
S = {}
for a, v in sorted(G.items()):
    v.sort(key=lambda x: -x[0]); s = v[0]
    if a in E: s = [x for x in v if x[1].rsplit('_', 1)[1] == E[a]][0]
    S[a] = dict(no=s[1], sinif=s[2]['sinif'], bas=s[2]['bas'], son=s[2]['son'], puan=round(s[0], 3), clap=s[2]['clap'])
json.dump(S, open(sys.argv[1], 'w'), ensure_ascii=False, indent=0)
print(len(S), 'ses; en zayıflar:', ', '.join(f"{a} {d['puan']}" for a, d in sorted(S.items(), key=lambda x: x[1]['puan'])[:40]))
