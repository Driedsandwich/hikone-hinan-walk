#!/usr/bin/env python3
"""標準入力を閉じたときの MCP の返答を確かめる。"""
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


class McpStdioTest(unittest.TestCase):
    def test_標準入力を閉じても大きな返答を最後まで読める(self):
        requests = [
            {
                "jsonrpc": "2.0", "id": i, "method": "tools/call",
                "params": {"name": "far_spots", "arguments": {"min_minutes": 0, "limit": 500}},
            }
            for i in range(1, 9)
        ]
        with subprocess.Popen(
            ["node", ROOT / "mcp/server.mjs"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ) as server:
            server.stdin.write(b"".join(json.dumps(r).encode() + b"\n" for r in requests))
            server.stdin.close()
            server.stdin = None
            # クライアントが入力を閉じ、出力を読むのが遅れたときのパイプを再現する。
            try:
                server.wait(timeout=0.3)
            except subprocess.TimeoutExpired:
                pass
            stdout, stderr = server.communicate(timeout=10)

        self.assertEqual(server.returncode, 0, stderr)
        self.assertEqual(
            stdout.count(b"\n"), len(requests),
            f"{len(stdout)} バイト受信。返答が改行まで届いていません。",
        )
        responses = [json.loads(line) for line in stdout.splitlines()]
        self.assertEqual([r["id"] for r in responses], [r["id"] for r in requests])
        for response in responses:
            result = response["result"]
            self.assertFalse(result["isError"])
            data = result["structuredContent"]
            self.assertEqual(json.loads(result["content"][0]["text"]), data)
            self.assertEqual(len(data["spots"]), data["walkable_spots"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
