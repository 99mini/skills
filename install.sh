#!/bin/sh
# 스킬과 에이전트를 설치한다 (macOS, Linux). Windows는 install.ps1을 쓴다.
set -eu

ROOT=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd -P)

fail() { printf '%s\n' "$*" >&2; exit 1; }

usage() {
  cat <<'EOF'
사용법: ./install.sh [--uninstall] [--project 폴더] 이름...
        ./install.sh [--uninstall] [--project 폴더] --all

  --project 폴더   전역(~/.claude) 대신 이 워크스페이스에 적용
  --uninstall      설치 해제

이름:
EOF
  for p in "$ROOT"/skills/*/ "$ROOT"/agents/*.md; do
    [ -e "$p" ] && printf '  %s\n' "$(basename "$p" .md)"
  done
}

# 이 저장소를 가리키는 링크만 우리가 만든 것으로 본다.
ours() {
  [ -L "$1" ] || return 1
  case $(readlink "$1") in "$ROOT"/*) return 0 ;; *) return 1 ;; esac
}

# 내 컴퓨터를 가리키는 링크가 프로젝트에 커밋되지 않게 한다.
exclude() {
  git -C "$project" rev-parse --is-inside-work-tree >/dev/null 2>&1 || return 0
  git -C "$project" check-ignore -q ".claude/$1" 2>/dev/null && return 0
  file=$(git -C "$project" rev-parse --path-format=absolute --git-path info/exclude)
  mkdir -p "$(dirname "$file")"
  # 마지막 줄에 줄바꿈이 없으면 앞 규칙과 붙지 않게 한다.
  if [ -s "$file" ] && [ -n "$(tail -c 1 "$file")" ]; then echo >>"$file"; fi
  printf '/%s.claude/%s\n' "$(git -C "$project" rev-parse --show-prefix)" "$1" >>"$file"
}

# 고른 항목마다 "$1 <skills/이름 또는 agents/이름.md>"를 실행한다.
each() {
  action=$1
  shift
  for name in "$@"; do
    if [ -d "$ROOT/skills/$name" ]; then "$action" "skills/$name"; fi
    if [ -f "$ROOT/agents/$name.md" ]; then "$action" "agents/$name.md"; fi
  done
}

find_blocked() {
  if { [ -e "$base/$1" ] || [ -L "$base/$1" ]; } && ! ours "$base/$1"; then
    blocked="$blocked
  $base/$1"
  fi
}

link() {
  mkdir -p "$(dirname "$base/$1")"
  if [ -L "$base/$1" ]; then rm "$base/$1"; fi
  ln -s "$ROOT/$1" "$base/$1"
  if [ -n "$project" ]; then exclude "$1"; fi
  printf '연결: %s\n' "$base/$1"
}

unlink_ours() {
  if ours "$base/$1"; then
    rm "$base/$1"
    printf '해제: %s\n' "$base/$1"
  elif [ -e "$base/$1" ] || [ -L "$base/$1" ]; then
    printf '건너뜀(이 저장소의 링크가 아님): %s\n' "$base/$1"
  fi
}

case $(uname -s) in
  # Git Bash의 ln -s는 링크 대신 복사본을 만든다.
  MINGW* | MSYS* | CYGWIN*) fail "Windows에서는 install.ps1을 사용하세요." ;;
esac

all='' project='' uninstall='' count=$#
while [ "$count" -gt 0 ]; do
  arg=$1
  shift
  count=$((count - 1))
  case $arg in
    -h | --help) usage; exit 0 ;;
    --all) all=1 ;;
    --uninstall) uninstall=1 ;;
    --project)
      [ "$count" -gt 0 ] || fail "--project 뒤에 폴더를 적으세요."
      project=$(CDPATH='' cd -- "$1" 2>/dev/null && pwd -P) || fail "$1: 폴더가 없습니다."
      shift
      count=$((count - 1))
      ;;
    -*) fail "$arg: 모르는 옵션입니다. ./install.sh --help를 확인하세요." ;;
    # 이름만 뒤로 돌려, 다 읽고 나면 "$@"에 이름만 남는다.
    *) set -- "$@" "$arg" ;;
  esac
done

if [ -n "$all" ]; then
  set --
  for p in "$ROOT"/skills/*/ "$ROOT"/agents/*.md; do
    if [ -e "$p" ]; then set -- "$@" "$(basename "$p" .md)"; fi
  done
elif [ $# -eq 0 ]; then
  usage >&2
  exit 1
fi

for name in "$@"; do
  case $name in '' | *[!a-z0-9-]*) fail "$name: 없는 이름입니다. ./install.sh --help로 확인하세요." ;; esac
  [ -d "$ROOT/skills/$name" ] || [ -f "$ROOT/agents/$name.md" ] ||
    fail "$name: 없는 이름입니다. ./install.sh --help로 확인하세요."
done

if [ -n "$project" ]; then base=$project/.claude; else base=${CLAUDE_CONFIG_DIR:-$HOME/.claude}; fi

if [ -n "$uninstall" ]; then
  each unlink_ours "$@"
  exit 0
fi

# 하나라도 막히면 아무것도 바꾸지 않는다.
blocked=''
each find_blocked "$@"
[ -z "$blocked" ] || fail "이미 다른 파일이 있어 덮어쓰지 않았습니다:$blocked"
each link "$@"
