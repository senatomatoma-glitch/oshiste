#!/usr/bin/env python3
"""push 직전 커밋(HEAD)의 변경 파일을 가볍게 재검증한다 — rebase 후 재검증용(표준 라이브러리만).

- 변경된 *.json: JSON 파싱이 되는가(깨진 JSON 을 main 에 올리지 않는다)
- 변경된 *.xml: XML 파싱이 되는가(sitemap.xml 등)
- 변경된 텍스트 파일: 충돌 마커(<<<<<<< / >>>>>>>)가 남아 있지 않은가

성공: `CI_VERIFY_OK commit=<short> files=<n> json=<m> xml=<k>` 한 줄, exit 0
실패: `CI_VERIFY_FAILED commit=<short> file=<path> reason=<...>` 한 줄, exit 1
"""
from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXT_EXTS = (".py", ".js", ".cjs", ".css", ".html", ".md", ".yml", ".yaml", ".sh", ".txt", ".csv", ".json", ".xml")


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout


def changed_files() -> list[str]:
    out = git("show", "--pretty=format:", "--name-only", "HEAD")
    seen: list[str] = []
    for line in out.splitlines():
        rel = line.strip()
        if rel and rel not in seen:
            seen.append(rel)
    return seen


def fail(short: str, rel: str, reason: str) -> int:
    print(f"CI_VERIFY_FAILED commit={short} file={rel} reason={reason}")
    return 1


def main() -> int:
    short = git("rev-parse", "--short", "HEAD").strip()
    files = changed_files()
    n_json = n_xml = 0
    for rel in files:
        path = ROOT / rel
        if not path.is_file():
            continue
        if rel.endswith(".json"):
            n_json += 1
            try:
                with path.open(encoding="utf-8") as fh:
                    json.load(fh)
            except Exception as exc:  # noqa: BLE001 - 어떤 파싱 오류든 한 줄로 보고
                return fail(short, rel, f"invalid JSON: {exc}")
        elif rel.endswith(".xml"):
            n_xml += 1
            try:
                ET.parse(path)
            except Exception as exc:  # noqa: BLE001
                return fail(short, rel, f"invalid XML: {exc}")
        if rel.endswith(TEXT_EXTS):
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            for marker in ("<<<<<<< ", ">>>>>>> "):
                if any(line.startswith(marker) for line in text.splitlines()):
                    return fail(short, rel, f"conflict marker {marker.strip()}")
    print(f"CI_VERIFY_OK commit={short} files={len(files)} json={n_json} xml={n_xml}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
