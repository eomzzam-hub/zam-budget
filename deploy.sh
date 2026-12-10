#!/usr/bin/env bash
# ZAM 앱을 GitHub Pages(eomzzam-hub/zam-budget)로 배포한다.
# 사용: bash deploy.sh
# 전제: gh / git 로그인 완료. 저장소가 없으면 먼저 GitHub에서 만들어 두어야 한다
#       (GitHub 연결에 저장소 만들기 권한이 없으면 gh repo create 가 거부된다).
set -e
cd "$(dirname "$0")"
REPO=eomzzam-hub/zam-budget
URL=https://eomzzam-hub.github.io/zam-budget/

if ! gh repo view "$REPO" >/dev/null 2>&1; then
  echo "· 저장소 $REPO 가 없습니다. GitHub에서 빈 저장소(public)를 먼저 만들어 주세요."
  gh repo create "$REPO" --public --description "ZAM (PWA)" || {
    echo "  (저장소를 만들지 못했습니다 — GitHub에서 직접 만들어 주세요)"; exit 1; }
fi

git remote remove origin 2>/dev/null || true
git remote add origin "https://github.com/$REPO.git"
git branch -M main
git push -u origin main --force

echo "· GitHub Pages 켜기 (main / 루트)"
gh api -X POST "/repos/$REPO/pages" -f "source[branch]=main" -f "source[path]=/" >/dev/null 2>&1 \
  || gh api -X PUT "/repos/$REPO/pages" -f "source[branch]=main" -f "source[path]=/" >/dev/null 2>&1 \
  || echo "  (Pages 설정 실패 — 이미 켜져 있거나 권한 부족)"

echo "· 배포 확인: $URL"
for i in $(seq 1 40); do
  code=$(curl -s -o /dev/null -w "%{http_code}" "$URL")
  echo "  시도 $i: HTTP $code"
  if [ "$code" = "200" ]; then
    if curl -s "$URL" | grep -q 'app-build" content="20261210-12'; then
      echo "· 배포 완료: $URL"
      exit 0
    fi
    echo "  (200 이지만 아직 예전 화면입니다 — 조금 뒤 다시 확인)"
  fi
  sleep 10
done
echo "· 아직 200이 아닙니다. 1~2분 뒤 $URL 를 새로고침해 보세요."
