#!/usr/bin/env bash
# 오시스테 공용 — main push 를 최대 3회까지 안전 재시도한다.
#
# 왜: 4개 워크플로(Oshiste Sheet Sync · sync-team-profiles · sync-team-videos · update-idol-news)가
#     같은 main 으로 push 한다. 다른 실행이 먼저 push 했거나 사람이 commits 를 올린 직후면
#     git push 가 non-fast-forward 로 거절된다(#537 — 46개 파일 push 거부, 2027-01-01).
#     공통 concurrency 그룹(oshiste-main-push)으로 한 번에 하나만 실행되게 줄 세우고,
#     여기서는 push 직전에 origin/main 위로 rebase 한 뒤 다시 시도한다.
#
# 안전 원칙:
#   - 충돌(rebase conflict)이 나면 자동 해소로 남의 데이터를 덮어쓰지 않고 rebase --abort 후 즉시 안전 실패한다.
#   - rebase 로 원격 변경을 실제로 받아온 경우에만 --verify 명령으로 재검증한다(실패하면 push 안 함).
#   - non-fast-forward 계열 거절만 재시도한다. 권한/보호 규칙 오류는 재시도해도 같으므로 바로 실패한다.
#   - 실패 시 실제 원인과 영향 단계를 한 줄(CI_PUSH_FAILED …)로 남겨 실패 요약에서 바로 읽을 수 있게 한다.
#
# 사용법:
#   bash scripts/ci_push_with_retry.sh [--label NAME] [--verify "SHELL COMMAND"]
#     --label   로그·요약에 찍을 워크플로 이름 (기본: oshiste)
#     --verify  rebase 로 원격 변경을 받아온 경우에만 다시 실행할 검증 명령
# 전제: 호출 전에 로컬 변경을 이미 커밋해 둔 상태.
set -uo pipefail

LABEL="oshiste"
VERIFY=""
MAX_ATTEMPTS=3

while [ "$#" -gt 0 ]; do
  case "$1" in
    --label)
      LABEL="${2:-$LABEL}"
      shift 2
      ;;
    --verify)
      VERIFY="${2:-}"
      shift 2
      ;;
    *)
      echo "CI_PUSH_FAILED label=$LABEL stage=args reason=unknown argument $1" >&2
      exit 2
      ;;
  esac
done

ERR_DIR="${RUNNER_TEMP:-/tmp}"
ERR_FILE="$ERR_DIR/oshiste_ci_push_error.txt"
OUT_FILE="$(mktemp)"
trap 'rm -f "$OUT_FILE"' EXIT
rm -f "$ERR_FILE"

# git 출력 여러 줄 → 한 줄(최대 240자)
oneline() {
  tr '\r\n' '  ' < "$1" | sed -e 's/[[:space:]]\{1,\}/ /g' -e 's/^ //' -e 's/ $//' | cut -c1-240
}

record_fail() {  # $1=영향 단계  $2=원인 한 줄
  local stage="$1" reason="$2"
  local line="워크플로=${LABEL} · 실패 단계=${stage} · 원인=${reason}"
  printf '%s\n' "$line" > "$ERR_FILE"
  echo "CI_PUSH_FAILED label=${LABEL} stage=${stage} reason=${reason}" >&2
  echo "::error::${line}"
}

for attempt in $(seq 1 "$MAX_ATTEMPTS"); do
  # 1) 원격 main 최신 상태 받아오기
  if ! git fetch origin main --quiet > "$OUT_FILE" 2>&1; then
    echo "CI_PUSH_RETRY label=${LABEL} attempt=${attempt} stage=fetch reason=$(oneline "$OUT_FILE")" >&2
    sleep $((attempt * 5))
    continue
  fi

  # fetch-depth: 1 같은 얕은 체크아웃에서는 rebase 에 공통 조상이 필요하다 → 이력을 받아온다
  GIT_DIR="$(git rev-parse --git-dir)"
  if [ -f "$GIT_DIR/shallow" ]; then
    git fetch --unshallow origin main --quiet > "$OUT_FILE" 2>&1 || true
  fi

  # 2) origin/main 위로 rebase — 충돌이면 자동 해소하지 않고 안전 실패
  BEFORE="$(git rev-parse HEAD)"
  if ! git rebase origin/main > "$OUT_FILE" 2>&1; then
    CONFLICTS="$(git diff --name-only --diff-filter=U 2>/dev/null | tr '\n' ',' | sed -e 's/,$//')"
    git rebase --abort > /dev/null 2>&1 || true
    if [ -z "$CONFLICTS" ]; then
      CONFLICTS="$(oneline "$OUT_FILE")"
    fi
    record_fail "rebase(${attempt}/${MAX_ATTEMPTS})" "충돌 — ${CONFLICTS} (자동 해소하지 않고 중단)"
    exit 1
  fi
  AFTER="$(git rev-parse HEAD)"

  # 3) rebase 로 원격 커밋을 실제로 받아온 경우에만 재검증(실패하면 push 하지 않는다)
  if [ "$AFTER" != "$BEFORE" ] && [ -n "$VERIFY" ]; then
    bash -c "$VERIFY" > "$OUT_FILE" 2>&1
    VERIFY_RC=$?
    if [ "$VERIFY_RC" -ne 0 ]; then
      VERIFY_REASON="$(oneline "$OUT_FILE")"
      [ -z "$VERIFY_REASON" ] && VERIFY_REASON="검증 명령 종료 코드 ${VERIFY_RC}"
      record_fail "verify(${attempt}/${MAX_ATTEMPTS})" "rebase 후 재검증 실패 — ${VERIFY_REASON}"
      exit 1
    fi
  fi

  # 4) push — 성공하면 끝
  if git push origin HEAD:main > "$OUT_FILE" 2>&1; then
    echo "CI_PUSH_OK label=${LABEL} attempt=${attempt}"
    exit 0
  fi

  REASON="$(oneline "$OUT_FILE")"
  # non-fast-forward 계열만 재시도 대상. 권한/보호 규칙 오류는 바로 실패한다.
  if ! grep -qiE "non-fast-forward|fetch first|stale info" "$OUT_FILE"; then
    record_fail "push(${attempt}/${MAX_ATTEMPTS})" "$REASON"
    exit 1
  fi
  echo "CI_PUSH_RETRY label=${LABEL} attempt=${attempt} stage=push reason=${REASON}" >&2
  sleep $((attempt * 5))
done

record_fail "push(${MAX_ATTEMPTS}/${MAX_ATTEMPTS})" "${MAX_ATTEMPTS}회 모두 거절됨 — $(oneline "$OUT_FILE")"
exit 1
