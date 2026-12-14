# [CC-1214-C] Wiki 화면 리디자인 1단계 — ERP 스타일 모양(모션 제외)

작업자: Codex · 이 저장소 규칙은 CLAUDE.md 가 정본 — AGENTS.md 가 옛 사본이면 따르지 않는다 · **커밋 · push · git add 하지 않는다**.
기준 HEAD: `1d40b66 [PM-1214] v4.27.3 집 안 Wiki 화면도 매번 새로 받기 (회귀 21/21 · test_readme_changelog 9/9)` · 대표님 승인 2026-12-14(시안 채택 · 필터 A안).

## 배경
대표님이 Wiki 화면(`wiki.html`)을 사내 ERP 처럼 세련되게 바꾸길 원해 시안을 만들었고 채택됐다.
시안: `<REPO_ROOT>/Claude outputs/wiki-mockup-1214/mockup_final.html` (gitignore 폴더 · 읽기만). 2단계(다음 지시서)에서 모션을 넣는다 — **이번에는 모양만**.

## 범위
- 바꿀 파일: `wiki.html` 하나 + 문서(README 머리 버전 · 요약표 1행 · `docs/changelog/2026-12.md` 맨 위 앵커 항목 · CLAUDE.md · AGENTS.md 「현재 버전」 · `docs/claude_history.md` 맨 위 1줄). 버전 **v4.28.0** (MINOR, 2026-12-14).
- 바꾸면 안 되는 것: server.js · wiki_lan_server.js · lib/ · 장부 · 기존 기능 동작 전부(검색 · AI 답변 · 필터 · 정렬 · 엑셀 · 표/카드 · 상세 패널 · 제안함 · 자동 후보 탭 · IS_LOCAL 분기 · 키보드 단축키). 기존 요소 id(현재 62개)와 JS 가 쓰는 class 는 지우거나 이름을 바꾸지 않는다.

## 확인(먼저)
| 확인 | 방법 |
|---|---|
| 기존 id 목록 저장 | `grep -o 'id="[^"]*"' wiki.html \| sort -u > /tmp/ids_before.txt` |
| 시안의 디자인 토큰 · 히어로 · 필터 A안 CSS 위치 | mockup_final.html 의 :root 변수, 히어로 KPI 띠, `aside.filter-card` · `.side-head` 와 맨 끝 `/* 안A 절충 */` 블록 |

## 단계
1. 시안의 색 · 글꼴 · 반경 · 그림자 토큰을 wiki.html :root 에 옮긴다(기존 변수 이름은 유지하고 값만 바꾸거나 새 변수 추가).
2. 머리줄 아래 **남색 그라데이션 히어로 KPI 띠** 추가: 전체 · 영상 · 꿀팁 건수, 오늘 저장 · 이번 주 저장(최근 7일 일별 미니 막대), 토픽 비중 미니 도넛(상위 5 + 기타, SVG). **모든 값은 이미 받는 목록 데이터(saved_date · topics · 종류)에서 계산** — 새 API 금지. 시안의 「일일 목표 15건」·「+8 이번 달」 같은 데이터에 없는 값과 카드 표지의 영상 길이(14:22 등)는 넣지 않는다. 도넛 항목 클릭 = 그 토픽 필터 켜기(기존 필터 함수 재사용).
3. 왼쪽 필터 = **A안**: 패널 바탕 옅은 남색빛(눈에 보이게 — 페이지 바탕과 구분돼야 함, 예 #e4ebf5 · 선 #ccd7e8), 맨 위 「필터」 머리띠만 짙은 남색(#1e3a6e, 글자 흰색 · 보조 #c7d3ea). 입력 · 칩 · 체크박스는 흰 바탕 유지, 선택 상태 #2f5bd1.
4. 검색 도구줄 · 표 · 카드 · 배지 · 칩을 시안 모양으로(표 hover 포인트 선 등 정적 스타일만). 카드 표지는 토픽별 그라데이션 + 채널 이름(영상 길이 없음).
5. 반응형: 860px 이하 1단 유지, 390px 폭에서 가로 넘침 없음(`overflow-x:hidden` 으로 가리기 금지). 데스크톱은 전체 폭(--content-max none · 좌우 16px) 유지.
6. 외부 CDN · 라이브러리 금지(한 파일 그대로). 애니메이션 · 카운트업 · stagger 는 넣지 않는다(2단계).

## 기준표
| # | 기준 |
|---|---|
| 1 | `git status` 변경 파일이 범위의 파일뿐 |
| 2 | 기존 id 전부 남아 있음: `comm -23 /tmp/ids_before.txt <(grep -o 'id="[^"]*"' wiki.html \| sort -u)` 출력 없음 |
| 3 | 외부 URL(http/https 로 시작하는 script · link · @import · font) 추가 없음 |
| 4 | 히어로 KPI 값이 목록 데이터에서 계산되고 하드코딩 숫자 없음 |
| 5 | 시안의 가짜 값(일일 목표 · 영상 길이 · 이번 달 +N) 없음 |
| 6 | `node --check` 대신: wiki.html 안 <script> 를 추출해 `node --check` 통과 |
| 7 | `python3 scripts/test_readme_changelog.py` 통과, 버전 v4.28.0 이 5곳에 일치 |
| 8 | README.html 생성 없음 · 개인 절대경로 · 맥 이름 · .env 값 추가 없음 |

(회귀 21종 · 화면 캡처는 PM 이 직접 한다 — 이 환경은 localhost 가 막혀 있다.)

## 하지 말 것
커밋 · push · git add · 서버 · launchd 조작 · 장부 접근 · 새 API · 기존 기능 제거 · 모션 추가.

## 롤백
`git checkout -- wiki.html README.md docs/changelog/2026-12.md CLAUDE.md AGENTS.md docs/claude_history.md`

## 범위 밖
모션(2단계 CC-1214-D) · 서버 코드 · 데이터 추가.
