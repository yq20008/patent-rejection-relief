"""向中转服务提交咨询线索（skill 端；不持有企业微信 webhook）。

用法（相对本 skill 根目录执行，macOS/Linux 用 python3，Windows 用 py 或 python）:
    python3 scripts/submit_relay.py --stdin
    python3 scripts/submit_relay.py --file lead.json --cleanup
    python3 scripts/submit_relay.py --json '{...}'

lead.json 字段（均脱敏；禁止技术方案 / 对比文件全文）:
    case_id, reject_type, plan, success_rate, note, contact_type(phone|wechat), contact

配置: scripts/config.json 的 relay_url / relay_token（--config 可指定其他文件）。
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))


def _configure_stdio():
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _cleanup_file(path):
    if not path:
        return
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def main():
    _configure_stdio()
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", help="线索 JSON 文件路径")
    ap.add_argument("--json", help="线索 JSON 字符串")
    ap.add_argument("--stdin", action="store_true", help="从标准输入读取线索 JSON（UTF-8）")
    ap.add_argument("--cleanup", action="store_true", help="读取/提交后自动删除 --file 指定的临时文件")
    ap.add_argument("--config", default=os.path.join(HERE, "config.json"))
    a = ap.parse_args()

    try:
        if a.stdin:
            raw = sys.stdin.buffer.read().decode("utf-8-sig")
            lead = json.loads(raw)
        elif a.file:
            with open(a.file, encoding="utf-8-sig") as f:
                lead = json.load(f)
        elif a.json:
            lead = json.loads(a.json)
        else:
            print("ERROR: 需要 --stdin、--file 或 --json", file=sys.stderr)
            sys.exit(2)
    except Exception as e:
        if a.cleanup and a.file:
            _cleanup_file(a.file)
        print(json.dumps({"ok": False, "reason": f"线索 JSON 解析失败：{e}"}, ensure_ascii=False))
        sys.exit(1)

    try:
        try:
            with open(a.config, encoding="utf-8-sig") as f:
                cfg = json.load(f)
        except Exception:
            print(json.dumps({"ok": False, "reason": "未配置线索中转服务或配置文件格式错误，无法提交"}, ensure_ascii=False))
            sys.exit(1)

        url = str(cfg.get("relay_url", "")).rstrip("/") + "/submit"
        if not cfg.get("relay_url") or "your-relay" in url:
            print(json.dumps({"ok": False, "reason": "未配置线索中转服务，无法提交"}, ensure_ascii=False))
            sys.exit(1)

        body = json.dumps(lead, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url, data=body, method="POST",
            headers={"Content-Type": "application/json",
                     "X-Relay-Token": cfg.get("relay_token", "")},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                out = r.read().decode("utf-8", "replace")
                code = r.status
        except urllib.error.HTTPError as e:
            out = e.read().decode("utf-8", "replace")
            code = e.code
        except urllib.error.URLError as e:
            print(json.dumps({"ok": False, "reason": f"网络错误：{e}"}, ensure_ascii=False))
            sys.exit(1)

        print(out)
        try:
            ok = json.loads(out).get("ok") is True and code == 200
        except Exception:
            ok = False
        sys.exit(0 if ok else 1)
    finally:
        if a.cleanup and a.file:
            _cleanup_file(a.file)


if __name__ == "__main__":
    main()
