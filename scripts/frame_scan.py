#!/usr/bin/env python3.13
"""한 글 안에서 되풀이되는 문장 틀을 센다(2026-10-14, house-tone v3 · 점검표 A2).

사용: python3.13 frame_scan.py <노트북 · .md · .txt ...> [--json]
      python3.13 frame_scan.py --demo

점검표 A2(반복되는 문장 틀)는 lint 가 못 잡는다. 10-11 퀴즈 해설에서 사용자가 지적한 꼴은
오답 해설의 「…면 고르게 됩니다」, 정답 줄의 「…때문입니다」, 둘째 문단의 「…가 열쇠입니다」,
「그래서」로 여는 마지막 문단이 여러 번 되풀이된 것이었고, 그때는 humanize-diagnostician 진단에서만 나왔다. 이 도구는 그 꼴을 센다.

보는 글: 마크다운 · raw 셀(코드 펜스 · 수식 · 표 줄 · HTML 태그 · 제목 줄 · [필수] 같은 꼬리표는 뺀다).
틀: 문장 끝은 마지막 어절(「때문입니다」), 마지막 어절이 흔한 서술어(입니다 · 합니다 · 있습니다 …)면 마지막 두 어절
     (「고르게 됩니다」). 문장 머리는 첫 어절이 이음말 · 지시어(그래서 · 따라서 · 즉 · 이처럼 …)일 때만.
낼 것
  ① 화면 몰림: 이어진 문장 8개(대략 한 화면) 안에 같은 틀이 4번 이상(tone-reader 물음 4 「한 화면에 셋 넘게」)
  ② 퀴즈 자리 틀: 퀴즈마다 정답 줄 끝 · 둘째 문단 머리 · 마지막 문단 머리 · 보기 해설 줄 끝을 모아,
     3문항 이상이면서 40% 이상 문항(보기 줄은 5줄 이상 · 30% 이상)에서 같은 틀
  ③ 문서 전체 상위 틀(참고)
판단은 독자가 한다. 정의 문장처럼 뜻이 있어 되풀이하는 틀도 있다.
종료 코드: 0(보고만 한다).
"""
import json, os, re, sys, collections

FENCE = re.compile(r'```[\s\S]*?```')
MATH = re.compile(r'\$\$[\s\S]*?\$\$|\$[^$\n]+\$')
TAG = re.compile(r'<[^>\n]*>')
CHIP = re.compile(r'`[^`\n]*`')
MDLINK = re.compile(r'!?\[([^\]]*)\]\([^)]*\)')
BRACKET_TAG = re.compile(r'\[(?:필수|선택|심화|코어|section|quiz|team-quiz)\]')
SENT_END = re.compile(r'(?<=[가-힣A-Za-z)\]」"\'%])[.!?。](?=\s|$)')   # 「3. 제목」 같은 번호 뒤 마침표에서는 자르지 않는다
LIST_HEAD = re.compile(r'^\s*(?:[-*+]\s+(?:\[[ x]\]\s*)?|\d+[.)]\s+|>\s*)')
#  보기 해설 줄의 라벨 — 「**「보기 글」**:」 · 「**X (틀리다)**:」 · 「+ 보기 글:」 · 「- **B**:」 · 「관점 A (…):」
OPTION_LINE = re.compile(r'^\s*(?:[-*+]\s+)?(?:\+\s*)?(?:\*\*)?(?:「[^」\n]{1,200}」|[A-E](?![가-힣A-Za-z])|보기\s*\d|관점\s*[A-E]|[①②③④⑤]|[^:：\n]{1,40}\((?:틀리다|맞다|옳다|틀림|맞음|부분적)[^)\n]*\))(?:\*\*)?\s*(?:\([^)\n]*\))?\s*[:：]')
GENERIC_LAST = {'입니다', '합니다', '있습니다', '됩니다', '없습니다', '봅니다', '씁니다', '냅니다', '줍니다', '같습니다',
                '납니다', '듭니다', '갑니다', '옵니다', '집니다', '맞습니다', '않습니다', '아닙니다', '했습니다', '였습니다',
                '됐습니다', '나왔습니다', '봤습니다', '썼습니다', '이다', '한다', '있다', '된다', '없다', '본다', '쓴다',
                '낸다', '준다', '같다', '않는다', '아니다', '했다', '였다', '입니까', '할까요', '일까요', '될까요'}
OPENERS = {'그래서', '따라서', '즉', '그러므로', '그런데', '하지만', '그러나', '또한', '이처럼', '이렇게', '이때', '이제',
           '먼저', '다음으로', '마지막으로', '결국', '반면', '한편', '물론', '특히', '다만', '곧', '이는', '이것은', '이것이',
           '여기서', '이번에는', '정리하면', '요약하면', '결론적으로', '덧붙여', '게다가', '아울러', '나아가'}
WINDOW, WIN_MIN = 8, 4          # tone-reader 물음 4: 「한 화면에 셋 넘게」
QUIZ_MIN, QUIZ_SHARE, OPT_MIN, OPT_SHARE = 3, 0.4, 5, 0.3


def prose_cells(path):
    if path.endswith('.ipynb'):
        nb = json.load(open(path, encoding='utf-8'))
        for i, c in enumerate(nb['cells']):
            if c['cell_type'] in ('markdown', 'raw'):
                s = c.get('source', '')
                yield i, ''.join(s) if isinstance(s, list) else s
    else:
        yield 0, open(path, encoding='utf-8').read()


def clean(text):
    t = FENCE.sub('\n', text)
    t = MATH.sub(' ', t)
    t = MDLINK.sub(r'\1', t)
    t = TAG.sub(' ', t)
    t = CHIP.sub(' ', t)
    t = BRACKET_TAG.sub(' ', t)
    return t


def paragraphs(text):
    """빈 줄로 나눈 문단 목록 — (글, 보기 줄인가). 표 줄 · 펜스 표지 · 제목 줄은 뺀다. 목록 한 줄은 문단 하나."""
    out = []
    for block in re.split(r'\n\s*\n', text):
        lines = [l for l in block.split('\n')
                 if l.strip() and not l.lstrip().startswith(('|', ':::', '#'))]
        if not lines:
            continue
        if any(LIST_HEAD.match(l) for l in lines) or len(lines) > 1 and all(OPTION_LINE.match(l) for l in lines):
            out.extend((LIST_HEAD.sub('', l).strip(), bool(OPTION_LINE.match(l))) for l in lines)
        else:
            out.append((' '.join(l.strip() for l in lines), bool(OPTION_LINE.match(lines[0]))))
    return out


def sentences(par):
    """마침표로 자른 문장(마침표를 붙여 돌려준다). 「」 · 괄호 안의 마침표에서는 자르지 않는다."""
    par = par.replace('**', '').replace('__', '')
    out, buf, depth = [], [], 0
    k = 0
    while k < len(par):
        ch = par[k]
        buf.append(ch)
        if ch in '「(':
            depth += 1
        elif ch in '」)' and depth:
            depth -= 1
        elif depth == 0 and ch in '.!?。' and k > 0 and re.match(r'[가-힣A-Za-z)\]」"\'%]', par[k - 1]) \
                and (k + 1 == len(par) or par[k + 1].isspace()):
            out.append(''.join(buf).strip()); buf = []
        k += 1
    if ''.join(buf).strip():
        out.append(''.join(buf).strip())
    return [x for x in out if len(x) >= 6 and re.search(r'[가-힣]', x)]


def words(s):
    return re.findall(r'[가-힣A-Za-z0-9]+', s)


TRAIL = re.compile(r'(?:\s*\([^()]*\)|\s*「[^」]*」)+(?=[.!?。]?$)')


def ending(s):
    s = s.strip()
    if not re.search(r'[.!?。]$', s):
        return None                      # 마침표 없는 조각(표 칸 · 키워드 줄 · 라벨)은 문장 틀이 아니다
    s = TRAIL.sub('', s)                 # 끝의 괄호 · 인용 꼬리(「(「3. …」)」 · 「(출처 …)」)는 틀에서 뺀다
    w = words(s)
    if not w or not re.search(r'[가-힣]', w[-1]):
        return None
    if w[-1] in GENERIC_LAST and len(w) >= 2:
        return '… ' + w[-2] + ' ' + w[-1]
    return '… ' + w[-1]


def opener(s):
    w = words(s)
    if not w:
        return None
    return (w[0] + ' …') if w[0] in OPENERS else None


def quiz_parts(raw):
    """[quiz] 셀이면 (머리, 해설) — 해설은 「힌트:」 아래."""
    if not raw.lstrip().startswith('[quiz]') or '힌트:' not in raw:
        return None
    head, _, hint = raw.partition('힌트:')
    return head, hint


def scan(path):
    seq = []                                     # (셀, 문장, 끝 틀, 머리 틀)
    quiz_slots = collections.defaultdict(collections.Counter)
    quiz_cells = collections.defaultdict(lambda: collections.defaultdict(list))
    n_quiz, n_opt = 0, 0
    for i, raw in prose_cells(path):
        qp = quiz_parts(raw)
        texts = [clean(raw)] if not qp else [clean(qp[0]), clean(qp[1])]
        for zi, text in enumerate(texts):
            pars = paragraphs(text)
            for par, _ in pars:
                for s in sentences(par):
                    seq.append((i, s, ending(s), opener(s)))
            if qp and zi == 1:                   # 퀴즈 해설의 자리별 틀
                n_quiz += 1
                body = [(p, opt) for p, opt in pars if not p.startswith('핵심 키워드')]
                prose_pars = [sentences(p) for p, opt in body if not opt]
                prose_pars = [x for x in prose_pars if x]

                def put(slot, frame):
                    if frame:
                        quiz_slots[slot][frame] += 1; quiz_cells[slot][frame].append(i)
                if prose_pars:
                    put('정답 줄 끝', ending(prose_pars[0][-1]))
                if len(prose_pars) >= 2:
                    put('둘째 문단 머리', opener(prose_pars[1][0]))
                    put('둘째 문단 첫 문장 끝', ending(prose_pars[1][0]))
                if len(prose_pars) >= 3:
                    put('마지막 문단 머리', opener(prose_pars[-1][0]))
                for p, opt in body:
                    ss = sentences(p) if opt else []
                    if ss:
                        n_opt += 1
                        put('보기 해설 첫 문장 끝', ending(ss[0]))
                        if len(ss) > 1:
                            put('보기 해설 끝', ending(ss[-1]))
    # ① 화면 몰림
    runs = []
    for key, pos in (('끝', 2), ('머리', 3)):
        k = 0
        while k < len(seq):
            f = seq[k][pos]
            if f:
                win = [j for j in range(k, min(len(seq), k + WINDOW)) if seq[j][pos] == f]
                if len(win) >= WIN_MIN:
                    end = win[-1]
                    while True:                  # 몰림이 이어지면 늘린다
                        nxt = [j for j in range(end + 1, min(len(seq), end + 1 + WINDOW)) if seq[j][pos] == f]
                        if not nxt:
                            break
                        win += nxt; end = nxt[-1]
                    runs.append({'틀': f, '자리': key, '횟수': len(win), '셀': sorted({seq[j][0] for j in win}),
                                 '예': seq[win[0]][1][:60]})
                    k = end + 1
                    continue
            k += 1
    # ② 퀴즈 자리 틀
    slots = []
    for slot, ctr in quiz_slots.items():
        denom = n_opt if slot.startswith('보기') else n_quiz
        mn, sh = (OPT_MIN, OPT_SHARE) if slot.startswith('보기') else (QUIZ_MIN, QUIZ_SHARE)
        for f, n in ctr.most_common():
            if n >= mn and denom and n / denom >= sh:
                slots.append({'자리': slot, '틀': f, '횟수': n, '전체': denom, '셀': sorted(set(quiz_cells[slot][f]))[:12]})
    # ③ 전체 상위 틀(참고)
    tops = collections.Counter(e for _, _, e, _ in seq if e) + collections.Counter(o for _, _, _, o in seq if o)
    return {'file': os.path.basename(path), '문장': len(seq), '퀴즈': n_quiz, '보기 해설 줄': n_opt,
            '화면 몰림': runs, '퀴즈 자리 틀': slots, '상위 틀': tops.most_common(10)}


def show(r):
    print(f"{r['file']} | 문장 {r['문장']} · 퀴즈 {r['퀴즈']} · 보기 해설 줄 {r['보기 해설 줄']} | "
          f"화면 몰림 {len(r['화면 몰림'])} · 퀴즈 자리 틀 {len(r['퀴즈 자리 틀'])}")
    for x in r['화면 몰림']:
        print(f"  ! 화면 몰림 [{x['자리']}] {x['틀']} — {x['횟수']}번 · 셀 {x['셀']} · 예: {x['예']}")
    for x in r['퀴즈 자리 틀']:
        print(f"  ! 퀴즈 [{x['자리']}] {x['틀']} — {x['횟수']}/{x['전체']} · 셀 {x['셀']}")
    print('    상위 틀(참고): ' + ' · '.join(f'{f} {n}' for f, n in r['상위 틀']))


def demo():
    import tempfile
    d = tempfile.mkdtemp()
    cells = []
    for k in range(1, 6):
        hint = (f'**정답은 {k}번입니다. 값이 가장 크기 때문입니다(「3. 평균」).**\n\n크기가 열쇠입니다. 둘째 문단의 다른 문장입니다.\n\n'
                f'- **A**: 평균만 보면 이 보기를 고르게 됩니다.\n- **B**: 분산만 보면 이 보기를 고르게 됩니다.\n\n'
                f'그래서 {k}번이 답입니다.')
        cells.append({'cell_type': 'raw', 'metadata': {}, 'source': [f'[quiz] 물음 {k}\n', '- [x] 하나\n', '힌트:\n', hint]})
    cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': [
        '### 평균과 중앙값 [필수]\n\n평균은 합을 개수로 나눈 값입니다. 중앙값은 가운데 값입니다. 최빈값은 가장 흔한 값입니다.\n\n',
        '| 표 | 머리 |\n|---|---|\n| 그래서 | 칸 |\n']})
    cells.append({'cell_type': 'markdown', 'metadata': {}, 'source': [
        '즉, 평균은 합을 나눈 것입니다. 즉, 분산은 퍼짐입니다. 즉, 표준편차는 제곱근입니다. 즉, 범위는 차이입니다. 다음 문장은 다릅니다.']})
    nb = {'cells': cells, 'metadata': {}, 'nbformat': 4, 'nbformat_minor': 5}
    p = os.path.join(d, 'q.ipynb')
    json.dump(nb, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    r = scan(p)
    slots = {(x['자리'], x['틀']) for x in r['퀴즈 자리 틀']}
    assert ('정답 줄 끝', '… 때문입니다') in slots, slots
    assert ('보기 해설 첫 문장 끝', '… 고르게 됩니다') in slots, slots
    assert ('마지막 문단 머리', '그래서 …') in slots, slots
    assert ('둘째 문단 첫 문장 끝', '… 열쇠입니다') in slots, slots
    runs = {(x['자리'], x['틀']) for x in r['화면 몰림']}
    assert ('머리', '즉 …') in runs, runs
    assert not any('필수' in x['틀'] for x in r['화면 몰림']), runs          # 제목 꼬리표는 문장 틀이 아니다
    assert not any(x['틀'] == '… 값입니다' for x in r['화면 몰림']), runs     # 세 번은 「셋 넘게」가 아니다
    print('PASS frame_scan demo (7 checks)')


def main(argv):
    if '--demo' in argv:
        demo(); return 0
    files = [a for a in argv if not a.startswith('--')]
    out = [scan(f) for f in files]
    if '--json' in argv:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        for r in out:
            show(r)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
