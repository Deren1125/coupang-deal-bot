# coupang-deal-bot — AGENTS.md (Codex·Antigravity·모든 AI)

이 저장소의 규칙은 `CLAUDE.md` 와 같다. 일을 시작하기 전에 **`CLAUDE.md` 전체**와 **ops-board `ai_common.md`(모든 AI 공통 규칙)** 를 먼저 읽어라.
ops-board 는 Blog-Auto 저장소(github.com/Deren1125/Blog-Auto)의 가지다. Blog-Auto 클론에서:
```
git fetch -q --no-write-fetch-head origin +ops-board:refs/remotes/origin/ops-board
git show origin/ops-board:ai_common.md
git show origin/ops-board:owner_decisions.md | tail -80
```
그다음 `board.md`·`roles.md`(같은 가지)와 Blog-Auto `docs/ai_ops_playbook.md` 를 읽는다.

꼭 지킬 것 3가지:
- 배포: `main` 에 push → 서버가 자동 업데이트. 강제 push 금지.
- 테스트: `PYTHONPATH=src .venv/bin/python -m pytest -q -p no:cacheprovider` — 원래 실패 3개(CLAUDE.md) 외 실패가 있으면 push 하지 않는다.
- 비밀(.env·토큰·쿠키·API 키)은 출력·커밋 금지. 서버 작업 폴더는 실서버 — worktree 에서 작업하고 `git add -A` 금지.
