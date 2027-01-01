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

운영체제별로 나누지 않고 모두 같은 파일을 macOS, Linux, Windows에서 씁니다. 한 OS에서만 되는 것은 `skill-audit`의 디스코드 알림(macOS)뿐이고, 없어도 점검은 됩니다.

## 설치

git만 있으면 됩니다. 저장소를 계속 둘 곳에 클론한 뒤 설치할 이름을 적으세요. 이름 없이 실행하면 고를 수 있는 이름이 나옵니다.

macOS, Linux:

```bash
git clone https://github.com/99mini/skills.git
cd skills
./install.sh next-task land pr-reviewer          # 전역: ~/.claude
./install.sh --project ~/dev/my-app land         # 그 워크스페이스에만
./install.sh --all                               # 전부
./install.sh --uninstall land
```

Windows PowerShell:

```powershell
git clone https://github.com/99mini/skills.git
cd skills
powershell -ExecutionPolicy Bypass -File .\install.ps1 next-task land pr-reviewer
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Project C:\dev\my-app land
powershell -ExecutionPolicy Bypass -File .\install.ps1 -All
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Uninstall land
```

`-ExecutionPolicy Bypass`는 이 실행에만 적용되고 컴퓨터의 설정을 바꾸지 않습니다.

설치하면 이 저장소를 가리키는 링크가 생기므로 `git pull`만 하면 업데이트됩니다. Windows의 에이전트는 복사본이라 `git pull` 뒤에 다시 설치해야 합니다. 이미 있는 다른 파일은 덮어쓰지 않습니다. 워크스페이스에 설치한 것은 `.git/info/exclude`에 등록되어 커밋되지 않습니다.

일부 항목은 쓸 때 필요한 것이 더 있습니다.

- GitHub의 PR과 이슈를 다루는 항목: 로그인된 [GitHub CLI](https://cli.github.com)
- `skill-audit`: Python 3.9 이상

같은 이름이 양쪽에 있으면 스킬은 전역이, 에이전트는 워크스페이스가 우선합니다.

## 새로 만들기

이 저장소를 고치거나 나만 쓰는 스킬을 만들 때는 `bin/skills`를 씁니다. Python 3.9 이상이 필요합니다. Windows에서는 `python bin/skills …`로 실행하고, 링크를 만들 수 있게 개발자 모드를 켜세요.

```bash
bin/skills new skill my-skill            # 공개
bin/skills new skill my-skill --local    # 나만 사용
bin/skills new agent my-agent --local
bin/skills check
bin/skills install my-skill              # local/에 있는 것도 설치
bin/skills list                          # 목록과 설치 상태
```

팀과 공유하려면 `bin/skills install my-skill --copy --project <폴더>`로 복사해 커밋하세요.

`local/`은 git에서 제외됩니다. 백업도 되지 않으니 필요하면 따로 보관하세요.

이 저장소를 고칠 때는 클론한 뒤 한 번 훅을 켜세요. `git push`할 때마다 올라갈 커밋을 검사해 문제가 있으면 막습니다.

```bash
git config core.hooksPath .githooks
```

`check`는 형식과 함께 공개 파일에 홈 폴더 경로, 이메일, 사설 IP, 비밀 키가 있는지 검사합니다. 공개하면 안 되는 프로젝트 이름은 `local/private-words.txt`에 한 줄에 하나씩 적으면 함께 찾습니다. 모든 비밀을 찾아내지는 못하니 올리기 전에 diff도 확인하세요.

## 라이선스

[MIT](LICENSE)
