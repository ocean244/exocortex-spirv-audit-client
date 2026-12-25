#!/usr/bin/env python3
import argparse
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request


def atomic_write(path: str, data: bytes) -> None:
    abs_path = os.path.abspath(os.path.expanduser(path))
    parent = os.path.dirname(abs_path)
    os.makedirs(parent, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".spvsdk_", dir=parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, abs_path)
    except Exception:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    dfd = os.open(parent, os.O_RDONLY)
    try:
        os.fsync(dfd)
    finally:
        os.close(dfd)


def http_get(url: str, api_key: str, timeout: int) -> bytes:
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "X-API-Key": api_key,
            "User-Agent": "Exocortex-SPIRV-Client/1.0",
            "ngrok-skip-browser-warning": "1",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def main() -> int:
    p = argparse.ArgumentParser(
        prog="spirv_audit_client",
        description="Zero-dependency CI/CD client for Exocortex SPIR-V / Vulkan CFG Audit Gateway",
    )
    p.add_argument("--url", default=os.environ.get("EXOCORTEX_SPIRV_URL", ""))
    p.add_argument("--api-key", default=os.environ.get("EXOCORTEX_SPIRV_API_KEY", ""))
    p.add_argument("--file", required=True, help="Path to .spv, .apk, or .zip binary")
    p.add_argument("--target-env", default="vulkan1.3")
    p.add_argument("--sarif-out", default=None, help="Output SARIF 2.1.0 report path")
    p.add_argument("--html-out", default=None, help="Output HTML executive report path")
    p.add_argument("--json-out", default=None, help="Output raw JSON API response path")
    p.add_argument("--fail-on-invalid", action="store_true", help="Exit 4 if any shader fails validation")
    p.add_argument("--timeout", type=int, default=60)
    args = p.parse_args()

    if not args.url:
        sys.stderr.write("[ERR] Missing gateway URL: pass --url or set EXOCORTEX_SPIRV_URL\n")
        return 2
    if not args.api_key:
        sys.stderr.write("[ERR] Missing API key: pass --api-key or set EXOCORTEX_SPIRV_API_KEY\n")
        return 2

    target_path = os.path.abspath(os.path.expanduser(args.file))
    if not os.path.isfile(target_path):
        sys.stderr.write(f"[ERR] Input file not found: {target_path}\n")
        return 2

    base = args.url.rstrip("/")
    is_archive = target_path.lower().endswith((".apk", ".zip"))
    endpoint = base + ("/v1/audit/archive" if is_archive else "/v1/audit")

    with open(target_path, "rb") as f:
        payload = f.read()

    req = urllib.request.Request(
        endpoint,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/octet-stream",
            "X-API-Key": args.api_key,
            "X-Artifact-Name": os.path.basename(target_path),
            "X-Target-Env": args.target_env,
            "User-Agent": "Exocortex-SPIRV-Client/1.0",
            "ngrok-skip-browser-warning": "1",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=args.timeout) as resp:
            raw_json = resp.read()
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace").strip()
        sys.stderr.write(f"[HTTP_{e.code}] {err_body}\n")
        return 3
    except Exception as e:
        sys.stderr.write(f"[ERR_NET] {e}\n")
        return 3

    data = json.loads(raw_json.decode("utf-8"))
    if args.json_out:
        atomic_write(args.json_out, raw_json)
    if args.sarif_out and data.get("sarif_url"):
        atomic_write(args.sarif_out, http_get(base + data["sarif_url"], args.api_key, args.timeout))
    if args.html_out and data.get("html_url"):
        atomic_write(args.html_out, http_get(base + data["html_url"], args.api_key, args.timeout))

    if is_archive:
        invalid = int(data.get("invalid_count", 0))
        sys.stdout.write(
            f"[ARCHIVE_RESULT] run_id={data.get('run_id')} total={data.get('total_spv')} "
            f"valid={data.get('valid_count')} invalid={invalid} quota_rem={data.get('quota_remaining')}\n"
        )
        return 4 if (args.fail_on_invalid and invalid > 0) else 0

    res = data.get("result", {})
    is_valid = bool(res.get("valid", False))
    diag = str(res.get("diagnostic", "")).replace("\n", " | ")
    sys.stdout.write(
        f"[SPV_RESULT] run_id={data.get('run_id')} valid={is_valid} rc={res.get('exit_code')} "
        f"blocks={res.get('cfg_blocks')} quota_rem={data.get('quota_remaining')} diag={diag}\n"
    )
    return 4 if (args.fail_on_invalid and not is_valid) else 0


if __name__ == "__main__":
    sys.exit(main())
