# 작업 규칙

- 이 저장소는 공개용이다. 개인 프로젝트 이름, 내부 주소, 계정, 자산 정보가 필요한 스킬은 `local/`에 만든다. `local/`의 내용을 공개 파일, 커밋 메시지, PR에 옮기지 않는다.
- 스킬은 `skills/skill-writing`, 에이전트는 `skills/agent-writing`의 기준을 따른다.
- 설치된 항목은 이 폴더를 가리키는 링크다. 여기서 파일을 고치거나 브랜치를 바꾸면 사용 중인 스킬도 바로 바뀐다. 큰 변경은 별도 워크트리에서 한다.
- 커밋 전에 `bin/skills check`와 `python3 -m unittest discover -s tests`를 실행한다.
- `bin/skills`는 Python 표준 라이브러리만 사용한다.
