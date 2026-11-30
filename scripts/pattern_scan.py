#!/usr/bin/env python3.13
"""일반 한국어 AI 티(general-patterns.md)가 발동 조건을 넘는 곳을 센다(2026-10-14, house-tone v3).

사용: python3.13 pattern_scan.py <노트북 · .md · .txt ...> [--cells 5,6,8] [--json]
      python3.13 pattern_scan.py --demo

lint · validate 는 이 과정이 정한 낱말을 잡고, frame_scan 은 문장 틀 되풀이를 잡는다. 이 도구는 그 밖의 일반 번역투 ·
관용구(분열문 「~하는 것은 ~입니다」 · 대명사 「이것 · 우리가」 · 이중 피동 · 「~에 대해」 밀집 · 「~가 아니라」 대구 …)를
`.claude/skills/house-tone/references/general-patterns.md` 의 「발동」 칸 기준으로 센다.
10-14 비교 시험 T2: tone-editor 가 이 과정 규칙만 진단하고 분열문 6곳 · 대명사를 놓쳐, 일반 편집자 판정에서 humanize 경로에 졌다.
그래서 humanize 의 정량 점수처럼 「무엇이 몇 번, 어디에」를 먼저 보여 준다. 발동한 패턴만 고칠 대상이다(한 번 나온 것은 고치지 않는다).

보는 글: 마크다운 · raw 셀(코드 펜스 · 수식 · 칩 · HTML 태그 · 표 줄은 뺀다). 종료 코드: 0(보고만 한다).

패턴의 번호와 이름은 humanize-korean v2.3.2(epoko77-ai/im-not-ai, MIT 라이선스)의 분류를 따른다(저장소의 NOTICE).
"""
import json, os, re, sys, collections

FENCE = re.compile(r'```[\s\S]*?```')
MATH = re.compile(r'\$\$[\s\S]*?\$\$|\$[^$\n]+\$')
CHIP = re.compile(r'`[^`\n]*`')
TAG = re.compile(r'<[^>\n]*>')
J = r'(?![가-힣])'          # 낱말 끝
B = r'(?<![가-힣])'         # 낱말 머리

#  (번호, 이름, 정규식, 범위, 발동 횟수) — 범위: 'any'(1번부터) · 'doc'(글 전체) · 'par'(한 문단)
PATTERNS = [
    ('A-1', '「~에 대해(서)」', r'에\s?대해(?:서)?' + J, 'par', 3),
    ('A-2', '「~를 통해」', r'(?:을|를)\s?통(?:해|하여)' + J, 'par', 3),
    ('A-3', '「~에 있어(서)」', r'에\s?있어(?:서)?' + J, 'any', 1),
    ('A-4', '「~라는 점에서」', r'라는\s?점에서', 'doc', 3),
    ('A-5', '「~와 관련하여 · 관련된」', r'(?:와|과)\s?관련(?:하여|해|된|한)', 'doc', 3),
    ('A-6', '「~을 바탕으로 · 기반하여」', r'(?:을|를)\s?바탕으로|에\s?기반(?:하여|해|한)', 'doc', 3),
    ('A-7', '「가지고 있다」', r'(?:을|를)\s?가지고\s?있', 'any', 1),
    ('A-8', '이중 피동 「되어지다」', r'되어지|되어져|(?<![가-힣])지게\s?된다', 'any', 1),
    ('A-9', '「~에 의해」 피동', r'에\s?의해(?:서)?' + J, 'doc', 2),
    ('A-12', '「이루어지다 · 만들어지다」', r'이루어(?:지|져|졌)|만들어(?:지|져|졌)', 'doc', 3),
    ('A-16', '대명사 · 우리', B + r'(?:이것|그것|이들|그들|우리)(?:은|는|이|가|을|를|의|에게|에|도|만|으로|로)?' + J
     + r'|' + B + r'이는' + J, 'any', 1),
    ('A-19', '이중 조사 「~에서의 · ~으로의」', r'(?:에서의|으로의|에로의|에의|으로부터의|로부터의)' + J, 'any', 1),
    ('A-20', '「~되고 있다 · ~지고 있다」', r'(?:되고|지고)\s?있', 'par', 3),
    ('A-21', '「단순한 X 를 넘어」', r'단순(?:한|히)[^.。\n]{0,20}넘어', 'any', 1),
    ('A-22', '「~은 명확하다 · 분명하다」', r'(?:명확|분명)(?:하다|합니다|한\s것)', 'any', 1),
    ('A-24', '「더 이상 ~않다」', r'더\s?이상', 'doc', 2),
    ('C-8', '「~가 아니라」 대구', r'(?:이|가)\s?아니라' + J, 'doc', 2),
    ('C-11', '연결어미 뒤 쉼표', r'[가-힣](?:고|며|지만|면서|아서|어서|는데),\s', 'doc', 3),
    ('D-1', '결산 표지(결론적으로 · 요약하면)', r'결론적으로|요약하면|정리하자면|종합하면', 'any', 1),
    ('D-2', '의의 과장(매우 중요 · 주목할 만)', r'매우\s?중요|주목할\s?만|시사하는\s?바', 'any', 1),
    ('D-3', '열거 도입(다음과 같다 · 크게 N 가지)', r'다음과\s?같(?:습니다|다|은|이)|크게\s?(?:두|세|네|2|3|4)\s?가지', 'doc', 2),
    ('D-8', '분열문 「~하는 것은 ~입니다」', r'(?:는|한|할|된|인|던)\s?(?:것|점|대상|값|일)(?:은|는)' + J
     + r'|' + B + r'(?:핵심|관건|열쇠|요점)(?:은|는)' + J, 'doc', 2),
    ('D-9', '「결국」 결산', B + r'결국' + J, 'doc', 2),
    ('D-10', '「~하는 이유다」 도치', r'(?:는|한)\s?이유(?:다|입니다)[.。]', 'any', 1),
    ('D-12', '「한계도 있다」 문패', r'(?:한계|과제|아쉬운\s?점)도\s?(?:있|남아|분명)', 'any', 1),
    ('F-1', '정도부사', B + r'(?:매우|정말|상당히|훨씬|아주|굉장히|대단히|무척)' + J, 'any', 1),
    ('F-7', '범용 정책동사', r'(?:확대|강화|개선|구축|마련|확보)(?:하|합|한|해|했|할)', 'doc', 4),
    ('G-2', '이중 완곡', r'(?:ㄹ|을|할)\s?수\s?있을\s?(?:것|수)|가능성이\s?있을\s?수', 'any', 1),
    ('H-3', '「이는 · 이 점에서」 메타 진입', B + r'(?:이는|이\s?점에서|이\s?관점에서)' + J, 'par', 3),
    ('H-4', '「즉」', B + r'즉' + J, 'doc', 3),
    ('I-2', '「주목할 점은 · ~라는 점에 있다」', r'주목할\s?점은|라는\s?점에\s?있', 'any', 1),
    ('I-3', '「~다는 것이다 · 뜻이다」 결말', r'(?:다는|라는)\s?(?:것이다|것입니다|뜻이다|뜻입니다)', 'doc', 2),
    ('I-4', '「~할 필요가 있다」', r'(?:할|해야\s?할)\s?필요가\s?있', 'doc', 3),
    ('I-7', '「~다는 분석이다 · 평가다」', r'(?:다는|라는)\s?(?:분석|평가|관측)(?:이다|입니다)', 'any', 1),
]
COMPILED = [(pid, name, re.compile(rx), scope, n) for pid, name, rx, scope, n in PATTERNS]


def cells_of(path, only=None):
    if path.endswith('.ipynb'):
        nb = json.load(open(path, encoding='utf-8'))
        for i, c in enumerate(nb['cells']):
            if c['cell_type'] in ('markdown', 'raw') and (only is None or i in only):
                s = c.get('source', '')
                yield i, ''.join(s) if isinstance(s, list) else s
    else:
        yield 0, open(path, encoding='utf-8').read()


def clean(t):
    t = FENCE.sub('\n', t)
    t = MATH.sub(' ', t)
    t = CHIP.sub(' ', t)
    t = TAG.sub(' ', t)
    return '\n'.join(l for l in t.split('\n') if not l.lstrip().startswith(('|', ':::')))


def scan(path, only=None):
    hits = collections.defaultdict(list)          # pid → [(셀, 문단 번호, 앞뒤 글)]
    for i, raw in cells_of(path, only):
        for k, par in enumerate(re.split(r'\n\s*\n', clean(raw))):
            for pid, name, rx, scope, n in COMPILED:
                for m in rx.finditer(par):
                    hits[pid].append((i, k, par[max(0, m.start() - 18):m.end() + 18].replace('\n', ' ').strip()))
    out = []
    for pid, name, rx, scope, n in COMPILED:
        hs = hits.get(pid, [])
        if not hs:
            continue
        if scope == 'par':
            per = collections.Counter((c, k) for c, k, _ in hs)
            fired_keys = {key for key, v in per.items() if v >= n}
            fired = [h for h in hs if (h[0], h[1]) in fired_keys]
        else:
            fired = hs if len(hs) >= n else []
        out.append({'번호': pid, '이름': name, '횟수': len(hs), '발동': bool(fired),
                    '기준': f"{'한 문단' if scope == 'par' else ('글 전체' if scope == 'doc' else '1번부터')} {n}번",
                    '곳': [{'셀': c, '글': g} for c, _, g in (fired or hs)[:12]]})
    return {'file': os.path.basename(path), 'patterns': out}


def show(r):
    fired = [p for p in r['patterns'] if p['발동']]
    print(f"{r['file']} | 발동한 일반 패턴 {len(fired)}개")
    for p in fired:
        print(f"  ! {p['번호']} {p['이름']} — {p['횟수']}번(기준 {p['기준']})")
        for h in p['곳'][:6]:
            print(f"      셀 {h['셀']}: …{h['글']}…")
    rest = [p for p in r['patterns'] if not p['발동']]
    if rest:
        print('    발동 안 함(참고): ' + ' · '.join(f"{p['번호']} {p['횟수']}" for p in rest))


def demo():
    import tempfile
    d = tempfile.mkdtemp()
    t = ('평균을 계산하는 것은 합을 개수로 나누는 일입니다. 분산을 구하는 것은 퍼짐을 재는 일입니다.\n\n'
         '이것은 중요합니다. 표준편차가 아니라 분산을 씁니다.\n\n'
         '모델에 대해 설명하고, 데이터에 대해 말하고, 결과에 대해 적습니다.\n\n'
         '데이터를 통해 봅니다. `x 에 대해` 는 코드 칩이라 세지 않습니다. $a 에 대해$ 도 수식이라 세지 않습니다.\n')
    p = os.path.join(d, 'x.md'); open(p, 'w', encoding='utf-8').write(t)
    r = {x['번호']: x for x in scan(p)['patterns']}
    assert r['D-8']['발동'] and r['D-8']['횟수'] == 2, r.get('D-8')
    assert r['A-16']['발동'], r.get('A-16')
    assert r['A-1']['발동'] and r['A-1']['횟수'] == 3, r.get('A-1')          # 한 문단에 3번 · 칩 · 수식 안은 세지 않는다
    assert not r['C-8']['발동'] and r['C-8']['횟수'] == 1                     # 「아니라」 한 번은 발동하지 않는다
    assert 'A-2' in r and not r['A-2']['발동']                               # 「통해」 한 번은 발동하지 않는다
    print('PASS pattern_scan demo (5 checks)')


def main(argv):
    if '--demo' in argv:
        demo(); return 0
    only = None
    if '--cells' in argv:
        only = {int(x) for x in argv[argv.index('--cells') + 1].split(',') if x}
    files = [a for a in argv if not a.startswith('--') and not (only and a == argv[argv.index('--cells') + 1])]
    out = [scan(f, only) for f in files]
    if '--json' in argv:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        for r in out:
            show(r)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
