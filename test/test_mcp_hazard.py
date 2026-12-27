#!/usr/bin/env python3
"""MCP の災害指定と省略時の値を確かめる。"""
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


def call_tools(calls):
    requests = [
        {"jsonrpc": "2.0", "id": i, "method": "tools/call",
         "params": {"name": name, "arguments": args}}
        for i, (name, args) in enumerate(calls, 1)
    ]
    server = subprocess.run(
        ["node", ROOT / "mcp/server.mjs"], capture_output=True, text=True,
        input="\n".join(json.dumps(r, ensure_ascii=False) for r in requests) + "\n",
        check=True, timeout=10,
    )
    return {msg["id"]: msg["result"] for msg in map(json.loads, server.stdout.splitlines())}


class McpHazardTest(unittest.TestCase):
    def test_空や文字列でない災害指定を拒否する(self):
        tools = [
            ("nearest_shelter", {"lat": 35.2770307, "lon": 136.2521014}),
            ("far_spots", {}),
            ("spot_info", {"name": "彦根城"}),
        ]
        hazards = [None, "", ["地震"]]
        results = call_tools((name, {**args, "hazard": hazard})
                             for name, args in tools for hazard in hazards)
        for i, (name, hazard) in enumerate(
            ((name, hazard) for name, _ in tools for hazard in hazards), 1,
        ):
            with self.subTest(tool=name, hazard=hazard):
                result = results[i]
                self.assertTrue(result["isError"], result.get("structuredContent", {}).get("query"))
                self.assertIn("hazard", result["content"][0]["text"])

    def test_災害を省略すると洪水で地震の別名も使える(self):
        args = {"lat": 35.2770307, "lon": 136.2521014}
        results = call_tools([
            ("nearest_shelter", args),
            ("nearest_shelter", {**args, "hazard": " earthquake "}),
        ])
        self.assertEqual(results[1]["structuredContent"]["query"]["hazard"], "洪水")
        self.assertEqual(results[2]["structuredContent"]["query"]["hazard"], "地震")


if __name__ == "__main__":
    unittest.main(verbosity=2)
