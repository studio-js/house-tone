#!/usr/bin/env python3.13
"""노트북 셀 글을 꺼내고 다시 넣는다(2026-10-15, house-tone v3.4 뜻 대조).

사용: python3.13 cells_text.py extract <노트북> (--cells 5,6,8 | --changed <다른 판>) [--out <파일>]
      python3.13 cells_text.py insert <노트북> <글 파일> [--write]
      python3.13 cells_text.py --demo

extract: 셀마다 「<!-- cell N -->」 표지 줄과 셀 원문을 잇는다. --changed 는 두 판의 원문이 다른 마크다운 · raw 셀만 고른다
  (두 판 어느 쪽에서 불러도 같은 목록이다). humanize-finalizer 에 원문(옛 판)과 고친 글(새 판)을 같은 셀 목록으로 준다.
insert: 글 파일을 표지로 나눠 그 셀 원문만 바꾼다. 「<!-- HUMANIZE-SUMMARY … -->」 블록은 버린다. 셀 앞뒤 공백 · 줄바꿈과
  저장 꼴(source 가 목록인지 문자열인지, apply_tone_edits 의 dump_nb)은 원래대로 둔다. 코드 셀과 표지에 없는 셀은 건드리지 않는다.
  --write 가 없으면 바뀔 셀만 보고한다.
"""
import json, os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from apply_tone_edits import load, cell_text, set_cell_text, dump_nb, atomic_write

MARK = re.compile(r'<!--\s*cell\s+(\d+)\s*-->\s*\n?')
SUMMARY = re.compile(r'<!--\s*HUMANIZE-SUMMARY[\s\S]*?-->')


def changed_cells(a, b):
    na, nb = json.load(open(a, encoding='utf-8')), json.load(open(b, encoding='utf-8'))
    return [i for i, (x, y) in enumerate(zip(na['cells'], nb['cells']))
            if x['cell_type'] != 'code' and cell_text(na, i) != cell_text(nb, i)]


def extract(path, cells):
    nb = json.load(open(path, encoding='utf-8'))
    return '\n\n'.join(f'<!-- cell {i} -->\n{cell_text(nb, i).strip()}' for i in cells) + '\n'


def insert(path, text, write):
    _, raw, nb = load(path)
    parts = MARK.split(SUMMARY.sub('', text))
    got = {int(parts[k]): parts[k + 1].strip() for k in range(1, len(parts) - 1, 2)}
    changed = []
    for i, body in got.items():
        if i >= len(nb['cells']) or nb['cells'][i]['cell_type'] == 'code':
            continue
        old = cell_text(nb, i)
        new = old[:len(old) - len(old.lstrip())] + body + old[len(old.rstrip()):]   # 앞뒤 공백은 원래대로
        if new != old:
            set_cell_text(nb, i, new); changed.append(i)
    if write and changed:
        atomic_write(path, dump_nb(nb, raw))
    return changed


def demo():
    d = tempfile.mkdtemp()
    cells = [{'cell_type': 'markdown', 'metadata': {}, 'source': ['첫 줄입니다.\n', '둘째 줄입니다.\n']},
             {'cell_type': 'code', 'metadata': {}, 'execution_count': None, 'outputs': [], 'source': ['x = 1\n']},
             {'cell_type': 'raw', 'metadata': {}, 'source': '\n[quiz] 물음입니다\n\n'}]
    raw = json.dumps({'cells': cells, 'metadata': {}, 'nbformat': 4, 'nbformat_minor': 5}, ensure_ascii=False, indent=1) + '\n'
    p = os.path.join(d, 'a.ipynb'); open(p, 'w', encoding='utf-8').write(raw)
    t = extract(p, [0, 2])
    assert t.startswith('<!-- cell 0 -->\n첫 줄입니다.\n둘째 줄입니다.\n\n<!-- cell 2 -->\n[quiz] 물음입니다'), t
    assert insert(p, t, True) == [] and open(p, encoding='utf-8').read() == raw          # 그대로 넣으면 바뀌지 않는다
    t2 = t.replace('둘째 줄입니다.', '둘째 줄을 고쳤습니다.') + '\n<!-- HUMANIZE-SUMMARY\nx: 1\n-->\n' + '<!-- cell 1 -->\ny = 2\n'
    assert insert(p, t2, False) == [0] and open(p, encoding='utf-8').read() == raw      # --write 없으면 저장하지 않는다
    assert insert(p, t2, True) == [0]                                                     # 코드 셀 1 은 건드리지 않는다
    nb = json.load(open(p, encoding='utf-8'))
    assert nb['cells'][0]['source'] == ['첫 줄입니다.\n', '둘째 줄을 고쳤습니다.\n'], nb['cells'][0]['source']
    assert nb['cells'][1]['source'] == ['x = 1\n'] and nb['cells'][2]['source'] == '\n[quiz] 물음입니다\n\n'
    assert 'HUMANIZE' not in json.dumps(nb, ensure_ascii=False)
    q = os.path.join(d, 'b.ipynb'); open(q, 'w', encoding='utf-8').write(raw)
    assert changed_cells(q, p) == [0] == changed_cells(p, q)
    print('PASS cells_text demo (6 checks)')


def main(argv):
    if '--demo' in argv:
        demo(); return 0
    cmd, path = argv[0], argv[1]
    if cmd == 'extract':
        cells = changed_cells(argv[argv.index('--changed') + 1], path) if '--changed' in argv \
            else [int(x) for x in argv[argv.index('--cells') + 1].split(',') if x]
        out = extract(path, cells)
        if '--out' in argv:
            open(argv[argv.index('--out') + 1], 'w', encoding='utf-8').write(out)
        else:
            sys.stdout.write(out)
        print(f'셀 {cells}', file=sys.stderr)
        return 0
    if cmd == 'insert':
        changed = insert(path, open(argv[2], encoding='utf-8').read(), '--write' in argv)
        print(f"{os.path.basename(path)} | 바뀐 셀 {changed}{'' if '--write' in argv else ' (확인만, 저장 안 함)'}")
        return 0
    print(__doc__); return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
