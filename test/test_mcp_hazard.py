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

    def test_多景島の座標には船の注意を返す(self):
        point = {"lat": 35.2965568, "lon": 136.1778666, "hazard": "内水"}
        results = call_tools([
            ("nearest_shelter", point),
            ("nearest_shelter", {**point, "lon": 136.1801}),
            ("nearest_shelter", {"lat": 35.5, "lon": 136.2}),
        ])
        island, outside, remote = (results[i]["structuredContent"] for i in range(1, 4))
        self.assertIn("船", island.get("warning", ""))
        self.assertNotIn("warning", outside)
        self.assertIn("10km", remote["warning"])

    def test_遠い順の上限10で同じ分なら距離の長い地点を採る(self):
        result = call_tools([("far_spots", {"limit": 10})])[1]["structuredContent"]
        self.assertEqual(len(result["spots"]), 10)
        self.assertEqual(result["spots"][-1]["name"], "日吉神社")
        self.assertNotIn("山田神社", [spot["name"] for spot in result["spots"]])

    def test_返答に出る土砂の正式名をすべての道具で使える(self):
        tools = [
            ("nearest_shelter", {"lat": 35.2770307, "lon": 136.2521014}),
            ("far_spots", {"limit": 1}),
            ("spot_info", {"name": "彦根城"}),
        ]
        first = call_tools([("spot_info", {"name": "彦根城", "hazard": "土砂"})])
        label = first[1]["structuredContent"]["query"]["hazard"]
        self.assertEqual(label, "土砂（崖崩れ、土石流及び地滑り）")
        formal = call_tools((name, {**args, "hazard": label}) for name, args in tools)
        short = call_tools((name, {**args, "hazard": "土砂"}) for name, args in tools)
        listing = subprocess.run(
            ["node", ROOT / "mcp/server.mjs"], capture_output=True, text=True,
            input='{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n', check=True, timeout=10,
        )
        self.assertEqual(formal, short)
        for tool in json.loads(listing.stdout)["result"]["tools"]:
            with self.subTest(tool=tool["name"]):
                self.assertIn(label, tool["inputSchema"]["properties"]["hazard"]["enum"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
