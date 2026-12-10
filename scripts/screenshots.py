#!/usr/bin/env python3
"""Gera os prints de terminal do README a partir do modo demo (dados fictícios).

Uso: python3 scripts/screenshots.py   (precisa de Pillow e do kiro-usage no PATH)
Saída: docs/img/<lang>-<nome>.png
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "docs" / "img"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
SIZE = 15

BG, BAR, FG, DIM = "#1e2127", "#2b2f36", "#d7dae0", "#7f8794"
GREEN, YELLOW, RED, BLUE, CYAN = "#98c379", "#e5c07b", "#e06c75", "#61afef", "#56b6c2"

SHOTS = [
    ("summary", ["--limit", "6"]),
    ("plan", ["--plan"]),
    ("by-task", ["--by-task"]),
    ("history", ["--history", "--days", "14"]),
    ("task", ["--task", "SHOP-142"]),
]


def color_for(ch: str, line: str, idx: int) -> str:
    if ch in "█":
        return GREEN
    if ch == "░":
        return "#3e4451"
    if ch in "⚠":
        return YELLOW
    if ch == "●":
        return GREEN
    return FG


def render(cmd: list[str], text: str, path: Path) -> None:
    font = ImageFont.truetype(FONT, SIZE)
    bold = ImageFont.truetype(FONT_BOLD, SIZE)
    cw = font.getlength("M")
    lh = int(SIZE * 1.45)
    lines = text.rstrip("\n").split("\n")
    prompt = "$ kiro-usage " + " ".join(cmd)
    cols = max(len(prompt), *(len(l) for l in lines)) + 2
    pad, bar_h = 22, 34
    w = int(cols * cw + pad * 2)
    h = bar_h + pad + lh * (len(lines) + 2) + pad

    img = Image.new("RGB", (w + 40, h + 40), "#0d1117")
    win = Image.new("RGBA", (w, h), BG)
    d = ImageDraw.Draw(win)
    d.rectangle([0, 0, w, bar_h], fill=BAR)
    for i, c in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        d.ellipse([14 + i * 20, 11, 26 + i * 20, 23], fill=c)
    title = "kiro-usage"
    d.text(((w - font.getlength(title)) / 2, 9), title, font=font, fill=DIM)

    y = bar_h + pad
    d.text((pad, y), "$ ", font=bold, fill=GREEN)
    d.text((pad + 2 * cw, y), prompt[2:], font=bold, fill=CYAN)
    y += lh * 2
    for line in lines:
        header = line.isupper() or line.startswith(("ÚLTIMO", "LAST", "TASK", "DAY", "DIA", "CREDITS", " CRÉDITOS",
                                                    "CRÉDITOS", "##", "| ---", "|---"))
        for i, ch in enumerate(line):
            col = DIM if header and ch not in "█░" else color_for(ch, line, i)
            if line.startswith("##"):
                col = BLUE
            d.text((pad + i * cw, y), ch, font=bold if line.startswith("##") else font, fill=col)
        y += lh

    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=10, fill=255)
    img.paste(win, (20, 20), mask)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, optimize=True)


def main() -> int:
    for lang in ("en", "pt"):
        env = {**os.environ, "KIRO_USAGE_LANG": lang, "COLUMNS": "120"}
        for name, args in SHOTS:
            cmd = ["--demo", *args]
            out = subprocess.run(["kiro-usage", *cmd], capture_output=True, text=True, env=env, check=True).stdout
            target = OUT / f"{lang}-{name}.png"
            render(args, out, target)  # o prompt mostra o comando sem --demo
            print(target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
