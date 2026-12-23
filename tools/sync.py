"""아티팩트 '기출&자작'의 문항 데이터와 그림을 사이트 파일(data.json, img*/)로 옮긴다.
python3 -I tools/sync.py DB파일[,DB파일...] 파일목록.json 그림찾을폴더 [--apply]
--apply 없이 실행하면 바뀔 내용과 새로 받아야 할 그림(MISSING)만 출력한다."""
import hashlib, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
apply = '--apply' in sys.argv
force = '--allow-many-deletes' in sys.argv
dbs, listing, imgdir = [a for a in sys.argv[1:] if not a.startswith('--')]
SAFE = re.compile(r'fig/[A-Za-z0-9_][A-Za-z0-9_./-]*\.(png|jpg|jpeg|webp|svg|gif)$')


def site_path(p):
    x = 0
    for c in p:
        x = (x * 37 + ord(c)) % 1000033
    return 'img%d/%s' % (x % 6 + 1, re.sub(r'^fig/', '', p).replace('/', '-'))


def sha(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def load_listing(path):
    j = json.load(open(path, encoding='utf-8'))
    if isinstance(j, list):  # 도구 결과 묶음 형식
        for part in j:
            try:
                k = json.loads(part.get('text', ''))
            except ValueError:
                continue
            if isinstance(k, dict) and 'files' in k:
                return k['files']
        sys.exit('STOP 파일 목록을 읽지 못함')
    return j['files']


docs = []
for f in dbs.split(','):
    for line in open(f, encoding='utf-8'):
        if line.startswith('{'):
            d = json.loads(line)
            if 'id' in d and 'data' not in d:
                sys.exit('STOP 내용이 빠진 문항: ' + d['id'])
            if 'id' in d:
                docs.append(d)
if len({d['id'] for d in docs}) != len(docs):
    sys.exit('STOP 같은 문항이 두 번 들어 있음')

need, out = {}, []


def use(p):
    if not SAFE.match(p) or '..' in p:
        sys.exit('STOP 허용되지 않는 그림 경로: ' + p)
    s = site_path(p)
    if need.get(s, p) != p:
        sys.exit('STOP 그림 이름 충돌: ' + s)
    need[s] = p
    return s


for d in docs:
    o = {'id': d['id'], **d['data']}
    if o.get('fig'):
        o['fig'] = use(o['fig'])
    if o.get('sol'):
        o['sol'] = re.sub(r'(!\[[^\]]*\]\()([^)]+)(\))',
                          lambda m: m[1] + use(m[2]) + m[3] if m[2].startswith('fig/') else m[0], o['sol'])
    out.append(o)

data = os.path.join(ROOT, 'data.json')
raw = open(data, encoding='utf-8').read()
old = {x['id']: x for x in json.loads(raw)}
new = {x['id']: x for x in out}
added = [i for i in new if i not in old]
gone = [i for i in old if i not in new]
changed = [i for i in new if i in old and new[i] != old[i]]
if not out or (len(gone) > max(10, len(old) // 10) and not force):
    sys.exit('STOP 사라지는 문항이 너무 많음: %d개' % len(gone))

files = {f['path']: f.get('sha256') for f in load_listing(listing)}
absent = [p for p in need.values() if not files.get(p)]
if absent:
    sys.exit('STOP 아티팩트에 없는 그림: ' + ', '.join(absent[:20]))
todo = {s: p for s, p in need.items()
        if not os.path.exists(os.path.join(ROOT, s)) or sha(os.path.join(ROOT, s)) != files[p]}
found = {}
if todo:
    for base, _, names in os.walk(imgdir):
        for n in names:
            q = os.path.join(base, n)
            if os.path.isfile(q) and not os.path.islink(q):
                found[sha(q)] = q
missing = [p for p in todo.values() if files[p] not in found]
stale = [r + '/' + n for r in sorted(os.listdir(ROOT)) if re.fullmatch(r'img[1-6]', r)
         for n in os.listdir(os.path.join(ROOT, r)) if r + '/' + n not in need]

print('추가 %d · 수정 %d · 삭제 %d · 새 그림 %d · 지울 그림 %d · 전체 %d'
      % (len(added), len(changed), len(gone), len(todo), len(stale), len(out)))
for p in missing:
    print('MISSING', p)
if not apply:
    sys.exit(0)
if missing:
    sys.exit('STOP 아직 받지 못한 그림이 있음')
for s, p in todo.items():
    os.makedirs(os.path.dirname(os.path.join(ROOT, s)), exist_ok=True)
    with open(found[files[p]], 'rb') as a, open(os.path.join(ROOT, s), 'wb') as b:
        b.write(a.read())
if added or changed or gone:
    with open(data, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
for s in stale:
    os.remove(os.path.join(ROOT, s))
print('적용함')
