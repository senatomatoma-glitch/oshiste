#!/usr/bin/env bash
# 실패 요약 한 줄 — 실제 오류 원인과 영향을 받은 단계를 GitHub 오류 주석 + Step Summary 에 남긴다.
# (P2: 실패 알림/요약만 보고도 어느 단계가 무엇 때문에 깨졌는지 알 수 있게)
#
# 사용:
#   CI_LABEL="sync-team-videos" \
#   CI_STEP_RESULTS="checkout=success deps=success sync_videos=failure ..." \
#   bash scripts/ci_failure_summary.sh
# ci_push_with_retry.sh 가 남긴 사유 파일($RUNNER_TEMP/oshiste_ci_push_error.txt)이 있으면 그 원인을 그대로 쓴다.
set -uo pipefail

LABEL="${CI_LABEL:-oshiste}"
STEP_RESULTS="${CI_STEP_RESULTS:-}"
ERR_DIR="${RUNNER_TEMP:-/tmp}"
ERR_FILE="$ERR_DIR/oshiste_ci_push_error.txt"

FAILED=""
for pair in $STEP_RESULTS; do
  id="${pair%%=*}"
  outcome="${pair#*=}"
  case "$outcome" in
    failure|cancelled|timed_out)
      if [ -z "$FAILED" ]; then FAILED="$id"; fi
      ;;
  esac
done
if [ -z "$FAILED" ]; then FAILED="unknown(로그 확인)"; fi

REASON=""
if [ -f "$ERR_FILE" ]; then
  REASON="$(head -1 "$ERR_FILE" 2>/dev/null || true)"
  # ci_push_with_retry.sh 가 남긴 '워크플로=… · 실패 단계=… · 원인=…' 에서 원인만 뽑는다
  case "$REASON" in
    *"원인="*) REASON="${REASON#*원인=}" ;;
  esac
fi
if [ -z "$REASON" ]; then
  REASON="로그에서 실패 원인을 확인하세요"
fi

LINE="워크플로=${LABEL} · 영향 단계=${FAILED} · 원인=${REASON}"
echo "::error::${LINE}"
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  {
    echo "## ❌ 실패 요약"
    echo ""
    echo "- ${LINE}"
  } >> "$GITHUB_STEP_SUMMARY"
fi
