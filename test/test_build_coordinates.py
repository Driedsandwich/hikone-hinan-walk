#!/usr/bin/env python3
"""避難施設の座標が壊れた CSV を渡して、配布データの作り直しを確かめる。"""
import csv
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class BuildCoordinatesTest(unittest.TestCase):
    def test_不正な避難施設の座標があると配布データを上書きしない(self):
        samples = [
            ("hinanbasho_hikone.csv", "緯度", "NaN"),
            ("hinanjo_hikone.csv", "経度", "181"),
        ]
        for filename, column, value in samples:
            with self.subTest(filename=filename, column=column, value=value):
                with tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    (root / "tools").mkdir()
                    shutil.copy2(ROOT / "tools/build_data.py", root / "tools")
                    shutil.copytree(ROOT / "data", root / "data")
                    shutil.copytree(ROOT / "app", root / "app")

                    source = root / "data" / filename
                    with source.open(encoding="utf-8-sig", newline="") as file:
                        reader = csv.DictReader(file)
                        rows = list(reader)
                        columns = reader.fieldnames
                    rows[16][column] = value
                    with source.open("w", encoding="utf-8", newline="") as file:
                        writer = csv.DictWriter(file, fieldnames=columns)
                        writer.writeheader()
                        writer.writerows(rows)

                    result = subprocess.run(
                        [sys.executable, "-I", root / "tools/build_data.py"],
                        cwd=root, capture_output=True, text=True, timeout=10,
                    )
                    with self.subTest(確認="終了コード"):
                        self.assertNotEqual(
                            result.returncode, 0, f"不正な座標で作成に成功: {result.stdout}",
                        )
                    if result.returncode:
                        self.assertIn(filename, result.stderr)
                        self.assertIn(column, result.stderr)
                        self.assertIn("データ 17 件目", result.stderr)
                    for path in ("app/data.json", "app/index.html"):
                        with self.subTest(確認=path):
                            self.assertTrue(
                                (root / path).read_bytes() == (ROOT / path).read_bytes(),
                                f"{path} が変更された",
                            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
