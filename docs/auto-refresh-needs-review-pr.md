# NEEDS_REVIEW 경고 PR화 설계 (061-C, 미적용)

상태: **설계만. `.github/workflows/auto-refresh.yml` 은 이 문서로 바뀌지 않았다.**
AGENTS.md 규칙 10(워크플로 수정은 정확한 diff 승인 후)에 따라, 아래 코드블록을
메인/사용자가 승인한 뒤에만 적용한다. 스크립트 쪽 신호
(`NEEDS_REVIEW`/`URGENT`/`FINGERPRINT`, `GITHUB_OUTPUT`, `--json-out`)는
061-C에서 이미 구현·테스트됐다.

## 현재 갭 (실측)

현행 워크플로는 `CHANGED`만 step output으로 뽑고, PR은 `CHANGED=1`
(쿠폰 강등 같은 파일 변경)일 때만 만든다. 그래서:

- 만료 임박·점검일 경과·라벨 불일치 경고(`NEEDS_REVIEW=1`)는
  Step Summary에만 남는다. 아무도 매일 Actions 요약을 열지 않으면 묻힌다.
- 060까지는 새 패치 감지(조치 필요)조차 `NEEDS_REVIEW`에 포함되지 않았다.
  061-C에서 조치 필요 감지를 포함시켰다.
- 실측 2026-12-21 11:55 KST 라이브 소스 실행:
  `CHANGED=0 NEEDS_REVIEW=1 URGENT=1 ACTIONABLE=0` —
  실버 팰리스 `SILVERPALACE1214` 만료 2026-12-22 00:59 KST(13시간 남음,
  가이드 8곳·허브 5곳 본문 언급), 쿠폰 점검일 2026-12-17(4일 경과).
  현행 워크플로였다면 이 긴급 경고로 PR은 열리지 않았다.
  다음 06:00 KST 정기 실행(12-22)은 만료(00:59) 이후라, 강등 PR 본문에
  "가이드 본문 잔재" 경고가 실리는 게 첫 표면화가 된다.

## 063-C 재확인 (2026-12-21 14:12 KST)

- 쿠폰 데이터셋 재점검으로 점검일 경과 경고는 해소됐다. 남은 경고는
  `SILVERPALACE1214` 만료 임박 긴급 1건뿐이며, 이는 만료 전까지
  정상 경고다(조기 강등 금지).
- 가이드 본문 언급 전부에 만료일을 병기했고, `auto_refresh`는
  만료일 병기 언급을 만료 후 정리 경고에서 제외한다. 따라서
  12-22 06:00 정기 실행의 강등 PR에 가이드 잔재 경고는 실리지
  않을 것으로 본다(실행 결과로 확인 필요).
- 워크플로 변경안 자체는 여전히 미적용이다. 적용은 승인 후 별도.

## 설계 원칙

1. **같은 문제는 PR 1개.** 경고·조치 항목 집합의 안정 지문
   `FINGERPRINT`(항목 키 해시, 남은 시간·경과 일수 같은 휘발성 값 제외)를
   브랜치명 `auto/review-<fingerprint>`에 박아 중복을 판정한다.
   본문 검색(`gh pr list --search`)은 인덱싱 지연이 있어 쓰지 않는다.
2. **보고서만 커밋.** 검토 PR의 diff는 `reports/auto-refresh.md`뿐이다.
   사이트 파일은 건드리지 않으므로 병합해도 배포 내용 변화가 없고,
   검증(build/check/js)도 `CHANGED=1`일 때만 돈다(현행 유지).
3. **해소되면 자동 종료.** `NEEDS_REVIEW=0`인 실행에서 열려 있는
   `auto/review-*` PR을 닫는다. 사람이 닫는 걸 잊어 낡은 경고가
   남아 있는 상태를 만들지 않는다.
4. **긴급은 제목으로.** `URGENT>0`이면 제목에 `[긴급 N]`.
   같은 fingerprint라도 긴급으로 승격되면 기존 PR 제목만 갱신한다
   (본문은 매일 시각만 바뀌므로 건드리지 않아 알림·churn을 만들지 않는다).
5. **권한 추가 없음.** 현행 `contents: write` + `pull-requests: write`로 충분하다.

타이밍: cron `0 21 * * *`(UTC)=06:00 KST. 긴급 창이 48시간이라
만료 전 최소 1회, 보통 2회 실행에서 긴급으로 표면화된다.
예: SILVERPALACE1214는 12-19 06:00 경고(67시간 전) → 12-20·12-21 06:00 긴급.

## 워크플로 변경안 (승인 후 적용, 미적용 코드)

`Run auto refresh` 스텝의 grep을 제거한다(스크립트가 `GITHUB_OUTPUT`에
`CHANGED`/`NEEDS_REVIEW`/`URGENT`/`FINGERPRINT`를 직접 쓴다).
`Validate`·`Create PR with changes`는 현행 그대로 두고, 아래 세 스텝을
`Create PR with changes` 뒤에 추가한다.

```yaml
      - name: Run auto refresh
        id: refresh
        run: |
          set -o pipefail
          python3 scripts/auto_refresh.py --json-out /tmp/auto-refresh.json | tee /tmp/auto-refresh.log
          cat reports/auto-refresh.md >> "$GITHUB_STEP_SUMMARY"
          URGENT=$(grep -o 'URGENT=[0-9]*' /tmp/auto-refresh.log | tail -1 | cut -d= -f2)
          if [ "${URGENT:-0}" -gt 0 ]; then
            echo "::warning title=NEXA 데이터 긴급 경고::긴급 ${URGENT}건 — reports/auto-refresh.md 확인"
          fi
      # Validate / Create PR with changes 스텝은 현행 그대로 (CHANGED=1 전용)
      - name: Surface review PR (dedup by fingerprint)
        if: steps.refresh.outputs.NEEDS_REVIEW == '1' && steps.refresh.outputs.CHANGED == '0'
        env:
          GH_TOKEN: ${{ github.token }}
          FP: ${{ steps.refresh.outputs.FINGERPRINT }}
          URGENT: ${{ steps.refresh.outputs.URGENT }}
        run: |
          set -euo pipefail
          BRANCH="auto/review-$FP"
          TITLE="[auto] 데이터 검토 필요"
          if [ "$URGENT" -gt 0 ]; then TITLE="[auto][긴급 $URGENT] 데이터 검토 필요"; fi
          EXISTING=$(gh pr list --base integration/026-home-tools --head "$BRANCH" \
            --state open --json number,title --jq '.[0] // empty')
          if [ -n "$EXISTING" ]; then
            NUM=$(echo "$EXISTING" | jq -r .number)
            OLD_TITLE=$(echo "$EXISTING" | jq -r .title)
            if [ "$OLD_TITLE" != "$TITLE" ]; then
              gh pr edit "$NUM" --title "$TITLE"
            fi
            echo "기존 검토 PR #$NUM 유지 (같은 fingerprint=$FP, 새 PR 없음)"
            exit 0
          fi
          # fingerprint가 바뀐 경우 옛 검토 PR은 새 PR로 대체한다
          gh pr list --base integration/026-home-tools --state open \
            --json number,headRefName \
            --jq '.[] | select(.headRefName | startswith("auto/review-")) | .number' \
          | while read -r n; do
              gh pr close "$n" --comment "새 fingerprint($FP) 검토 PR로 대체" --delete-branch
            done
          # 닫힌 PR의 브랜치가 남아 있으면(문제 재발) 날짜 접미사로 피한다
          if git ls-remote --exit-code --heads origin "$BRANCH" >/dev/null 2>&1; then
            BRANCH="$BRANCH-$(date -u +%Y%m%d)"
          fi
          git config user.name "nexa-auto-refresh[bot]"
          git config user.email "noreply@muse.dev"
          git checkout -b "$BRANCH"
          git add reports/auto-refresh.md
          git commit -m "[auto] data review needed ($FP)"
          git push origin "$BRANCH"
          gh pr create --base integration/026-home-tools --head "$BRANCH" \
            --title "$TITLE" --body-file reports/auto-refresh.md
      - name: Close superseded review PRs (changed run carries warnings)
        if: steps.refresh.outputs.CHANGED == '1'
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          set -euo pipefail
          gh pr list --base integration/026-home-tools --state open \
            --json number,headRefName \
            --jq '.[] | select(.headRefName | startswith("auto/review-")) | .number' \
          | while read -r n; do
              gh pr close "$n" --comment "자동 수정 PR 본문에 경고가 함께 실려 대체" --delete-branch
            done
      - name: Close resolved review PRs
        if: steps.refresh.outputs.NEEDS_REVIEW == '0'
        env:
          GH_TOKEN: ${{ github.token }}
        run: |
          set -euo pipefail
          gh pr list --base integration/026-home-tools --state open \
            --json number,headRefName \
            --jq '.[] | select(.headRefName | startswith("auto/review-")) | .number' \
          | while read -r n; do
              gh pr close "$n" --comment "경고 해소 확인 (NEEDS_REVIEW=0)" --delete-branch
            done
```

주의: `Close superseded`와 `Close resolved`는 `CHANGED=1 && NEEDS_REVIEW=0`
이면 둘 다 돌지만, 먼저 닫힌 PR은 두 번째 목록에 없어 무해하다.

## 대안 검토

- **Issue로 올리기**: diff가 필요 없어 더 단순하고 본문 갱신도 쉽다.
  다만 기존 자동화 흐름이 PR 중심이고, 보고서 파일 커밋이 이력으로 남는
  이점이 있어 PR을 1안으로 둔다. PR이 시끄럽다고 판단되면 같은
  fingerprint 판정을 Issue 제목/라벨로 옮기는 게 2안이다.
- **`--strict`로 잡 실패시키기**: 매일 빨간 X가 뜨면 실패 알림 피로로
  진짜 배포 실패까지 무시하게 된다. 기각.
- **Step Summary 유지(현행)**: 위 실측처럼 긴급 경고가 묻힌다. 기각.

## 적용·검증 절차 (승인 후)

1. 위 diff를 워크플로 파일에 적용(웹 UI 또는 `workflows` 권한 토큰).
2. `workflow_dispatch`로 수동 1회 실행 — 현재 상태라면 검토 PR 1개가
   열리는지, 재실행 시 새 PR 없이 "기존 검토 PR 유지" 로그가 찍히는지 확인.
3. 경고 해소(점검일 갱신 등) 후 수동 실행해 PR 자동 종료 확인.
4. 3일 관찰: 중복 PR 0, 제목 긴급 승격 동작 확인.
5. 롤백: 워크플로 커밋 revert 한 번. 스크립트 신호는 하위호환이라
   구 워크플로(grep `CHANGED`)와도 그대로 동작한다.

라벨(`auto-refresh`/`urgent`)을 붙이고 싶으면 라벨을 먼저 만들어야
`gh pr create --label`이 실패하지 않는다. 1차 적용에서는 라벨 없이 간다.
