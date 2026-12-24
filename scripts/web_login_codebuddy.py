#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One-command browser login for WorkBuddy's bundled CodeBuddy CLI (lite-wb).

Why this script exists:
    WorkBuddy's bundled CLI ships only dist/codebuddy-lite-wb.mjs (headless core with the
    interactive TUI stripped out). Running `node bin/codebuddy` in a clean terminal fails
    with "Cannot find module '../dist/codebuddy'", and even with FORCE_LITE_WB_BUNDLE=1 it
    has no interactive /login screen.

What it does (same OAuth external-link flow as the CLI's own login provider):
    1. Reads endpoint / prefixPath / platform / auth id from the CLI's own product.json.
    2. POST <endpoint>/v2<prefixPath>/auth/state?platform=...  -> gets authUrl + state.
    3. Opens authUrl in your default browser (or prints it with --no-browser).
    4. Polls GET /v2<prefixPath>/auth/token?state=... until token is issued, then fetches
       GET /v2<prefixPath>/account with the bearer token.
    5. Writes {auth, account, accounts, allAccounts} to the CLI's OWN credential file
       (<sharedDataPath>/auth/<authId>.info, plain string fields — the CLI's codec decodes
       plain strings and migrates them to encrypted form on next read).
    It never touches WorkBuddy desktop's own ~/.workbuddy/auth directory.

Usage:
    python scripts/web_login_codebuddy.py [--timeout 300] [--no-browser] [--cli <bin/codebuddy path>]
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

TOKEN_PENDING = 11217
ACCOUNT_PENDING = 12151


def find_cli_and_product(explicit=None):
    from tutor_bridge import find_bundled_codebuddy
    bin_path = None
    if explicit:
        bin_path = Path(explicit).resolve()
    else:
        argv = find_bundled_codebuddy()
        if argv and len(argv) >= 2:
            bin_path = Path(argv[1]).resolve()
    if not bin_path or not bin_path.is_file():
        raise RuntimeError("找不到 WorkBuddy 内置 CodeBuddy CLI（可用 --cli 指定 bin/codebuddy 路径）")
    pj_path = bin_path.parent.parent / "product.json"
    if not pj_path.is_file():
        raise RuntimeError("找不到 CLI 的 product.json：%s" % pj_path)
    pj = json.loads(pj_path.read_text(encoding="utf-8"))
    return bin_path, pj


def auth_file_path(auth_id):
    override = (os.environ.get("CODEBUDDY_AUTH_FILE_PATH") or "").strip().strip('"')
    if override and os.path.isabs(override):
        return Path(override)
    home = Path.home()
    if sys.platform == "win32":
        base = home / "AppData" / "Local" / "CodeBuddyExtension"
    elif sys.platform == "darwin":
        base = home / "Library" / "Application Support" / "CodeBuddyExtension"
    else:
        base = home / ".local" / "share" / "CodeBuddyExtension"
    return base / "Data" / "Public" / "auth" / (auth_id + ".info")


def http_json(method, url, headers=None, body=None, timeout=20):
    hdrs = {"Accept": "application/json", "User-Agent": "exam-cram-tutor-login/1.0"}
    if headers:
        hdrs.update(headers)
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        hdrs["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="replace")
        try:
            return e.code, json.loads(raw) if raw.strip() else {}
        except Exception:
            return e.code, {"raw": raw[:300]}


def extract_err_code(obj):
    if not isinstance(obj, dict):
        return None
    c = obj.get("code")
    return c if isinstance(c, int) else None


def main():
    # Force UTF-8 console output on non-UTF-8 locales (e.g. English Windows cp1252).
    for _s in (getattr(sys, "stdout", None), getattr(sys, "stderr", None)):
        if _s is not None and hasattr(_s, "reconfigure"):
            try:
                _s.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    ap = argparse.ArgumentParser(description="Browser login helper for bundled CodeBuddy CLI (no TUI needed).")
    ap.add_argument("--timeout", type=int, default=300, help="seconds to wait for browser authorization (default 300)")
    ap.add_argument("--no-browser", action="store_true", help="print the login URL instead of opening a browser")
    ap.add_argument("--cli", default=None, help="path to bundled bin/codebuddy (default: auto-locate WorkBuddy CLI)")
    ap.add_argument("--out", default=None, help="custom credential file path (also export it as CODEBUDDY_AUTH_FILE_PATH when spawning the CLI)")
    args = ap.parse_args()

    try:
        _, pj = find_cli_and_product(args.cli)
    except Exception as e:
        print("登录准备失败：" + str(e), flush=True)
        sys.exit(2)

    auth_cfg = pj.get("authentication") or {}
    attrs = auth_cfg.get("attributes") or {}
    endpoint = (auth_cfg.get("endpoint") or pj.get("endpoint") or "https://www.workbuddy.cn").rstrip("/")
    prefix = attrs.get("prefixPath") or "/plugin"
    platform = attrs.get("platform") or "workbuddy"
    auth_id = auth_cfg.get("id") or "workbuddy-desktop"
    domain = urllib.parse.urlparse(endpoint).netloc or "www.workbuddy.cn"

    public_headers = {
        "X-No-Authorization": "true",
        "X-No-User-Id": "true",
        "X-No-Enterprise-Id": "true",
        "X-No-Department-Info": "true",
        "X-No-Tenant-Id": "true",
        "X-Domain": domain,
    }

    state_url = "%s/v2%s/auth/state?platform=%s" % (endpoint, prefix, urllib.parse.quote(platform))
    st_code, st_body = http_json("POST", state_url, headers=public_headers, body={})
    st_data = st_body.get("data") if isinstance(st_body, dict) else None
    if not isinstance(st_data, dict) or not st_data.get("state") or not st_data.get("authUrl"):
        print("获取登录链接失败（HTTP %s）：%s" % (st_code, json.dumps(st_body, ensure_ascii=False)[:300]), flush=True)
        sys.exit(1)

    state = st_data["state"]
    auth_url = urllib.parse.urljoin(endpoint, st_data["authUrl"])

    print("请在你的浏览器里完成登录 / 授权（只需点一次确认）：", flush=True)
    print(auth_url, flush=True)
    if not args.no_browser:
        try:
            webbrowser.open(auth_url, new=2)
        except Exception:
            pass

    token_url = "%s/v2%s/auth/token?state=%s" % (endpoint, prefix, urllib.parse.quote(str(state)))
    deadline = time.time() + args.timeout
    auth = None
    last_err = ""
    while time.time() < deadline:
        time.sleep(1.0)
        try:
            code, body = http_json("GET", token_url, headers=public_headers, timeout=15)
        except Exception as e:
            last_err = str(e)
            continue
        data = body.get("data") if isinstance(body, dict) else None
        if isinstance(data, dict) and isinstance(data.get("accessToken"), str) and data["accessToken"].strip():
            auth = dict(data)
            break
        bc = extract_err_code(body)
        if bc is not None and bc not in (0, 200, TOKEN_PENDING):
            # Token poll endpoint may return HTTP 400 with code=11217 while pending; only bail on explicit non-pending failure
            msg = body.get("msg") or body.get("message") or ""
            last_err = "code=%s %s" % (bc, str(msg)[:120])
            if code in (401, 403) and bc != TOKEN_PENDING:
                # Some gateways use generic 401 while not yet logged in; keep polling briefly until deadline
                continue
            continue
        last_err = last_err or ("waiting (HTTP %s, code=%s)" % (code, bc))

    if not auth:
        print("等待浏览器授权超时（%d 秒）。%s 请重新运行本命令再试。" % (args.timeout, last_err), flush=True)
        sys.exit(1)

    now_ms = int(time.time() * 1000)
    auth["lastRefreshTime"] = now_ms
    if auth.get("expiresIn") and not auth.get("expiresAt"):
        auth["expiresAt"] = now_ms + int(auth["expiresIn"]) * 1000
    if auth.get("refreshExpiresIn") and not auth.get("refreshExpiresAt"):
        auth["refreshExpiresAt"] = now_ms + int(auth["refreshExpiresIn"]) * 1000

    # Fetch current account (with pending retry)
    acct_url = "%s/v2%s/account" % (endpoint, prefix)
    acct_headers = dict(public_headers, Authorization="Bearer " + auth["accessToken"])
    account = None
    for _ in range(20):
        try:
            acode, abody = http_json("GET", acct_url, headers=acct_headers, timeout=15)
            adata = abody.get("data") if isinstance(abody, dict) else None
            if isinstance(adata, dict) and adata.get("uid"):
                account = adata
                break
            bc = extract_err_code(abody)
            if bc not in (ACCOUNT_PENDING, None, 0, 200):
                time.sleep(1.0)
                continue
        except Exception:
            pass
        time.sleep(1.0)

    if not account:
        print("已拿到令牌但获取账号信息超时，请重新运行本命令再试。", flush=True)
        sys.exit(1)

    payload = {
        "auth": auth,
        "account": account,
        "accounts": st_data.get("accounts") if isinstance(st_data.get("accounts"), list) and st_data.get("accounts") else [account],
        "allAccounts": st_data.get("allAccounts") if isinstance(st_data.get("allAccounts"), list) and st_data.get("allAccounts") else [account],
    }

    save_path = Path(args.out).resolve() if args.out else auth_file_path(auth_id)
    tmp = save_path.with_name(save_path.name + ".tmp")
    try:
        save_path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except PermissionError as e:
        print("写入 CLI 凭据文件被当前环境的安全沙箱拦截：%s" % e, flush=True)
        print("如果你是在 WorkBuddy 的 agent 会话里运行本脚本，请改为在你电脑自己的 cmd 黑窗口（Win+R 输入 cmd 回车）里运行：", flush=True)
        import subprocess
        print(subprocess.list2cmdline([sys.executable, str(Path(__file__).resolve())]), flush=True)
        sys.exit(3)
    try:
        os.chmod(str(tmp), 0o600)
    except Exception:
        pass
    os.replace(str(tmp), str(save_path))
    # Clear stale logout marker if present
    marker = Path(str(save_path) + ".logged-out")
    if marker.exists():
        try:
            marker.unlink()
        except Exception:
            pass

    nick = account.get("nickname") if isinstance(account.get("nickname"), str) else ""
    print("登录成功！凭据已写入：%s" % save_path, flush=True)
    print("账号：%s（uid %s）" % (nick or "-", account.get("uid") or "-"), flush=True)
    print("现在可以回到教程页面，点「我已完成登录，重试更新」或「更新教材」。", flush=True)


if __name__ == "__main__":
    main()
