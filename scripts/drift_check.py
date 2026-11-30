#!/usr/bin/env python3.13
"""대체어 몰림 검사 — 고치기 전후 판을 비교해 한 권 안에서 갑자기 늘어난 낱말 · 어미 · 틀을 찾는다 (2026-10-26).

왜: 지양어를 하나씩 바꾸면 대체어가 한 낱말로 몰린다. 2026-10-26 확인 회차에서 문체 독자가 찾은
새 blocker 의 절반이 이것이었다(「확인」 → 「비교」 12 → 21, 「말투」 → 「표현」 뒤 「나타내다」 0 → 9, 「판단」 → 「정하다」
14 → 20, 「그래서」 → 「-므로,」 1 → 8, 「1 에 가까워」 → 「1 쪽으로」 0 → 5). lint 는 등록된 표현만 잡아 이것을 못 본다.

사용
    python3.13 drift_check.py <고치기 전 nb> <고친 nb> [--min-add 3] [--ratio 2] [--top 15] [--json]
    python3.13 drift_check.py --demo

세는 것(학생이 읽는 마크다운 · raw 셀, 코드 셀 제외)
  · 낱말: Kiwi 형태소 분석의 동사 · 형용사 · 부사와 「명사 + 하다 · 되다」(「비교하다 · 확인하다」). 내용 명사는 세지 않는다.
  · 어미: 연결 어미(EC) 「-므로 · -어서 · -지만 …」와 연결 부사(그래서 · 따라서 · 다만 …).
  · 틀: 어절 세 개가 이어진 꼴이 고친 판에만 3번 이상.
  늘어난 수가 --min-add 이상이고, 권 크기로 나눈 비율이 --ratio 배 이상인 것(전에 0 이면 그대로)을 「몰림 후보」로 낸다.
종료: 늘 0(보고 도구). 「몰림 후보 N건」이 끝 줄이다. 고치는 사람은 후보마다 「문장마다 하는 일대로 다시 썼는가」를 판단한다.
"""
import collections
import json
import re
import sys

STOP = {'하다', '있다', '되다', '이다', '없다', '않다', '같다', '수', '것', '때', '등', '그', '이', '더', '안', '못', '또', '위', '중',
        '년', '월', '일', '개', '건', '번', '명', '점', '쪽'}  # 「쪽」은 lint 몫
CONNECT_ADV = ('그래서', '따라서', '즉', '다만', '그러나', '하지만', '반면', '그러면', '또한', '그리고', '한편', '이때')
TAGS = {'NNG', 'VV', 'VA', 'MAG'}
_KIWI = None


def kiwi():
    global _KIWI
    if _KIWI is None:
        from kiwipiepy import Kiwi
        _KIWI = Kiwi()
    return _KIWI


def visible_text(nb):
    out = []
    for c in nb.get('cells', []):
        if c.get('cell_type') == 'code':
            continue
        s = c.get('source', '')
        s = ''.join(s) if isinstance(s, list) else s
        s = re.sub(r'(?s)```.*?```', ' ', s)
        s = re.sub(r'<[^>]+>', ' ', s)
        s = re.sub(r'\$[^$]*\$', ' ', s)
        out.append((c.get('id'), s))
    return out


def counts(cells):
    """용언 · 부사 · 「명사 + 하다/되다」 · 연결 어미 · 문단 첫 이음말만 센다(내용 명사는 다시 쓰면 늘 바뀌어 잡음이 된다)."""
    lem, cell_of = collections.Counter(), collections.defaultdict(set)
    tri = collections.Counter()
    for cid, s in cells:
        toks = kiwi().tokenize(s)
        for i, tok in enumerate(toks):
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            if tok.tag == 'NNG' and nxt is not None and nxt.tag in ('XSV', 'XSA') and nxt.start == tok.start + tok.len:
                k = tok.form + nxt.form + '다'
            elif tok.tag in ('VV', 'VA'):
                k = tok.form + '다'
            elif tok.tag == 'MAG':
                k = tok.form
            elif tok.tag == 'EC' and tok.form in ('므로', '어서', '아서', '지만', '는데', '으므로', '니까', '면서', '도록'):
                k = '-' + tok.form
            else:
                continue
            if k in STOP:
                continue
            lem[k] += 1
            cell_of[k].add(cid)
        for para in re.split(r'\n\s*\n', s):
            words = re.findall(r'[가-힣A-Za-z0-9·]+', re.sub(r'「[^」]*」', ' ', para))   # 인용한 제목 · 보기는 틀로 세지 않는다
            if words and words[0].rstrip(',') in CONNECT_ADV:
                lem['(문단 첫머리) ' + words[0].rstrip(',')] += 1
            for i in range(len(words) - 2):
                tri[' '.join(words[i:i + 3])] += 1
    return lem, cell_of, tri


def drift(before, after, min_add=3, ratio=2.0, top=15):
    b, _, bt = counts(visible_text(before))
    a, cells, at = counts(visible_text(after))
    nb_, na_ = max(1, sum(b.values())), max(1, sum(a.values()))      # 권 크기가 달라도 비율로 비교
    rows = []
    for k, n in a.items():
        m = b.get(k, 0)
        if n - m >= min_add and (m == 0 or (n / na_) / (m / nb_) >= ratio):
            rows.append(dict(kind='낱말', key=k, before=m, after=n, cells=sorted(c for c in cells[k] if c)[:6]))
    for k, n in at.items():
        if n >= 3 and bt.get(k, 0) == 0 and not re.search(r'\d', k):
            rows.append(dict(kind='틀', key=k, before=0, after=n, cells=[]))
    rows.sort(key=lambda r: -(r['after'] - r['before']))
    return rows[:top]


def main(argv):
    if '--demo' in argv:
        return demo()
    a = list(argv)

    def opt(name, d, f=float):
        return f(a[a.index(name) + 1]) if name in a and a.index(name) + 1 < len(a) else d
    files = [x for x in a if x.endswith('.ipynb')]
    if len(files) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    before, after = (json.load(open(p, encoding='utf-8')) for p in files)
    rows = drift(before, after, int(opt('--min-add', 3)), opt('--ratio', 2.0), int(opt('--top', 15)))
    if '--json' in a:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            print(f"· {r['kind']} 「{r['key']}」 {r['before']} → {r['after']}" + (f"  셀 {', '.join(r['cells'])}" if r['cells'] else ''))
    print(f'몰림 후보 {len(rows)}건')
    return 0


def demo():
    ok = True

    def t(name, cond):
        nonlocal ok
        ok &= bool(cond)
        print(('✓ ' if cond else '✗ ') + name)

    def nb(texts):
        return {'cells': [{'cell_type': 'markdown', 'id': f'c{i}', 'source': s} for i, s in enumerate(texts)]}
    before = nb(['두 값을 확인합니다.', '결과를 확인합니다.', '표를 봅니다.', '그림을 봅니다.'])
    after = nb(['두 값을 비교합니다.', '결과를 비교합니다.', '표를 비교합니다.', '그림을 비교합니다.'])
    rows = drift(before, after)
    t('발동 — 「비교하다」 0 → 4 를 몰림 후보로', any(r['key'] == '비교하다' and r['after'] == 4 for r in rows))
    t('무발동 — 같은 판끼리는 후보 0', drift(before, before) == [])
    t('줄어든 낱말은 후보가 아님', not any(r['key'] == '확인하다' for r in rows))
    print('DEMO OK' if ok else 'DEMO FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
