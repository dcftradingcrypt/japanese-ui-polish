#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compare two inspect-page.js reports without changing any files.

Usage: python compare-snapshots.py before.json after.json [--protect words.json] [--json]
words.json is an array of literal strings to retain, as they appear in snapshot.text.
Exit 0 means a comparison was produced, not that the UI or its interactions passed.
Exit 2 means invalid input or snapshots from different routes/viewports/schemas.
CLI output and errors are UTF-8, including when redirected on Windows.
"""

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys


INPUT_SCHEMA = "japanese-ui-polish/1"
OUTPUT_SCHEMA = "japanese-ui-polish-comparison/1"
LIMITS = [
    "比較するのは保存された表示テキスト・リンク先・フォーム構造だけです。",
    "保護文字列の存在を確認しますが、登場回数・配置・文脈の意味までは確認しません。",
    "リンク先の集合を比較します。各ボタンが正しいリンク先を持つかは個別に確認してください。",
    "フォーム構造が同じでも、送信時の処理が同じとは限りません。",
    "クリック処理、送信処理、通信、ログイン、決済が動くかは判定しません。",
    "差分は確認候補です。文言や構成の変更が不具合かどうかは、要件と実画面で判断してください。",
    "差分がなくても、画面全体や操作が正常であることを保証しません。",
]
NUMBER = r"[0-9０-９]+(?:[,，][0-9０-９]+)*(?:[.．][0-9０-９]+)?"
NUMERIC_TEXT = re.compile(rf"(?:[¥￥]\s*{NUMBER}|{NUMBER}\s*(?:万円|千円|円|[%％]))")


def read_json(path):
    def invalid_constant(value):
        raise ValueError(f"JSONでは使えない値です: {value}")

    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"), parse_constant=invalid_constant)
    except (OSError, UnicodeError, ValueError) as exc:
        raise ValueError(f"{path}: {exc}") from exc


def require(value, kind, name):
    if not isinstance(value, kind):
        raise ValueError(f"{name} は {kind.__name__} である必要があります")
    return value


def validate_report(report, name):
    require(report, dict, name)
    # Unknown versions are handled as non-comparable, not interpreted as this schema.
    if report.get("schema") != INPUT_SCHEMA:
        return
    page = require(report.get("page"), dict, f"{name}.page")
    require(page.get("path"), str, f"{name}.page.path")
    viewport = require(page.get("viewport"), dict, f"{name}.page.viewport")
    for dimension in ("width", "height"):
        size = viewport.get(dimension)
        if isinstance(size, bool) or not isinstance(size, (int, float)) or not math.isfinite(size) or size <= 0:
            raise ValueError(f"{name}.page.viewport.{dimension} は正の有限数である必要があります")
    coverage = require(report.get("coverage"), dict, f"{name}.coverage")
    if "truncated" in coverage:
        require(coverage["truncated"], bool, f"{name}.coverage.truncated")
    if "limitations" in coverage:
        require(coverage["limitations"], list, f"{name}.coverage.limitations")
        for limitation in coverage["limitations"]:
            require(limitation, str, f"{name}.coverage.limitations[]")
    snapshot = require(report.get("snapshot"), dict, f"{name}.snapshot")
    require(snapshot.get("text"), str, f"{name}.snapshot.text")
    for index, link in enumerate(require(snapshot.get("links"), list, f"{name}.snapshot.links")):
        prefix = f"{name}.snapshot.links[{index}]"
        require(link, dict, prefix)
        require(link.get("href"), str, f"{prefix}.href")
    for index, form in enumerate(require(snapshot.get("forms"), list, f"{name}.snapshot.forms")):
        prefix = f"{name}.snapshot.forms[{index}]"
        require(form, dict, prefix)
        require(form.get("action"), str, f"{prefix}.action")
        require(form.get("method"), str, f"{prefix}.method")
        for control in require(form.get("controls"), list, f"{prefix}.controls"):
            require(control, dict, f"{prefix}.controls[]")
            for key in ("name", "type"):
                require(control.get(key), str, f"{prefix}.controls[].{key}")
            for key in ("required", "disabled"):
                require(control.get(key), bool, f"{prefix}.controls[].{key}")


def protected_strings(value):
    require(value, list, "保護する文字列")
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError("保護する文字列は、空でない文字列のJSON配列で指定してください")
    return list(dict.fromkeys(value))


def form_signature(form):
    controls = tuple(sorted(
        (control["name"], control["type"], control["required"], control["disabled"])
        for control in form["controls"]
    ))
    return form["action"], form["method"].lower(), controls


def form_differences(counter):
    return [
        {
            "action": signature[0],
            "method": signature[1],
            "controls": [dict(zip(("name", "type", "required", "disabled"), control))
                         for control in signature[2]],
            "count": count,
        }
        for signature, count in sorted(counter.items())
    ]


def coverage_notes(before, after):
    partial = False
    notes = []
    for side, report in (("before", before), ("after", after)):
        if report.get("schema") != INPUT_SCHEMA:
            continue
        coverage = report.get("coverage", {})
        if not isinstance(coverage, dict):
            continue
        if "truncated" not in coverage:
            partial = True
            notes.append({"side": side, "reason": "収集の打ち切り有無が記録されていません。"})
        if coverage.get("truncated") is True or coverage.get("partial") is True:
            partial = True
            notes.append({"side": side, "reason": "収集が途中で切れているため、比較範囲は一部です。"})
        fonts_status = coverage.get("fontStatus")
        if fonts_status is not None and fonts_status != "loaded":
            partial = True
            notes.append({"side": side, "reason": "フォントの読み込み完了を確認できていません。"})
        document_state = coverage.get("documentState")
        if document_state is not None and document_state != "complete":
            partial = True
            notes.append({"side": side, "reason": "ページの読み込み完了を確認できていません。"})
        for limitation in coverage.get("limitations", []):
            notes.append({"side": side, "reason": limitation})
    return {"partial": partial, "notes": notes}


def compare(before, after, protected=None):
    protected = protected_strings(protected if protected is not None else [])
    validate_report(before, "before")
    validate_report(after, "after")
    reasons = []
    for side, report in (("before", before), ("after", after)):
        if report.get("schema") != INPUT_SCHEMA:
            reasons.append(f"{side}: 対応するschemaは {INPUT_SCHEMA} です。")
    if not reasons:
        if before["page"]["path"] != after["page"]["path"]:
            reasons.append("比較するページのpathが異なります。")
        if any(before["page"]["viewport"][key] != after["page"]["viewport"][key]
               for key in ("width", "height")):
            reasons.append("比較する画面幅・高さが異なります。同じ表示条件で取り直してください。")
    result = {
        "schema": OUTPUT_SCHEMA,
        "comparable": not reasons,
        "comparison_blockers": reasons,
        "coverage": coverage_notes(before, after),
        "protected_text": {"status": "not-checked", "requested": len(protected),
                           "retained": [], "missing": [], "baseline_missing": []},
        "review": {"link_targets_removed": [], "link_targets_added": [],
                   "forms_removed": [], "forms_added": [],
                   "numeric_text_removed": [], "numeric_text_added": []},
        "limits": LIMITS,
    }
    if reasons:
        result["summary"] = "比較できません。表示条件またはデータ形式をそろえて再取得してください。"
        return result

    old = before["snapshot"]
    new = after["snapshot"]
    protected_result = result["protected_text"]
    protected_result["status"] = "checked" if protected else "not-requested"
    for text in protected:
        if text not in old["text"]:
            protected_result["baseline_missing"].append(text)
        elif text not in new["text"]:
            protected_result["missing"].append(text)
        else:
            protected_result["retained"].append(text)

    old_links = {link["href"] for link in old["links"]}
    new_links = {link["href"] for link in new["links"]}
    old_forms = Counter(form_signature(form) for form in old["forms"])
    new_forms = Counter(form_signature(form) for form in new["forms"])
    old_numbers = set(NUMERIC_TEXT.findall(old["text"]))
    new_numbers = set(NUMERIC_TEXT.findall(new["text"]))
    result["review"] = {
        "link_targets_removed": sorted(old_links - new_links),
        "link_targets_added": sorted(new_links - old_links),
        "forms_removed": form_differences(old_forms - new_forms),
        "forms_added": form_differences(new_forms - old_forms),
        "numeric_text_removed": sorted(old_numbers - new_numbers),
        "numeric_text_added": sorted(new_numbers - old_numbers),
    }
    changed = any(result["review"].values()) or bool(protected_result["missing"])
    if changed:
        result["summary"] = "確認する差分があります。意図した変更か、要件と画面で確認してください。"
    else:
        result["summary"] = "比較したスナップショット項目では差分が見つかりませんでした。操作の正常性は未確認です。"
    if protected_result["baseline_missing"]:
        result["summary"] += " 修正前にも見つからない保護文字列があり、その保存は確認できません。"
    if result["coverage"]["partial"]:
        result["summary"] += " 収集範囲に不足があるため、結果は部分的です。"
    return result


def format_text(result):
    lines = [result["summary"]]
    for reason in result["comparison_blockers"]:
        lines.append(f"  比較できない理由: {reason}")
    if result["comparable"]:
        protected = result["protected_text"]
        lines.append(f"保護文字列: 指定 {protected['requested']} / 残存 {len(protected['retained'])}"
                     f" / 修正後に見当たらない {len(protected['missing'])}"
                     f" / 修正前から未確認 {len(protected['baseline_missing'])}")
        for text in protected["missing"]:
            lines.append(f"  修正後に見当たらない: {text}")
        for text in protected["baseline_missing"]:
            lines.append(f"  修正前から未確認: {text}")
        labels = {
            "link_targets_removed": "なくなったリンク先", "link_targets_added": "加わったリンク先",
            "forms_removed": "なくなった/変わったフォーム構造", "forms_added": "加わった/変わったフォーム構造",
            "numeric_text_removed": "見当たらなくなった金額・割合の表記", "numeric_text_added": "加わった金額・割合の表記",
        }
        for key, label in labels.items():
            for item in result["review"][key]:
                display = json.dumps(item, ensure_ascii=False) if isinstance(item, dict) else repr(item)
                lines.append(f"  要確認・{label}: {display}")
    for note in result["coverage"]["notes"]:
        lines.append(f"  確認範囲 ({note['side']}): {note['reason']}")
    lines.extend(f"  限界: {text}" for text in result["limits"])
    return "\n".join(lines)


def main():
    # Keep redirected JSON and Japanese diagnostics independent of the OS code page.
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("before", help="修正前のinspect-page.js出力JSON")
    parser.add_argument("after", help="同じページ・同じ画面幅/高さで取得した修正後JSON")
    parser.add_argument("--protect", help="残す文字列のJSON配列。snapshot.textにある表記をそのまま指定")
    parser.add_argument("--json", action="store_true", help="機械で読みやすいJSONを標準出力へ表示")
    args = parser.parse_args()
    try:
        protected = read_json(args.protect) if args.protect else []
        result = compare(read_json(args.before), read_json(args.after), protected)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else format_text(result))
    return 0 if result["comparable"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
