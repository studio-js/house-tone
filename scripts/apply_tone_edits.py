#!/usr/bin/env python3.13
"""tone-editor 의 고침 기록(JSONL)을 노트북 · 텍스트 파일에 적용한다(2026-10-14, house-tone v3).

사용: python3.13 apply_tone_edits.py <파일> <기록.jsonl> [--write | --out <새 파일>] [--allow-code] [--json]
      python3.13 apply_tone_edits.py --demo

기록 한 줄: {"cell": 12, "before": "고치기 전 문장", "after": "고친 문장", "kind": "…", "why": "…"}
  · 노트북은 cell 이 셀 번호다. .md · .txt · .html 은 cell 을 빼거나 0 으로 둔다(파일 전체가 한 셀).
  · before 는 그 셀 원문에 **정확히 한 번** 있어야 한다. 0번이면 「없음」, 2번 이상이면 「여러 곳」으로 적용하지 않는다.
    같은 문장이 여러 번 있으면 기록에 "nth": 2 처럼 몇 번째인지 적는다(1부터).
    같은 낱말을 셀 안에서 모두 바꿀 때(코드의 사전 키 · 반복되는 표 머리)는 "all": true 를 적는다. 몇 곳을 바꿨는지 결과에 남는다.
  · 셀 메타데이터의 글(lint 가 읽는 `_extra` 의 제목 · 힌트 · 설명)은 "meta": "_extra.title" 처럼 점으로 이은 자리를 적는다.
    그 자리의 문자열 안에서 같은 규칙(정확히 한 곳 · nth · all)으로 바꾼다.
  · 기록은 차례대로 적용한다. 앞 기록이 바꾼 글을 뒤 기록의 before 로 쓸 수 있다.
  · 코드 셀은 --allow-code 가 있을 때만 고친다(그림 글자 · 주석). 코드 셀을 고친 권은 그림을 다시 굽는다.
  · 셀 메타데이터 · 셀 차례 · 출력은 건드리지 않는다.
저장 꼴: json.dumps(ensure_ascii=False, indent=1) 에 원래 파일의 끝 줄바꿈 유무를 따른다(교안 전체에서 왕복 일치 확인).
종료 코드: 적용하지 못한 기록 수(0 이면 전부 적용).
"""
import json, os, sys, tempfile

def load(path):
    raw = open(path, encoding='utf-8').read()
    if path.endswith('.ipynb'):
        return 'nb', raw, json.loads(raw)
    return 'text', raw, None


def cell_text(nb, i):
    s = nb['cells'][i].get('source', '')
    return ''.join(s) if isinstance(s, list) else s


def set_cell_text(nb, i, text):
    old = nb['cells'][i].get('source', '')
    nb['cells'][i]['source'] = text.splitlines(keepends=True) if isinstance(old, list) else text


def dump_nb(nb, raw):
    s = json.dumps(nb, ensure_ascii=False, indent=1)
    return s + '\n' if raw.endswith('\n') else s


def meta_get(cell, path):
    cur = cell.get('metadata', {})
    for k in path.split('.'):
        if isinstance(cur, list) and k.isdigit():
            k = int(k)
            if k >= len(cur):
                return None
        elif not isinstance(cur, dict) or k not in cur:
            return None
        cur = cur[k]
    return cur if isinstance(cur, str) else None


def meta_set(cell, path, value):
    keys = path.split('.')
    cur = cell['metadata']
    for k in keys[:-1]:
        cur = cur[int(k)] if isinstance(cur, list) else cur[k]
    last = keys[-1]
    if isinstance(cur, list):
        cur[int(last)] = value
    else:
        cur[last] = value


def replace_nth(text, before, after, nth):
    pos, start = -1, 0
    for _ in range(nth):
        pos = text.find(before, start)
        if pos < 0:
            return None
        start = pos + 1
    return text[:pos] + after + text[pos + len(before):]


def norm_record(e, nb):
    """기록 두 꼴을 하나로(2026-10-26): {cell: 셀 번호, before, after}(house-tone v3)와 {cell: 셀 id, old, new}(날 고침 ·
    숫자 줄이기에 쓰던 꼴). 셀 id 를 찾지 못하면 -1(셀 번호 밖)로 둔다."""
    e = dict(e)
    if 'before' not in e and 'old' in e:
        e['before'] = e.pop('old')
    if 'after' not in e and 'new' in e:
        e['after'] = e.pop('new')
    c = e.get('cell', 0)
    if c is None and 'index' in e:                    # 셀 id 가 없는 셀은 번호로 적는다(「cell": null, "index": 40」)
        e['cell'] = c = int(e['index'])
    if isinstance(c, str) and nb is not None:
        ids = [x.get('id') for x in nb['cells']]
        if c in ids:                                  # 숫자로만 된 셀 id(「83080936」)도 id 로 먼저 찾는다
            e['cell'] = ids.index(c)
        else:
            e['cell'] = int(c) if c.strip().isdigit() else -1
    return e


def apply(path, edits, allow_code=False):
    kind, raw, nb = load(path)
    texts = {}
    results = []
    for k, e in enumerate(edits):
        e = norm_record(e, nb)
        cell = int(e.get('cell', 0) or 0)
        before, after = e.get('before', ''), e.get('after', '')
        r = {'i': k, 'cell': cell, 'status': 'ok'}
        if not before or before == after:
            r['status'] = '빈 기록'
        elif kind == 'nb' and not (0 <= cell < len(nb['cells'])):
            r['status'] = '셀 번호 밖'
        elif kind == 'nb' and nb['cells'][cell]['cell_type'] == 'code' and not allow_code:
            r['status'] = '코드 셀(--allow-code 없음)'
        elif e.get('meta') and kind == 'nb':
            key = (cell, e['meta'])
            cur = texts.get(key, meta_get(nb['cells'][cell], e['meta']))
            if cur is None:
                r['status'] = '메타데이터 자리 없음'
            elif cur.count(before) == 0:
                r['status'] = '없음'
            elif e.get('all'):
                texts[key] = cur.replace(before, after); r['count'] = cur.count(before)
            elif cur.count(before) > 1 and not e.get('nth'):
                r['status'] = f'여러 곳({cur.count(before)})'
            else:
                new = replace_nth(cur, before, after, int(e.get('nth') or 1))
                if new is None:
                    r['status'] = 'nth 밖'
                else:
                    texts[key] = new
        else:
            cur = texts.get(cell)
            if cur is None:
                cur = cell_text(nb, cell) if kind == 'nb' else raw
            n = cur.count(before)
            nth = e.get('nth')
            if n == 0:
                r['status'] = '없음'
            elif e.get('all'):
                texts[cell] = cur.replace(before, after)
                r['count'] = n
            elif n > 1 and not nth:
                r['status'] = f'여러 곳({n})'
            else:
                new = replace_nth(cur, before, after, int(nth or 1))
                if new is None:
                    r['status'] = f'nth 밖({n})'
                else:
                    texts[cell] = new
        results.append(r)
    if kind == 'nb':
        for key, t in texts.items():
            if isinstance(key, tuple):
                meta_set(nb['cells'][key[0]], key[1], t)
            else:
                set_cell_text(nb, key, t)
        out = dump_nb(nb, raw)
    else:
        out = texts.get(0, raw)
    return out, results


def read_edits(p):
    edits = []
    for n, line in enumerate(open(p, encoding='utf-8'), 1):
        line = line.strip()
        if not line or line.startswith('//'):
            continue
        try:
            e = json.loads(line)
        except ValueError as ex:
            sys.exit(f'기록 {n}줄을 JSON 으로 읽지 못했다: {ex}')
        if 'diagnosis' in e or e.get('blocked') or e.get('kept'):   # 진단 · 고치지 못한 곳 · 2차 고침에서 그대로 둔 판단
            continue                     # 진단 줄 · 고치지 못한 곳 줄은 고침이 아니다
        edits.append(e)
    return edits


def atomic_write(path, text):
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, prefix='.apply_tone_')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)
    os.replace(tmp, path)


def demo_norm():
    nb = {'cells': [{'id': 'a', 'cell_type': 'markdown', 'source': '가 나'}]}
    e = norm_record({'cell': 'a', 'old': '가', 'new': '다'}, nb)
    assert e == {'cell': 0, 'before': '가', 'after': '다'}, e
    assert norm_record({'cell': 'zz', 'old': 'x', 'new': 'y'}, nb)['cell'] == -1
    assert norm_record({'cell': 3, 'before': 'x', 'after': 'y'}, nb) == {'cell': 3, 'before': 'x', 'after': 'y'}
    assert norm_record({'cell': None, 'index': 0, 'old': '가', 'new': '다'}, nb)['cell'] == 0
    nb2 = {'cells': [{'id': 'x', 'cell_type': 'markdown', 'source': ''}, {'id': '83080936', 'cell_type': 'markdown', 'source': ''}]}
    assert norm_record({'cell': '83080936', 'old': 'a', 'new': 'b'}, nb2)['cell'] == 1
    assert norm_record({'cell': '1', 'old': 'a', 'new': 'b'}, nb2)['cell'] == 1


def demo():
    demo_norm()
    d = tempfile.mkdtemp()
    nb = {'cells': [{'cell_type': 'markdown', 'metadata': {}, 'source': ['첫 문장입니다. 계수 넷으로 셉니다.\n', '둘째 줄입니다.']},
                    {'cell_type': 'code', 'metadata': {}, 'source': ['# 계수 넷\n', 'x = 1'], 'outputs': [], 'execution_count': None},
                    {'cell_type': 'markdown', 'metadata': {}, 'source': ['같은 말. 같은 말.']}],
          'metadata': {}, 'nbformat': 4, 'nbformat_minor': 5}
    p = os.path.join(d, 'x.ipynb')
    raw = json.dumps(nb, ensure_ascii=False, indent=1) + '\n'
    open(p, 'w', encoding='utf-8').write(raw)
    edits = [{'cell': 0, 'before': '계수 넷으로 셉니다', 'after': '계수 4개로 계산합니다'},
             {'cell': 0, 'before': '계수 4개로 계산합니다', 'after': '계수 4개로 구합니다'},   # 앞 기록의 결과를 이어 고침
             {'cell': 1, 'before': '계수 넷', 'after': '계수 4개'},                              # 코드 셀 거부
             {'cell': 2, 'before': '같은 말.', 'after': '다른 말.'},                             # 여러 곳 거부
             {'cell': 2, 'before': '같은 말.', 'after': '둘째 말.', 'nth': 2},                   # nth 로 지정
             {'cell': 0, 'before': '없는 문장', 'after': '무엇'}]
    out, res = apply(p, edits)
    st = [r['status'] for r in res]
    assert st == ['ok', 'ok', '코드 셀(--allow-code 없음)', '여러 곳(2)', 'ok', '없음'], st
    nb2 = json.loads(out)
    assert ''.join(nb2['cells'][0]['source']) == '첫 문장입니다. 계수 4개로 구합니다.\n둘째 줄입니다.'
    assert nb2['cells'][0]['source'] == ['첫 문장입니다. 계수 4개로 구합니다.\n', '둘째 줄입니다.']
    assert ''.join(nb2['cells'][2]['source']) == '같은 말. 둘째 말.'
    assert ''.join(nb2['cells'][1]['source']) == '# 계수 넷\nx = 1'
    assert out.endswith('\n')
    nbm = json.loads(raw); nbm['cells'][0]['metadata'] = {'_extra': {'title': '핵심 개념: 계수 넷'}}
    pm = os.path.join(d, 'm.ipynb'); open(pm, 'w', encoding='utf-8').write(json.dumps(nbm, ensure_ascii=False, indent=1) + '\n')
    outm, resm = apply(pm, [{'cell': 0, 'meta': '_extra.title', 'before': '계수 넷', 'after': '계수 4개'},
                            {'cell': 0, 'meta': '_extra.없는자리', 'before': '가', 'after': '나'}])
    assert [r['status'] for r in resm] == ['ok', '메타데이터 자리 없음'], resm
    assert json.loads(outm)['cells'][0]['metadata']['_extra']['title'] == '핵심 개념: 계수 4개'
    assert ''.join(json.loads(outm)['cells'][0]['source']) == ''.join(nbm['cells'][0]['source'])   # 본문은 그대로
    out5, res5 = apply(p, [{'cell': 2, 'before': '같은 말.', 'after': '바뀐 말.', 'all': True}])
    assert res5[0]['status'] == 'ok' and res5[0]['count'] == 2 and ''.join(json.loads(out5)['cells'][2]['source']) == '바뀐 말. 바뀐 말.'
    out2, res2 = apply(p, [{'cell': 1, 'before': '계수 넷', 'after': '계수 4개'}], allow_code=True)
    assert res2[0]['status'] == 'ok' and '계수 4개' in ''.join(json.loads(out2)['cells'][1]['source'])
    # 고치지 않으면 바이트까지 같다
    out3, _ = apply(p, [])
    assert out3 == raw
    # 텍스트 파일
    t = os.path.join(d, 'x.md')
    open(t, 'w', encoding='utf-8').write('가. 나.\n')
    out4, res4 = apply(t, [{'before': '나.', 'after': '다.'}])
    assert out4 == '가. 다.\n' and res4[0]['status'] == 'ok'
    print('PASS apply_tone_edits demo (11 cases)')


def main(argv):
    if '--demo' in argv:
        demo(); return 0
    args = [a for a in argv if not a.startswith('--')]
    if len(args) < 2:
        print(__doc__); return 2
    path, rec = args[0], args[1]
    out_path = argv[argv.index('--out') + 1] if '--out' in argv else None
    if out_path and out_path in args:
        args.remove(out_path)
    edits = read_edits(rec)
    out, res = apply(path, edits, allow_code='--allow-code' in argv)
    bad = [r for r in res if r['status'] != 'ok']
    if '--write' in argv:
        atomic_write(path, out)
    elif out_path:
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        atomic_write(out_path, out)
    if '--json' in argv:
        print(json.dumps({'file': path, 'applied': len(res) - len(bad), 'failed': bad}, ensure_ascii=False))
    else:
        print(f'{os.path.basename(path)} | 기록 {len(res)} | 적용 {len(res) - len(bad)} | 적용 못 함 {len(bad)}'
              + ('' if ('--write' in argv or out_path) else ' (확인만, 저장 안 함)'))
        for r in bad:
            e = edits[r['i']]
            print(f"  ✗ {r['i'] + 1}번 기록 · 셀 {r['cell']} · {r['status']} · {e.get('before', '')[:50]}")
    return len(bad)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
