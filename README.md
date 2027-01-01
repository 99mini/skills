# skills

Claude Code에서 쓰는 스킬과 에이전트를 만들고, 전역이나 워크스페이스에 설치하는 저장소입니다.

| 이름 | 종류 | 하는 일 |
|---|---|---|
| [next-task](skills/next-task/SKILL.md) | 스킬 | 저장소 상태를 보고 다음 작업을 골라 PR까지 진행 |
| [pr-writing](skills/pr-writing/SKILL.md) | 스킬 | 변경을 목적별 커밋으로 나누고, 처음 보는 사람이 이해할 PR 작성 |
| [land](skills/land/SKILL.md) | 스킬 | 지정한 PR을 순서대로 병합하고, 요청하면 배포까지 확인 |
| [review-response](skills/review-response/SKILL.md) | 스킬 | 받은 리뷰 지적을 코드에서 확인해 고치거나, 근거를 들어 답변 |
| [deps-sweep](skills/deps-sweep/SKILL.md) | 스킬 | 의존성 봇 PR과 보안 알림을 모아 묶고, 깨지는 것은 나누고, 해소된 것은 닫기 |
| [research-round](skills/research-round/SKILL.md) | 스킬 | 주제 하나를 1차 출처와 실험으로 조사하고 기록 |
| [research-recheck](skills/research-recheck/SKILL.md) | 스킬 | 전에 조사한 내용이 아직 맞는지 확인해 달라진 것만 수정 |
| [test-writing](skills/test-writing/SKILL.md) | 스킬 | 코드가 틀리면 실패하는 테스트를 쓰고, 일부러 망가뜨려 확인 |
| [skill-writing](skills/skill-writing/SKILL.md) | 스킬 | 좋은 스킬을 만들고 고치는 방법 |
| [skill-audit](skills/skill-audit/SKILL.md) | 스킬 | 세션 기록에서 스킬 사용 빈도와 효용을 점검해 개선 제안, 점검할 때 디스코드 알림(선택) |
| [agent-writing](skills/agent-writing/SKILL.md) | 스킬 | 좋은 에이전트를 만들고 고치는 방법 |
| [pr-reviewer](agents/pr-reviewer.md) | 에이전트 | PR을 작성자와 독립적으로 검토 |
| [source-finder](agents/source-finder.md) | 에이전트 | 질문 하나의 답을 1차 출처에서 원문 인용과 함께 찾기 |
| [claim-checker](agents/claim-checker.md) | 에이전트 | 글의 주장을 출처와 독립적으로 대조 |

## 설치

Python 3.9 이상과 git이 필요합니다. GitHub의 PR과 이슈를 다루는 항목은 로그인된 [GitHub CLI](https://cli.github.com)도 사용합니다.

```bash
bin/skills list
bin/skills install next-task land pr-reviewer    # 전역: ~/.claude
bin/skills install land --project ~/dev/my-app   # 그 워크스페이스에만
bin/skills install --all                         # 공개와 로컬 모두
bin/skills uninstall land
```

설치하면 이 저장소를 가리키는 링크가 생기므로, 여기서 고치면 바로 반영됩니다. 이미 있는 다른 파일은 덮어쓰지 않습니다. 워크스페이스에 만든 링크는 `.git/info/exclude`에 등록되어 커밋되지 않습니다. 팀과 공유하려면 `--copy --project <폴더>`로 복사해 커밋하세요.

같은 이름이 양쪽에 있으면 스킬은 전역이, 에이전트는 워크스페이스가 우선합니다.

## 새로 만들기

```bash
bin/skills new skill my-skill            # 공개
bin/skills new skill my-skill --local    # 나만 사용
bin/skills new agent my-agent --local
bin/skills check
```

`local/`은 git에서 제외됩니다. 백업도 되지 않으니 필요하면 따로 보관하세요.

이 저장소를 고칠 때는 클론한 뒤 한 번 훅을 켜세요. `git push`할 때마다 올라갈 커밋을 검사해 문제가 있으면 막습니다.

```bash
git config core.hooksPath .githooks
```

`check`는 형식과 함께 공개 파일에 홈 폴더 경로, 이메일, 사설 IP, 비밀 키가 있는지 검사합니다. 공개하면 안 되는 프로젝트 이름은 `local/private-words.txt`에 한 줄에 하나씩 적으면 함께 찾습니다. 모든 비밀을 찾아내지는 못하니 올리기 전에 diff도 확인하세요.

## 라이선스

[MIT](LICENSE)
