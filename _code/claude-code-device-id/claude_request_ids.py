"""Compare identifier fields in Claude Code requests sent to a loopback receiver.

Run: python3 research/scripts/claude_request_ids.py --output result.json
Uses fresh temporary profiles and two dummy API keys. Writes comparisons only.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cli", default="claude")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cli = shutil.which(args.cli)
    samples = []

    class Receiver(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path.split("?")[0] == "/v1/messages":
                samples.append(body.get("metadata", {}).get("user_id"))
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"type":"error","error":{"type":"invalid_request_error","message":"End of local test"}}')

    with HTTPServer(("127.0.0.1", 0), Receiver) as server, tempfile.TemporaryDirectory() as temp:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        rows = []
        config_checks = []
        for profile, api_key in [("a", "dummy-local-key-1"), ("a", "dummy-local-key-2"), ("b", "dummy-local-key-1")]:
            home = Path(temp, profile)
            home.mkdir(exist_ok=True)
            env = dict(PATH=os.environ["PATH"], HOME=str(home), CLAUDE_CONFIG_DIR=str(home / ".claude"),
                       ANTHROPIC_API_KEY=api_key, CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
                       ANTHROPIC_BASE_URL=f"http://127.0.0.1:{server.server_port}")
            samples.clear()
            subprocess.run([cli, "-p", "Reply OK", "--model", "sonnet", "--tools", ""], env=env,
                           cwd=home, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
            if not samples:
                raise RuntimeError("No model request received")
            rows.append(json.loads(samples[0]) if isinstance(samples[0], str) else samples[0] or {})
            device = rows[-1].get("device_id")
            matches = []
            for path in [home / ".claude.json", home / ".claude" / ".claude.json"]:
                if path.is_file() and device and json.loads(path.read_text()).get("userID") == device:
                    matches.append(str(path.relative_to(home)))
            config_checks.append({"matching_config_files": matches,
                                  "device_is_64_hex_digits": bool(re.fullmatch(r"[a-f0-9]{64}", device or ""))})
        server.shutdown()
    fields = sorted(set.union(*(set(row) for row in rows)))
    result = {"version": subprocess.check_output([cli, "--version"], text=True).strip(),
              "config_checks": config_checks,
              "metadata.user_id": {key: {"nonempty": [bool(row.get(key)) for row in rows],
                                        "same_profile_different_key_equal": rows[0].get(key) == rows[1].get(key),
                                        "fresh_profile_same_key_equal": rows[0].get(key) == rows[2].get(key)}
                                   for key in fields}}
    args.output.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
