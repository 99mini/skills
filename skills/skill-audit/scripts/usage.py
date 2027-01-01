#!/usr/bin/env python3
"""Claude Code 세션 기록에서 스킬과 에이전트 사용을 센다. 읽기만 한다."""
import argparse
import json
import os
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

HOME = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
COMMAND = re.compile(r"<command-name>/?([^<\s]+)</command-name>")
ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
# 사람이 쓴 말이 아닌 사용자 메시지
NOISE = ("<local-command", "<task-notification", "<bash-", "[Request interrupted", "Caveat:", "This session is being continued")
TEMP = re.compile(r"^(/private)?/(tmp|var/folders)/|^[a-z]:[/\\].*[/\\]AppData[/\\]Local[/\\]Temp[/\\]", re.I)


def text_of(message):
    c = message.get("content")
    if isinstance(c, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
            return ""
        c = "\n".join(b.get("text", "") for b in c if isinstance(b, dict) and b.get("type") == "text")
    if not isinstance(c, str):
        return ""
    return re.sub(r"<system-reminder>.*?</system-reminder>", "", c, flags=re.S).strip()


def events(since, include_temp):
    """(시각, 세션, 프로젝트, 종류, 이름, 글)을 차례로 낸다. 이어받은 세션에 복사된 기록은 한 번만 센다."""
    seen = set()
    for path in sorted((HOME / "projects").glob("**/*.jsonl")):
        if path.stat().st_mtime < since.timestamp():
            continue
        sub = "subagents" in path.parts
        with path.open(encoding="utf-8", errors="replace") as f:
            for line in f:
                is_user = '"type":"user"' in line or '"type": "user"' in line
                if not is_user and not re.search(r'"name": ?"(Skill|Agent|Task)"', line):
                    continue
                if is_user and '"tool_result"' in line:
                    continue
                try:
                    d = json.loads(line)
                    at = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00"))
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                key = d.get("uuid") or (path, line)
                if at < since or key in seen:
                    continue
                seen.add(key)
                cwd = d.get("cwd") or ""
                if TEMP.match(cwd) and not include_temp:
                    continue
                base = (at.astimezone(), d.get("sessionId") or path.stem, cwd)
                message = d.get("message") or {}
                if d.get("type") == "user":
                    if sub or d.get("isMeta") or d.get("isSidechain") or d.get("isCompactSummary"):
                        continue
                    text = text_of(message)
                    if not text or text.startswith(NOISE):
                        continue
                    m = COMMAND.search(text)
                    if m:
                        a = ARGS.search(text)
                        yield *base, "command", m.group(1), (a.group(1).strip() if a else "")
                    else:
                        yield *base, "prompt", "", text
                elif d.get("type") == "assistant":
                    for b in message.get("content") or []:
                        if not isinstance(b, dict) or b.get("type") != "tool_use":
                            continue
                        given = b.get("input") or {}
                        if b.get("name") == "Skill" and given.get("skill"):
                            yield *base, "skill", given["skill"].lstrip("/"), ""
                        elif b.get("name") in ("Agent", "Task") and given.get("subagent_type"):
                            yield *base, "agent", given["subagent_type"], ""


def installed():
    """전역에 설치된 이름과 설치일."""
    found = {}
    for kind, paths in (("skill", (HOME / "skills").glob("*/SKILL.md")), ("agent", (HOME / "agents").glob("**/*.md"))):
        for p in paths:
            item = p.parent if kind == "skill" else p
            name = item.name if kind == "skill" else item.stem
            found[(kind, name)] = datetime.fromtimestamp(item.lstat().st_mtime).date()
    return found


def uses_of(log, called, look=True):
    """(시각, 세션, 프로젝트, 종류, 이름, 직접|자동). look이 거짓이면 프로젝트 폴더를 열어 보지 않는다."""
    uses, last_command = [], {}
    for at, session, cwd, kind, name, _ in log:
        # 내장 명령(/model 등)은 세지 않는다. 프로젝트 스킬은 그 폴더에 있는지로 구분한다.
        if kind == "command" and (name in called or (look and (Path(cwd) / ".claude/skills" / name).is_dir())):
            uses.append((at, session, cwd, "skill", name, "직접"))
            last_command[session] = name
        elif kind == "prompt":
            last_command.pop(session, None)
        elif kind in ("skill", "agent"):
            # 직접 입력한 /이름 뒤에 같은 스킬 호출이 바로 기록되면 한 번으로 센다.
            if kind == "skill" and last_command.get(session) == name:
                last_command.pop(session)
                continue
            uses.append((at, session, cwd, kind, name, "자동"))
    return uses


def short(text, n=160):
    text = re.sub(r"\s+", " ", text)
    return text if len(text) <= n else text[: n - 1] + "…"


def project(cwd):
    return Path(cwd).name or "?"


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # Windows의 기본 인코딩은 이모지가 든 요청에서 멈춘다.
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--name", help="이 스킬이나 에이전트를 쓴 요청과 직후 반응")
    p.add_argument("--prompts", action="store_true", help="여러 날 반복된 요청")
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("--include-temp", action="store_true", help="임시 폴더에서 돌린 시험 세션도 포함")
    a = p.parse_args()
    if not (HOME / "projects").is_dir():
        sys.exit(f"세션 기록이 없습니다: {HOME / 'projects'}")
    since = datetime.fromtimestamp(time.time()).astimezone() - timedelta(days=a.days)
    log = sorted(events(since, a.include_temp), key=lambda e: e[0])
    if not log:
        sys.exit("이 기간의 기록이 없습니다.")
    print(f"기간 {log[0][0]:%Y-%m-%d} ~ {log[-1][0]:%Y-%m-%d} (요청 {a.days}일), 세션 {len({e[1] for e in log})}개\n")
    have = installed()
    called = {n for *_, k, n, _ in log if k == "skill"} | {n for k, n in have if k == "skill"}

    uses = uses_of(log, called)

    if a.name:
        said = defaultdict(list)
        for at, session, _, kind, name, text in log:
            if kind in ("prompt", "command"):
                said[session].append((at, text if kind == "prompt" else f"/{name} {text}"))
        hits = [u for u in uses if u[4] == a.name]
        print(f"{a.name}: {len(hits)}회" + (f", 최근 {a.limit}회만 표시" if len(hits) > a.limit else ""))
        for at, session, cwd, _, _, how in hits[-a.limit:]:
            before = [t for w, t in said[session] if w <= at]
            after = [t for w, t in said[session] if w > at]
            print(f"\n{at:%m-%d %H:%M} {project(cwd)} ({how}) 세션 {session[:8]}")
            print("  요청:", short(before[-1]) if before else "(없음)")
            print("  직후:", short(after[0]) if after else "(없음)")
        return

    if a.prompts:
        groups = defaultdict(list)
        for at, session, cwd, kind, _, text in log:
            if kind == "prompt" and len(text) <= 300:
                key = re.sub(r"\d+", "#", re.sub(r"[\s.,!?~]+", "", text.lower()))[:24]
                groups[key].append((at, session, cwd, text))
        rows = [(len({x[0].date() for x in g}), len(g), g) for g in groups.values()]
        rows = sorted((r for r in rows if r[0] > 1), key=lambda r: (-r[0], -r[1]))
        print("일수  횟수  프로젝트  예시 (앞부분이 비슷한 것끼리 묶음. 표현이 다르면 따로 나온다)")
        for days, n, g in rows[: a.limit]:
            print(f"{days:>4} {n:>5} {len({x[2] for x in g}):>7}   {short(g[-1][3], 90)}")
        return

    table = defaultdict(list)
    for u in uses:
        table[(u[3], u[4])].append(u)
    print("종류   직접  자동  세션  프로젝트  마지막  설치일  이름")
    for (kind, name), us in sorted(table.items(), key=lambda x: -len(x[1])):
        day = have.get((kind, name))
        print(f"{kind:<6} {sum(u[5] == '직접' for u in us):>4} {sum(u[5] == '자동' for u in us):>5} {len({u[1] for u in us}):>5}"
              f" {len({u[2] for u in us}):>7}     {us[-1][0]:%m-%d}   {day.strftime('%m-%d') if day else '-':<5}  {name}")
    idle = sorted((k, n, d) for (k, n), d in have.items() if (k, n) not in table)
    if idle:
        print("\n전역에 설치됐지만 이 기간에 쓰이지 않음:")
        for kind, name, day in idle:
            print(f"  {kind:<6} {name} (설치 {day})")


if __name__ == "__main__":
    main()
