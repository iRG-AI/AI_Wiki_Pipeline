# [CC-1214-D] Wiki 화면 리디자인 2단계 — 모션

작업자: Codex · 이 저장소 규칙은 CLAUDE.md 가 정본 — AGENTS.md 가 옛 사본이면 따르지 않는다 · **커밋 · push · git add 하지 않는다**.
선행: CC-1214-C(v4.28.0, 모양) 커밋 뒤. 대표님 승인 2026-12-14.

## 배경
1단계로 ERP 스타일 모양을 입혔다. 이번에는 시안 `<REPO_ROOT>/Claude outputs/wiki-mockup-1214/mockup_final.html`(읽기만)의 모션을 실제 화면에 넣는다.
**대표님 지시: Mac 「동작 줄이기」(prefers-reduced-motion) 설정과 상관없이 모션을 실행한다** — 이 앱에서는 그 설정을 보지 않는다(matchMedia · @media prefers-reduced-motion 분기를 넣지 않는다).

## 범위
- 바꿀 파일: `wiki.html` + 문서(버전 **v4.29.0** MINOR — README 머리 · 요약표 1행 · `docs/changelog/2026-12.md` 앵커 항목 · CLAUDE.md · AGENTS.md · `docs/claude_history.md` 맨 위 1줄).
- 바꾸면 안 되는 것: 서버 · lib · 장부 · 기존 기능 · 기존 id · 1단계 모양.

## 단계
1. 첫 진입: 히어로 KPI 숫자 카운트업(약 0.9초 감속), KPI 카드 · 표 행 · 카드 순차 등장(stagger, 행은 처음 30개까지만 지연 · 나머지는 즉시).
2. 도넛 세그먼트 그려지기, 최근 7일 막대 아래서 위로 자라기(scaleY), 비율 막대 scaleX.
3. 히어로 배경 은은한 빛 흐름(느린 반복, transform/opacity 만).
4. 표 행 · 카드 hover: 살짝 떠오름 + 왼쪽(카드는 위) 파란 포인트 선. 버튼 · 칩 눌림 스프링.
5. 표↔카드 전환 크로스페이드, 필터 바꿀 때 건수 숫자 짧은 카운트, 검색창 포커스 글로우.
6. 목록을 다시 그릴 때(필터 · 정렬 · 검색)는 stagger 를 짧게(전체 0.3초 이내) — 3,881건 렌더가 느려지면 안 된다.
7. (1단계 검수 지적 반영) 카드 보기 표지: 실제 썸네일(`thumb(n)`)이 있으면 그것을 쓰고 없을 때만 토픽 그라데이션 · 히어로 도넛 「기타」 항목은 클릭 필터에서 뺀다(글자만) · `renderHero()` 는 ALL 이 바뀔 때만 다시 그린다(검색 · 필터마다 다시 그리지 않음 — 키보드 포커스 유지).
8. 60fps: transform · opacity 만 애니메이트(width/height/top/left 금지), will-change 남발 금지. 외부 라이브러리 · CDN 금지.

## 기준표
| # | 기준 |
|---|---|
| 1 | 변경 파일이 범위뿐 |
| 2 | 기존 id 전부 유지(1단계와 같은 comm 검사) |
| 3 | `prefers-reduced-motion` 문자열이 wiki.html 에 없음 |
| 4 | 애니메이트 속성이 transform/opacity 뿐(keyframes · transition 목록 확인) |
| 5 | 외부 URL 추가 없음 · <script> 추출 `node --check` 통과 |
| 6 | `python3 scripts/test_readme_changelog.py` 통과, v4.29.0 5곳 일치 |

(회귀 21종 · 화면 확인 · 성능 측정은 PM 이 한다.)

## 하지 말 것
커밋 · push · git add · 서버 · launchd · 장부 · 새 API · 기능 제거 · 모양 변경.

## 롤백
`git checkout -- wiki.html README.md docs/changelog/2026-12.md CLAUDE.md AGENTS.md docs/claude_history.md`
