---
name: house-tone
description: 이 과정의 AI 어투 · 윤문 · 표현 정정을 하나로 맡는 스킬. 학생이 읽는 한국어 글(이론 · 실습 교안, 프로젝트 가이드, 퀴즈 해설, 대항전 해설판, 덱, 위젯 문구)을 새로 쓰거나 고친 뒤 PR 앞에, 사용자가 「AI 어투」 · 「AI 티」 · 「워딩이 별로」 · 「표현이 어색」 · 「윤문」 · 「번역투」 · 「사람이 쓴 것처럼」을 말할 때, 짚은 표현을 전 권에서 고칠 때, 모듈을 내기 전 정기 점검 때 쓴다. 검사기 · 윤문 에이전트(tone-editor) · 문체 독자(tone-reader) · 규칙 승격을 한 흐름으로 묶는다. 이 프로젝트에서는 humanize-korean · avoid-ai-writing 대신 이 스킬을 쓴다.
---

# house-tone — AI 어투 지양 과정 (v3.4, 2026-10-15)

사용자 지시: 10-13 AI 어투를 고치는 파이프라인의 구성과 사용하는 스킬을 점검하고 효과를 높일 것(v2). 10-14 스킬 하나로 통합하되 통합한 뒤의 결과물이 이전보다 나아질 것(v3).

v3 에서 바뀐 것: 윤문을 humanize-korean(이 과정 규칙을 모르는 외부 스킬, 에이전트 3개)에서 이 과정 규칙을 모두 아는 **tone-editor 하나**로 옮겼다. humanize 의 쓸모 있는 일반 패턴은 `references/general-patterns.md` 로 옮겼고, 이 과정 규칙과 부딪치는 처방(「즉 → 곧」 · 장문 투입 · 은유 대체 등)은 쓰지 않는다. 고침은 기록(JSONL)으로 내고 도구가 적용 · 대조한다. v3.4(10-15)는 고친 셀 전체를 humanize-finalizer 가 처음 원문과 한 번 더 대조한다(뜻 대조, 모드 1 의 6). 옛 방식과 같은 글로 비교한 결과는 `orchestration/tone_unify_20261014/RESULT.md`.

**완료 조건은 아래 「끝」 넷을 모두 통과한 것**입니다. 윤문을 거쳤다는 것이나 lint 0 만으로 끝내지 않습니다(10-12 「화요일 배수」 · 「닷새」).

## 도구와 문서

| 자리 | 하는 일 |
|---|---|
| `orchestration/house_style/tone_check.py` | lint(셀 메타데이터 포함) · validate · 60자 문장을 한 번에. `--before <옛 판>` 은 새 lint 위반과 수 · 칩 · 「」 인용 · 주소 변화를 FAIL 로, `--same-structure` 는 셀 구성 · 코드까지 같아야 한다. `--before` 를 주면 고치기 전후의 **대체어 몰림 후보**(`drift_check.py`, 2026-10-26)를 info 로 함께 찍는다. 실습의 공용 답 확인 블록(answer_check)은 수 · 인용 셈에서 뺀다 |
| `orchestration/house_style/drift_check.py` | 고치기 전후 판에서 갑자기 늘어난 용언 · 부사 · 「명사 + 하다」 · 연결 어미 · 문단 첫 이음말 · 새 틀(어절 셋)을 「몰림 후보」로 낸다. 기록이 없어도(다시 쓴 판끼리도) 돈다. edit_audit ⑤ 는 기록 단위로 같은 일을 본다(tone_reader_checklist B24) |
| validate `LEXICON_FAIL_NAMES` | 어휘 격 낱말 25개(짚다 · 붙이다 · 담다 · 찍다 · 「A, 곧 B」 등, 10-14 표현 정정의 「세다」 · 「고유어 수사 + 날」 · 「명사 뒤 고유어 수사」 · 「빗나간 크기」 포함)를 모듈 10 이후 FAIL 로 낸다. 남은 곳은 `orchestration/tone_pipeline_v2/sweep2_targets.py <노트북>` 으로 셀 단위로 찾는다 |
| `orchestration/house_style/frame_scan.py` | 한 글 안에서 되풀이되는 문장 틀(점검표 A2): 화면 몰림(이어진 8문장에 같은 틀 4번 이상), 퀴즈 자리 틀(정답 줄 끝 · 둘째 문단 · 보기 해설) |
| `orchestration/house_style/pattern_scan.py` | 일반 한국어 AI 티(분열문 · 연결어미 뒤 쉼표 · 「~가 아니라」 대구 · 대명사 · 번역투 …)가 general-patterns 의 발동 조건을 넘는 곳. tone-editor 는 발동한 패턴을 모두 진단해 고친다 |
| `orchestration/house_style/sentence_len.py` | 코어 · 퀴즈 해설 문장 60자 상한. 넘는 문장 목록을 검사 결과에 넣는다 |
| `orchestration/house_style/term_inventory.py` | 한 권에서 되풀이되는 이름 가운데 용어집에 없는 것(조어 후보) |
| `.claude/agents/tone-editor.md` | 윤문 · 표현 정정 에이전트. 글 전체를 읽고 지배 패턴을 진단한 뒤 고침 기록을 낸다. 파일은 고치지 않는다 |
| `orchestration/house_style/apply_tone_edits.py` | 고침 기록을 적용한다(셀 · 셀 메타데이터 글 안에서 정확히 한 곳만, 저장 꼴 유지, `--allow-code` 없이 코드 셀 거부). 기록은 {셀 번호, before, after} 꼴과 {셀 id, old, new} 꼴을 모두 받는다(2026-10-26, edit_audit 도 같음) |
| `orchestration/house_style/edit_audit.py` | 적용 뒤 대조: 기록 = 변경, 사라진 수, 출처가 남은 인용(위젯 · 그림 · 다른 셀), 보기와 해설 라벨, 셀별 새 위반(앞뒤 글이 바뀌어도 개수로 센다), 대체어 몰림, 서법 · 부정 |
| `orchestration/house_style/cells_text.py` | 노트북 셀 글을 「<!-- cell N -->」 표지 글로 꺼내고(`extract --changed <옛 판>`) 다시 넣는다(`insert --write`). 뜻 대조에 쓴다 |
| humanize-finalizer 에이전트 | 뜻 대조. 처음 원문과 고친 글을 문장마다 대조해 뜻(범위 · 강도 · 조건 · 개수 · 대비 · 예고)이 바뀐 곳만 국소 보정한다. 이 프로젝트에서 humanize 계열 가운데 이것만 쓴다 |
| `.claude/agents/tone-reader.md` | 문체 독자. 고친 셀을 읽고 lint 가 못 잡는 AI 어투를 찾는다. 파일은 고치지 않는다 |
| `guides/house_tone_digest.md` | lint + validate 규칙 전체의 이름 · 바꾸는 법 · 예(자동 생성, `build_tone_digest.py`) |
| `guides/tone_reader_checklist.md` | 사용자가 직접 짚은 지적의 종류와 실제 예 |
| `references/general-patterns.md` | 일반 한국어 AI 티(교안판) · 쓰지 않는 처방 · 보존 목록 |
| `orchestration/house_style/phrase_scan.py` | 교안 전체에 퍼진 표현 후보 · 권을 건너 되풀이되는 문장(`--dup`) |
| `orchestration/house_style/check_editor_commits.py` | LMS 편집기가 main 에 바로 남긴 커밋 점검 |
| `orchestration/house_style/check_bold_render.mjs` | LMS 화면에서 굵게가 풀리지 않는 곳(「**용어(영문)**는」) |

## 모드 1. 다듬기 — 새로 쓰거나 고친 글을 PR 앞에

1. **옛 판 보관.** 고치기 전 파일(또는 `git show origin/main:<경로>`)을 `orchestration/<작업 폴더>/backup/` 에 둔다.
2. **검사.** `tone_check.py <파일>` · `frame_scan.py <파일>` · `pattern_scan.py <파일> --cells <대상 셀>` · `sentence_len.py <파일>`(이론 · 레퍼런스 코어, `--quiz` 는 퀴즈 해설) · `term_inventory.py <파일>` 을 돌려 결과를 지시서에 붙인다. 60자 넘는 문장은 셀 번호와 문장을 그대로 적는다(목록이 없으면 tone-editor 는 원래 있던 긴 문장을 나누지 않는다, 10-14 비교 시험). 검사는 저장소 경로의 파일에 돌린다(사본 경로에서는 팀 규칙이 꺼진다).
3. **고침 지시.** tone-editor 에게 지시서를 준다: 대상 파일 · 셀 범위 · 모드 · 검사 결과 · 기록 경로. 긴 권은 구획마다 하나, 동시에 셋까지. 코드 셀(그림 글자 · 주석)을 고칠 일이 있으면 지시서에 허락을 적는다.
4. **적용.** `apply_tone_edits.py <파일> <기록> --write`(코드 셀을 허락했으면 `--allow-code`). 적용하지 못한 기록은 그 줄만 tone-editor 에게 되돌린다.
5. **대조.** `tone_check.py <파일> --before <옛 판> --same-structure` 와 `edit_audit.py <옛 판> <파일> <기록> --related <같은 모듈 폴더> <위젯 폴더>` 가 FAIL 0 이고, 고친 셀의 `sentence_len` 60자 초과가 0 이어야 한다. FAIL 이면 그 기록만 tone-editor 가 다시 고친다(되돌리지 않고 고친다, 1번). edit_audit 의 「서법 · 부정」 · 「보기 주장」 확인 줄도 이 2차 고침에 함께 준다. tone-editor 가 원문과 대조해 대비 · 조건 · 주장의 강도 · 오답 보기의 틀린 주장이 달라졌으면 뜻을 되돌린다(10-14 비교 시험: 새 방식의 뜻 변화 흠 10곳 가운데 5곳이 이 두 줄에 걸리는 곳이었다. 옛 방식은 humanize 마무리 대조가 이 일을 했다). 코드 셀을 고친 이론 · 레퍼런스 권은 `rebake_figures.py` 로 그림을 다시 굽는다.
6. **뜻 대조.** 고친 셀 전체를 처음 원문과 대조한다(10-15 v3.4: 2차 고침은 도구가 짚은 줄만 보므로, 규칙 때문에 바꾼 말이 범위 · 강도 · 조건 · 개수를 바꾼 곳이 남았다).
   - `cells_text.py extract <파일> --changed <옛 판> --out <작업 폴더>/final.md` 와 `cells_text.py extract <옛 판> --changed <파일> --out <작업 폴더>/01_input.txt` 로 같은 셀 목록을 꺼낸다.
   - `<작업 폴더>/02_diagnosis.md` 에 tone-editor 진단 줄과 다음 지침을 적는다. 이 과정 규칙(검사기 FAIL 낱말 · 점검표) 때문에 바꾼 곳은 원래 낱말로 되돌리지 않는다. 뜻이 바뀌었으면 규칙을 지키는 다른 말로 고치고 `lint_sec_scale.py --terms` 로 확인한다. 수 · 칩 · 보기 글자 · 파서 머리줄 · 셀 표지는 그대로 둔다. 점검표 B2 대로 예고 · 진도 서술은 내용 문장으로 바꾸거나 지운다.
   - humanize-finalizer 에게 original_path(01_input.txt) · rewritten_path(final.md) · diagnosis_path 와 위 조건을 준다. 요약 블록(HUMANIZE-SUMMARY)은 붙이지 않게 한다(넣을 때 셀 글에 섞인다).
   - `cells_text.py insert <파일> <작업 폴더>/final.md --write` 로 넣고, `tone_check.py --before <옛 판> --same-structure` 와 고친 셀의 `sentence_len` 을 다시 돌린다(FAIL 0). edit_audit 는 기록 단위 도구라 다시 돌리지 않는다. 보정 내역은 마무리 대조의 `09_finalize.json` 에 남는다.
7. **독자.** 고친 사람의 결과에 `tone_check --before` 의 몰림 후보마다 판단이 적혀 있는지 먼저 본다(없으면 되돌려 적게 한다). tone-reader 에게 바뀐 셀과 `term_inventory` 목록, edit_audit 의 「확인」 줄(대체어 몰림 · 서법 · 부정 · 출처 일부)을 준다. blocker 는 메인이 원문과 대조해 확인한 뒤 tone-editor 가 기록으로 고치고 4～6 을 다시 한다(최대 2회). 이해 여부는 기존처럼 theory-zero-reader 가 본다.
8. **새 종류 승격.** 독자가 `new_type` 으로 낸 표현은 `phrase_scan.py` 나 grep 으로 퍼진 정도를 잰다. 두 권 이상에서 세 번 넘게 나오면 같은 단계에서 모두 한다: lint · validate 규칙 추가(임시 파일 → `--demo` → 원자 교체, `safe_patch.py`), 용어집 · 점검표 줄 추가, `build_tone_digest.py` 다시 실행, 관련 에이전트 정의 갱신.
9. **PR.** content-pr 에이전트(그 에이전트가 lint · validate 를 다시 돌린다).

**끝(다섯 다):** ① tone_check PASS(`--before` 새 위반 0, 뜻하지 않은 수 · 칩 · 인용 · 주소 변화 0)와 고친 셀의 60자 초과 0 ② edit_audit FAIL 0(「확인」 줄은 독자가 판단) ③ 뜻 대조를 거쳤고 그 보정본으로 ① 을 다시 통과 ④ tone-reader blocker 0 ⑤ 새 종류는 승격했거나 승격하지 않은 이유를 기록.

## 모드 2. 표현 정정 — 사용자가 짚은 표현을 전 권에서

1. **퍼진 정도.** grep · `phrase_scan.py --check <표현>` 으로 권 · 곳 수를 센다. 활용형(센 · 세면 · 셌 …)까지 센다.
2. **낱말 선택.** 전 권에 걸친 낱말은 짐작하지 말고 사용자에게 묻는다. 고를 말은 지양어 목록과 `--terms` 로 먼저 확인한다.
3. **규칙 먼저.** 그 표현을 lint · validate 에 넣는다(임시 판으로 남은 곳을 세는 데 쓰고, 0 이 되면 FAIL 로 설치). 경고로 두지 않는다.
4. **고침.** tone-editor 를 표현 정정 모드로 붙인다(모듈마다 하나, 동시에 셋까지). 지시서에 대신 쓸 말 표와 「낱말만 바꾸면 어색할 때는 문장을 다시 쓴다」를 넣는다.
5. **적용 · 대조 · 뜻 대조 · 독자.** 모드 1 의 4～7. 뜻 대조는 권마다 바뀐 셀로 한 번씩 한다(동시에 셋까지). edit_audit 의 대체어 몰림 줄은 독자가 권마다 판단한다(10-14 「집계」 0 → 50).
6. **승격 · PR.** 남은 곳 0 을 확인하고 FAIL 로 설치한 뒤 모듈마다 PR 하나씩(content-pr 은 한 번에 하나).

## 모드 3. 정기 점검 — 모듈을 내기 전 또는 주 1회

- `phrase_scan.py` 후보 표를 tone-reader 「후보 분류 모드」로 가르고, `AI 어투` 로 고른 것을 모드 1 의 8 로 승격한다. `phrase_scan.py <폴더> --dup 8` 로 권을 건너 되풀이되는 문장도 가른다.
- `frame_scan.py <폴더의 노트북들>` 로 화면 몰림 · 퀴즈 자리 틀을 본다.
- 경고 규칙은 오래 두지 않는다. 고칠 곳을 0 으로 만든 뒤 FAIL 로 올린다(경고로만 둔 표현이 여러 권에 남았던 일이 있다).
- 하루를 시작할 때와 PR 앞: `check_editor_commits.py`.
- LMS 화면에서 굵게가 풀리는 곳: `node orchestration/house_style/check_bold_render.mjs <노트북들>`(앱과 같은 파서, 「**용어(영문)**는」 꼴). 문체와 별개지만 같은 정기 점검에서 본다.

## 모드 4. 노트북 밖의 글 — 덱 HTML · 위젯 · 가이드 문서

- 위젯 HTML 은 `tone_check.py <위젯.html>`(lint 의 위젯 문자열 검사). 위젯 글자는 `scripts/widget_src/src/<이름>.html` 원본을 고치고 `build.py <이름>` 으로 다시 굽는다. 산출물(`<콘텐츠 저장소>/widgets/…`)만 고치면 다음 빌드에 되돌아간다(10-14 tokenize-lab).
- 덱 · .md 문서는 `orchestration/dl4_redo_20261007/check_text.py <파일.md>`(종료 코드 = 적발 수)로 검사하고, tone-editor 는 파일 전체를 셀 하나(cell 0)로 보고 기록을 낸다. 뜻 대조는 고치기 전 파일과 고친 파일을 그대로 original · rewritten 으로 준다.
- 교안을 인용하는 글(해설판 · 가이드)은 인용한 교안 문장과 같은 글인지 edit_audit 의 `--related` 로 대조한다.

## 하지 않는 것

- 이 프로젝트에서 humanize-korean · /humanize · /humanize-redo · avoid-ai-writing 스킬과 humanize-diagnostician · humanize-monolith 에이전트를 쓰지 않는다(설정에서 껐다). humanize-finalizer 는 모드 1 의 6 뜻 대조에만 쓴다. 옛 워크플로 스크립트(날짜 폴더의 `*_wf.js`)에 humanize 단계가 있으면 다시 쓸 때 tone-editor 와 뜻 대조로 바꾼다.
- 윤문을 거쳤다는 것이나 lint 0 만으로 완료라고 하지 않는다.
- 독자의 지적을 확인하지 않고 일괄로 고치지 않는다(독자 결과는 양쪽으로 틀릴 수 있다).
- 메인이 직접 고친 문장도 같은 대조 · 독자를 거친다(10-14 메인 고침 95줄에서 blocker 3).
- 새 위반이 들어온 문장을 되돌려 끝내지 않는다. 되돌리면 AI 어투도 함께 돌아온다. 그 문장을 다시 고친다.
