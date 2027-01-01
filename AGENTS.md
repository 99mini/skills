# 작업 규칙

- 이 저장소는 공개용이다. 개인 프로젝트 이름, 내부 주소, 계정, 자산 정보가 필요한 스킬은 `local/`에 만든다. `local/`의 내용을 공개 파일, 커밋 메시지, PR에 옮기지 않는다.
- 스킬은 `skills/skill-writing`, 에이전트는 `skills/agent-writing`의 기준을 따른다.
- 설치된 항목은 이 폴더를 가리키는 링크다. 여기서 파일을 고치거나 브랜치를 바꾸면 사용 중인 스킬도 바로 바뀐다. 큰 변경은 별도 워크트리에서 한다.
- 커밋 전에 `bin/skills check`와 `python3 -m unittest discover -s tests`를 실행한다.
- 클론한 뒤 `git config core.hooksPath .githooks`로 푸시 전 검사를 켠다. `--no-verify`로 건너뛰지 않는다. PR과 이슈의 제목과 본문은 훅이 검사하지 못하므로 직접 확인한다.
- `bin/skills`는 Python 표준 라이브러리만 사용한다.
- 설치 동작은 `install.sh`, `install.ps1`, `bin/skills` 세 곳에 있다. 하나를 바꾸면 나머지도 맞추고 `tests/test_install.py`에서 확인한다. `install.ps1`은 BOM이 있는 UTF-8로 저장한다.

## 커밋과 PR

- 커밋 메시지와 PR 제목은 [Conventional Commits 1.0.0](https://www.conventionalcommits.org/ko/v1.0.0/)을 따른다: `<타입>[적용 범위]: <설명>`. 설명은 한국어로 쓴다.
  - 타입은 `feat`, `fix`, `docs`, `refactor`, `test`, `ci`, `chore`를 쓰고, 범위는 스킬, 에이전트 이름이나 `cli`로 한다. 예: `fix(land): 쌓인 PR의 base 변경 순서 수정`
  - 스킬과 에이전트의 지시문은 문서가 아니라 동작이다. 동작을 더하면 `feat`, 잘못된 동작을 고치면 `fix`로 쓴다.
  - 스킬 이름 변경이나 삭제처럼 기존 사용자가 깨지는 변경은 `feat(land)!:`처럼 `!`를 붙이고 `BREAKING CHANGE:` 꼬리말에 바꾸는 방법을 적는다.
- `main`에 직접 푸시하지 않고 PR로 올린다. GitHub 규칙이 직접 푸시와 `check` 실패를 막고, PR 제목 형식도 `check`에서 검사한다. 바로 처리하지 않을 문제나 논의가 필요한 변경은 이슈로 남기고, PR 본문에서 `Closes #번호`로 연결한다.
- PR은 항상 스쿼시로 병합한다. PR 제목과 본문이 `main`의 커밋 메시지가 되므로 병합 전에 둘 다 확인한다.
