#!/usr/bin/env python3
"""스킬을 점검할 때가 되면 디스코드로 알린다. 매주 한 번 횟수만 세며, 이름과 대화 내용은 보내지 않는다. macOS 전용.

  on      표준 입력으로 받은 웹훅 주소로 시험 알림을 보내고 켠다: pbpaste | remind.py on
  update  웹훅과 기록은 두고 프로그램만 지금 것으로 바꾼다
  status  켜져 있는지와 마지막 실행 결과
  off     끄고 웹훅 주소와 기록을 지운다
  run     지금 한 번 실행한다 (launchd가 부른다)"""
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

import usage

FOLDER = Path(os.environ.get("SKILL_AUDIT_DIR") or Path.home() / ".config/skill-audit")
WEBHOOK, STATE = FOLDER / "discord-webhook", FOLDER / "state.json"
LABEL = "skill-audit.remind"
PLIST = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"
WHEN = {"Weekday": 1, "Hour": 9, "Minute": 30}
WINDOW, SETTLE, EVERY = 30, 14, 28  # 사용을 보는 기간, 설치 뒤 기다리는 기간, 점검 주기(일)
ADDRESS = re.compile(r"(https://((ptb|canary)\.)?discord(app)?\.com|http://127\.0\.0\.1:\d+)/api/(v\d+/)?webhooks/\d+/[\w-]+", re.A)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def send(address, text, tries=3, pause=60):
    """주소를 아는 사람은 채널에 쓸 수 있으므로 오류에 주소를 넣지 않는다."""
    body = json.dumps({"content": text, "allowed_mentions": {"parse": []}}).encode()
    # Discord는 urllib의 기본 User-Agent를 거절한다.
    headers = {"Content-Type": "application/json", "User-Agent": "skill-audit"}
    for left in range(tries, 0, -1):
        try:
            request = urllib.request.Request(address, data=body, headers=headers)
            urllib.request.build_opener(NoRedirect).open(request, timeout=10).close()
            return
        except urllib.error.HTTPError as e:
            e.close()
            problem = f"Discord가 {e.code}로 답했습니다"
            if e.code < 500 and e.code != 429:
                break
        except OSError:
            problem = "Discord에 연결할 수 없습니다"
        if left > 1:
            time.sleep(pause)
    raise RuntimeError(problem)


def installed():
    """전역에 설치된 (종류, 이름)과 설치일. 링크의 대상은 보지 않는다: launchd는 외장 디스크를 읽지 못할 수 있다."""
    found = {}
    for kind in ("skill", "agent"):
        folder = usage.HOME / f"{kind}s"
        for item in sorted(folder.iterdir()) if folder.is_dir() else ():
            if kind == "skill" and (item.is_symlink() or (item / "SKILL.md").is_file()):
                name = item.name
            elif kind == "agent" and item.suffix == ".md":
                name = item.stem
            else:
                continue
            found[kind, name] = datetime.fromtimestamp(item.lstat().st_mtime).astimezone()
    return found


def look(now):
    """안 쓰는 것의 목록과 마지막 점검 시각."""
    if not (usage.HOME / "projects").is_dir():
        raise RuntimeError("세션 기록이 없습니다")
    have = installed()
    log = sorted(usage.events(now - timedelta(days=WINDOW), False), key=lambda e: e[0])
    uses = usage.uses_of(log, {n for k, n in have if k == "skill"} | {"skill-audit"}, look=False)
    used = {(u[3], u[4]) for u in uses}
    idle = [f"{k}:{n}" for (k, n), at in have.items() if (k, n) not in used and now - at >= timedelta(days=SETTLE)]
    audits = [u[0] for u in uses if u[4] == "skill-audit"]
    return idle, max(audits, default=None)


def decide(state, idle, audit, now):
    """보낼 글(없으면 None)과, 그 글이 도착한 뒤의 기록."""
    checked = max(filter(None, [datetime.fromisoformat(state["checked"]), audit]))
    fresh = set(idle) - set(state["told"])
    days = (now - checked).days
    parts = []
    if fresh:
        parts.append(f"{WINDOW}일 동안 안 쓴 스킬·에이전트가 새로 {len(fresh)}개")
    if days >= EVERY:
        parts.append(f"마지막 점검이나 알림 뒤 {days}일 지남")
    after = {"told": sorted(idle), "checked": (now if parts else checked).isoformat(), "failed": False}
    text = f"🧹 스킬 점검: {', '.join(parts)}. Claude에 \"스킬 점검해줘\"라고 하세요." if parts else None
    if state.get("failed"):
        text = text or "✅ 스킬 점검: 해결됨"
    return text, after


def save(state):
    # 도중에 꺼져도 앞의 기록이 남는다.
    part = STATE.with_suffix(".part")
    part.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    part.replace(STATE)


def run(pause=60):
    now = datetime.now().astimezone()
    state = json.loads(STATE.read_text(encoding="utf-8"))
    after, result = state, "알릴 것 없음"
    try:
        try:
            text, after = decide(state, *look(now), now)
        except Exception as e:
            result = f"실패: {type(e).__name__}: {e}"
            text = None if state.get("failed") else "⚠️ 스킬 점검: 실패"
            after = {**state, "failed": True}
        if text:
            send(WEBHOOK.read_text().strip(), text, pause=pause)
            result = result if after["failed"] else "알림 보냄"
    except Exception as e:
        # 보내지 못한 것은 다음 실행에서 다시 알린다.
        after, result = state, f"{result}; 알림 실패: {e}"
    save({**after, "ran": now.isoformat(), "result": result})
    print(result)
    return 1 if "실패" in result else 0


def launchctl(*args, check=True):
    r = subprocess.run(["launchctl", *args], capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f"launchctl {args[0]} 실패: {r.stderr.strip()}")


def copy_program():
    """launchd가 읽을 수 있게 시스템 디스크에 둔다."""
    for name in ("remind.py", "usage.py"):
        source = Path(__file__).resolve().parent / name
        if source != FOLDER / name:
            shutil.copyfile(source, FOLDER / name)


def python():
    """Homebrew 등의 Python은 업그레이드하면 사라질 수 있어 시스템 것을 먼저 쓴다. 개발 도구가 없으면 시스템 것은 설치 창만 띄운다."""
    has_tools = subprocess.run(["xcode-select", "-p"], capture_output=True).returncode == 0
    return "/usr/bin/python3" if has_tools and Path("/usr/bin/python3").exists() else sys.executable


def job():
    environment = {k: os.environ[k] for k in ("CLAUDE_CONFIG_DIR", "SKILL_AUDIT_DIR") if os.environ.get(k)}
    return {"Label": LABEL, "ProgramArguments": [python(), str(FOLDER / "remind.py"), "run"],
            "StartCalendarInterval": WHEN, "ProcessType": "Background", "EnvironmentVariables": environment}


def turn_on():
    if sys.stdin.isatty():
        sys.exit("웹훅 주소를 표준 입력으로 주세요: pbpaste | remind.py on")
    address = sys.stdin.read().strip()
    if not ADDRESS.fullmatch(address):
        sys.exit("Discord 웹훅 주소가 아닙니다. 다시 복사하세요.")
    now = datetime.now().astimezone()
    idle, audit = look(now)
    try:
        send(address, "🔔 스킬 점검: 시험 알림", tries=1)
    except RuntimeError as e:
        sys.exit(f"켜지 않았습니다. {e}")
    FOLDER.mkdir(parents=True, exist_ok=True)
    WEBHOOK.touch(mode=0o600)
    WEBHOOK.chmod(0o600)
    WEBHOOK.write_text(address)
    save({"told": sorted(idle), "checked": (audit or now).isoformat(), "failed": False})
    copy_program()
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    PLIST.write_bytes(plistlib.dumps(job()))
    domain = f"gui/{os.getuid()}"
    launchctl("bootout", f"{domain}/{LABEL}", check=False)
    launchctl("bootstrap", domain, str(PLIST))
    print("켰습니다. 매주 월요일 09:30에 확인하고, 볼 것이 있을 때만 알립니다.")


def main():
    action = sys.argv[1] if len(sys.argv) == 2 else ""
    if action not in ("on", "update", "status", "off", "run"):
        sys.exit(__doc__)
    if action in ("on", "update", "off") and sys.platform != "darwin":
        sys.exit("macOS에서만 쓸 수 있습니다.")
    if action == "on":
        return turn_on()
    if action == "off":
        launchctl("bootout", f"gui/{os.getuid()}/{LABEL}", check=False)
        for file in (PLIST, WEBHOOK, STATE, FOLDER / "remind.py", FOLDER / "usage.py"):
            if file.exists():
                file.unlink()
        return print("껐습니다. 웹훅은 Discord에서 지울 수 있습니다.")
    if not STATE.exists():
        print("꺼져 있습니다.")
        return 1 if action != "status" else 0
    if action == "update":
        copy_program()
        return print("프로그램을 바꿨습니다.")
    if action == "status":
        state = json.loads(STATE.read_text(encoding="utf-8"))
        ran = f"{datetime.fromisoformat(state['ran']):%Y-%m-%d %H:%M}, {state['result']}" if "ran" in state else "아직 없음"
        return print(f"{'켜져 있습니다' if PLIST.exists() else '작업이 등록되지 않았습니다'}. 마지막 실행: {ran}")
    return run()


if __name__ == "__main__":
    sys.exit(main())
