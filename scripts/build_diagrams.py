#!/usr/bin/env python3
"""Draw the pictures of the READMEs: docs/<name>.<language>.svg, from the model of the tale and
the pixel art; and docs/<name>.png, from screenshots, three times as big.

    python3 scripts/build_diagrams.py BANKS SECONDS [NAME=SHOT.png ...]

BANKS and SECONDS as `make -C rpg tale` and `make -C rpg test-net` report them.
"""
import random
import struct
import sys
import zlib
from pathlib import Path

from oldman import OldMan

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "rpg"))
from tale import END, code, conversation, mind, turn  # noqa: E402

W = 880
BG, INK, DIM, FRAME, PANEL = "#0c0b12", "#f3dfc4", "#a99680", "#7d4b22", "#17141f"
PLUS, MINUS, GOLD, NONE = "#f58a6c", "#4fb3b5", "#ecb65c", "#2b2733"
SERIF = "'Iowan Old Style','Palatino Linotype',Palatino,'Book Antiqua',Georgia"
SANS = "'Avenir Next','Segoe UI','Helvetica Neue',Arial"
MONO = "ui-monospace,'SF Mono',Menlo,Consolas,monospace"
CJK = {"en": ("serif", "sans-serif"),
       "zh-CN": ("'Songti SC','Noto Serif CJK SC','Source Han Serif SC',SimSun,serif", "'PingFang SC','Noto Sans CJK SC','Microsoft YaHei',sans-serif"),
       "zh-TW": ("'Songti TC','Noto Serif CJK TC','Source Han Serif TC',PMingLiU,serif", "'PingFang TC','Noto Sans CJK TC','Microsoft JhengHei',sans-serif"),
       "ja": ("'Hiragino Mincho ProN','Noto Serif CJK JP','Yu Mincho',serif", "'Hiragino Sans','Noto Sans CJK JP','Yu Gothic',sans-serif"),
       "ko": ("'AppleMyungjo','Noto Serif CJK KR',Batang,serif", "'Apple SD Gothic Neo','Noto Sans CJK KR','Malgun Gothic',sans-serif")}

# Every line of every picture. {banks} {sec} are filled in from the command line.
TEXT = {
"en": dict(
    overview="From a story to a cartridge",
    steps=[("Tale", "88 cards,", "endless games"), ("Training", "208,320 weights:", "−1, 0 or 1"), ("Compiler", "a weight becomes", "an instruction"),
           ("Cartridge", "{banks} banks of", "16 KB, mostly code"), ("NES", "a letter every", "{sec} seconds")],
    letter="What happens for every letter",
    heard="the last letter", story="the cards", gist="the gist", state="224 values, 0–6",
    keep=("How much to keep?", "0, ⅓, ⅔ or all"), new=("What is new?", "a value, 0–6"), blend=("Mix", "one table lookup"),
    after="the next state", score=("34 scores", "plus noise"), best="largest wins", loop="and again, with the new letter",
    program="The weights are the program", row="one row of the matrix", state_row="the state", code="what the cartridge holds",
    notes=["weights of −1 first", "flip the sum once", "then weights of +1", "weights of 0: nothing at all"],
    share="Work out once what many units want", before="Before", now="After", units=("unit 1", "unit 2", "unit 3"),
    once="worked out once, kept in RAM", count_before="7 additions", count_after="4 additions, and 1 for s"),
"zh-CN": dict(
    overview="从故事到卡带",
    steps=[("故事", "88 张卡片", "无限的游戏"), ("训练", "208,320 个权重", "只有 −1、0、1"), ("编译", "一个权重", "变成一条指令"),
           ("卡带", "{banks} 个 16 KB bank", "几乎全是代码"), ("NES", "每 {sec} 秒", "一个字母")],
    letter="每个字母都要走一遍",
    heard="上一个字母", story="卡片", gist="主旨", state="224 个值，0–6",
    keep=("旧值留多少？", "0、⅓、⅔ 或全部"), new=("新值是什么？", "0–6"), blend=("混合", "查一次表"),
    after="下一个状态", score=("34 个分数", "加上噪声"), best="最大的胜出", loop="带着新字母，再来一遍",
    program="权重就是程序", row="矩阵的一行", state_row="状态", code="卡带里放的东西",
    notes=["先算权重 −1", "整个和翻转一次", "再算权重 +1", "权重 0：什么都不写"],
    share="大家都要的，只算一次", before="之前", now="之后", units=("单元 1", "单元 2", "单元 3"),
    once="只算一次，存进内存", count_before="7 次加法", count_after="4 次加法，外加算 s 的 1 次"),
"zh-TW": dict(
    overview="從故事到卡匣",
    steps=[("故事", "88 張卡片", "無限的遊戲"), ("訓練", "208,320 個權重", "只有 −1、0、1"), ("編譯", "一個權重", "變成一道指令"),
           ("卡匣", "{banks} 個 16 KB bank", "幾乎全是程式碼"), ("NES", "每 {sec} 秒", "一個字母")],
    letter="每個字母都要走一遍",
    heard="上一個字母", story="卡片", gist="主旨", state="224 個值，0–6",
    keep=("舊值留多少？", "0、⅓、⅔ 或全部"), new=("新值是什麼？", "0–6"), blend=("混合", "查一次表"),
    after="下一個狀態", score=("34 個分數", "加上雜訊"), best="最大的勝出", loop="帶著新字母，再來一遍",
    program="權重就是程式", row="矩陣的一列", state_row="狀態", code="卡匣裡放的東西",
    notes=["先算權重 −1", "整個和翻轉一次", "再算權重 +1", "權重 0：什麼都不寫"],
    share="大家都要的，只算一次", before="之前", now="之後", units=("單元 1", "單元 2", "單元 3"),
    once="只算一次，存進記憶體", count_before="7 次加法", count_after="4 次加法，外加算 s 的 1 次"),
"ja": dict(
    overview="物語がカセットになるまで",
    steps=[("物語", "88枚のカードと", "無数のゲーム"), ("学習", "208,320個の重み", "−1・0・1だけ"), ("コンパイル", "重みひとつが", "命令ひとつに"),
           ("カセット", "16 KB × {banks}バンク", "ほとんどがコード"), ("ファミコン", "{sec}秒ごとに", "一文字")],
    letter="一文字ごとに起きること",
    heard="直前の文字", story="カード", gist="要旨", state="224個の値、0–6",
    keep=("どれだけ残す？", "0・⅓・⅔・全部"), new=("新しい値は？", "0–6"), blend=("混ぜる", "表を一度引く"),
    after="次の状態", score=("34個の点数", "＋ノイズ"), best="最大が勝つ", loop="新しい文字で、もう一度",
    program="重みがそのままプログラム", row="行列の一行", state_row="状態", code="カセットの中身",
    notes=["まず重み −1", "合計を一度だけ反転", "次に重み +1", "重み 0：何も書かない"],
    share="みんなが使う和は一度だけ計算", before="前", now="後", units=("ユニット1", "ユニット2", "ユニット3"),
    once="一度だけ計算してRAMに置く", count_before="加算7回", count_after="加算4回と、sの分が1回"),
"ko": dict(
    overview="이야기가 카트리지가 되기까지",
    steps=[("이야기", "카드 88장,", "끝없는 게임"), ("학습", "가중치 208,320개", "−1, 0, 1뿐"), ("컴파일", "가중치 하나가", "명령어 하나로"),
           ("카트리지", "16 KB 뱅크 {banks}개", "거의 모두 코드"), ("NES", "{sec}초마다", "한 글자")],
    letter="글자 하나마다 일어나는 일",
    heard="직전 글자", story="카드", gist="요지", state="값 224개, 0–6",
    keep=("얼마나 남길까?", "0, ⅓, ⅔, 전부"), new=("새 값은?", "0–6"), blend=("섞기", "표를 한 번 조회"),
    after="다음 상태", score=("점수 34개", "+ 노이즈"), best="가장 큰 값이 승리", loop="새 글자로 다시 한 번",
    program="가중치가 곧 프로그램", row="행렬의 한 행", state_row="상태", code="카트리지에 담긴 것",
    notes=["먼저 가중치 −1", "합을 한 번 뒤집기", "그다음 가중치 +1", "가중치 0: 아무것도 없음"],
    share="여럿이 쓰는 합은 한 번만 계산", before="이전", now="이후", units=("유닛 1", "유닛 2", "유닛 3"),
    once="한 번만 계산해 RAM에 보관", count_before="덧셈 7번", count_after="덧셈 4번, s 계산에 1번"),
}


def rect(x, y, w, h, fill, r=0, stroke=None, width=1):
    line = f' stroke="{stroke}" stroke-width="{width}"' if stroke else ""
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r}" fill="{fill}"{line}/>'


def text(x, y, s, size=15, fill=INK, face="s", anchor="middle", weight=400):
    s = str(s).replace("&", "&amp;").replace("<", "&lt;")
    return f'<text class="{face}" x="{x:g}" y="{y:g}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>'


def arrow(points, fill=DIM):
    (x0, y0), (x1, y1) = points[-2:]
    dx, dy = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
    path = " ".join(f"{x:g},{y:g}" for x, y in [*points[:-1], (x1 - 7 * dx, y1 - 7 * dy)])
    tip = [(x1, y1), (x1 - 8 * dx - 4.5 * dy, y1 - 8 * dy - 4.5 * dx), (x1 - 8 * dx + 4.5 * dy, y1 - 8 * dy + 4.5 * dx)]
    return (f'<polyline points="{path}" fill="none" stroke="{fill}" stroke-width="1.5" stroke-linejoin="round"/>'
            f'<polygon points="{" ".join(f"{x:g},{y:g}" for x, y in tip)}" fill="{fill}"/>')


def page(lang, height, title, body):
    serif, sans = CJK[lang]
    style = f".t{{font-family:{SERIF},{serif}}}.s{{font-family:{SANS},{sans}}}.m{{font-family:{MONO}}}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img" lang="{lang}">'
            f"<title>{title}</title><style>{style}</style>" + rect(0, 0, W, height, BG, 12) + rect(7.5, 7.5, W - 15, height - 15, "none", 7, FRAME, 1.5)
            + text(36, 49, title, 24, INK, "t", "start") + "".join(body) + "</svg>\n")


def old_man(x, y, scale):
    """The portrait from assets/art.txt, runs of equal pixels as one rectangle."""
    lines = (ROOT / "assets/art.txt").read_text().split("@oldman")[1].split("\n")[1:49]
    out = []
    for r, l in enumerate(lines):
        l, c = l + l[::-1], 0
        while c < len(l):
            n = c
            while n < len(l) and l[n] == l[c]:
                n += 1
            if l[c] != ".":
                out.append(rect(x + c * scale, y + r * scale, (n - c) * scale, scale + 0.5, {"1": "#5b2fb0", "2": "#f58a6c", "3": "#fff"}[l[c]]))
            c = n
    return "".join(out)


def grid(x, y, values, columns, size, colour):
    return "".join(rect(x + i % columns * size, y + i // columns * size, size - 1.5, size - 1.5, colour(v), 1) for i, v in enumerate(values))


def ternary(v):
    return PLUS if v > 0 else MINUS if v < 0 else NONE


def level(v):
    a, b = (0x26, 0x20, 0x2c), (0xec, 0xb6, 0x5c)
    return "#" + "".join(f"{round(p + (q - p) * v / 6):02x}" for p, q in zip(a, b))


def weights(row):
    plus, minus = map(set, row)
    return [(j in plus) - (j in minus) for j in range(224)]


def overview(man, t, lang, fill):
    out, w, gap = [], 148, 19
    for i, (name, *lines) in enumerate(t["steps"]):
        x = 32 + i * (w + gap)
        m = x + w / 2
        out.append(rect(x, 76, w, 192, PANEL, 8))
        if i == 0:
            for k, (dx, n) in enumerate(((22, 84), (42, 72), (22, 60))):
                out += [rect(x + dx, 96 + k * 25, n, 17, "#2d2738" if k % 2 else FRAME, 8), rect(x + dx + 11, 103 + k * 25, n - 34, 3, INK if k % 2 == 0 else DIM, 1.5)]
        elif i == 1:
            out.append(grid(m - 47.25, 94, [v for r in range(8) for v in weights(man.gate_w[r])[:10 + 0]], 10, 9.6, ternary))
        elif i == 2:
            for k, (op, c) in enumerate((("adc $4F", MINUS), ("eor #$FF", INK), ("adc $A2", PLUS), ("adc $07", PLUS))):
                out.append(text(m - 34, 108 + k * 19, op, 14, c, "m", "start"))
        elif i == 3:
            out += [rect(m - 41, 94, 82, 74, "#6d6675", 5), rect(m - 41, 94, 82, 9, "#877f91", 4), rect(m - 29, 109, 58, 38, FRAME, 2), rect(m - 29, 109, 58, 9, GOLD, 2)]
            out += [rect(m - 26 + k * 9, 160, 5, 8, GOLD) for k in range(6)]
        else:
            out.append(old_man(m - 39, 92, 1.62))
        out += [text(m, 204, name, 19, INK, "t"), text(m, 229, lines[0].format(**fill), 13.5, DIM), text(m, 248, lines[1].format(**fill), 13.5, DIM)]
        if i:
            out.append(arrow([(x - gap + 2, 172), (x - 2, 172)], GOLD))
    return page(lang, 296, t["overview"], out)


def letter(man, t, lang, fill):
    rng = random.Random(3)
    moment = next(m for m in conversation(rng) if m.turn == "say" and len(mind(m)) == 5)
    line = turn(moment)[2]
    man.reset()
    man.listen(mind(moment))
    for c in code(moment.label) + END:
        man.feed(c)
    man.think()
    heard = line.index(" ") + 2                 # in the middle of a word he is sure of the next letter
    for c in line[:heard]:
        man.feed(c)
    before = man.h
    man.feed(line[heard])
    out = []
    # what goes in
    out += [grid(36, 88, before, 16, 9, level), text(107, 234, t["state"], 13.5, DIM)]
    for y, name, mark in ((258, "heard", line[heard].replace(" ", "␣")), (300, "story", f"× {len(mind(moment))}"), (342, "gist", "")):
        out += [rect(36, y, 142, 34, PANEL, 7), text(50, y + 22, t[name], 14, INK, "s", "start")]
        out.append(text(166, y + 22, mark, 13, GOLD, "m", "end") if mark else grid(118, y + 8, [round((v + 127) * 6 / 254) for v in man.gate_c[:18]], 6, 6.5, level))
    out += [f'<path d="M190 88 h8 v288 h-8" fill="none" stroke="{DIM}" stroke-width="1.5"/>']
    # two sums
    for y, name, row in ((98, "keep", man.gate_w), (250, "new", man.cand_w)):
        out += [arrow([(198, y + 58), (232, y + 58)]), rect(234, y, 178, 116, PANEL, 8),
                grid(252, y + 17, [v for r in range(3) for v in weights(row[r])[:15]], 15, 9.6, ternary),
                text(323, y + 74, t[name][0], 16.5, INK, "t"), text(323, y + 97, t[name][1], 13.5, DIM)]
    # mix
    out += [arrow([(412, 156), (482, 156), (482, 188)]), arrow([(412, 308), (482, 308), (482, 276)]), rect(424, 190, 116, 84, PANEL, 8, GOLD),
            text(482, 227, t["blend"][0], 17, INK, "t"), text(482, 251, t["blend"][1], 13.5, DIM), arrow([(540, 232), (566, 232)])]
    out += [grid(570, 169, man.h, 16, 9, level), text(641, 315, t["after"], 13.5, DIM), arrow([(716, 232), (740, 232)])]
    # choose
    scores = man.scores()
    top, low = max(scores), min(scores)
    for i, s in enumerate(scores):
        n = 4 + 58 * (s - low) / (top - low)
        out.append(rect(744, 126 + i * 5, n, 3.6, GOLD if s == top else "#5a5063", 1))
    win = scores.index(top)
    name = man.symbols[win]
    out += [arrow([(808, 127.8 + win * 5), (820, 127.8 + win * 5)], GOLD) , rect(822, 111.8 + win * 5, 32, 32, PANEL, 6, GOLD), text(838, 133.5 + win * 5, name, 18, GOLD, "m"),
            text(786, 96, t["score"][0], 15, INK), text(786, 115, t["score"][1], 13.5, DIM), text(786, 315, t["best"], 13.5, DIM)]
    # around again
    out += [arrow([(838, 143.8 + win * 5), (838, 404), (107, 404), (107, 378)], GOLD), rect(323 - 0, 392, 234, 24, BG), text(440, 409, t["loop"], 14, GOLD)]
    return page(lang, 436, t["letter"], out)


def program(man, t, lang, fill):
    row, n = weights(man.cand_w[3]), 12
    start = max(range(200), key=lambda s: (sorted(map(abs, (row[s:s + n].count(1) - 4, row[s:s + n].count(-1) - 3))) == [0, 0], -s))
    row, out, x0 = row[start:start + n], [], 212
    out += [text(196, 101, t["row"], 14, DIM, "s", "end"), text(196, 137, t["state_row"], 14, DIM, "s", "end")]
    for i, v in enumerate(row):
        x = x0 + i * 52.5
        out += [rect(x, 80, 48, 32, ternary(v), 5), text(x + 24, 101.5, {1: "+1", 0: "0", -1: "−1"}[v], 15, BG if v else DIM, "m", weight=600),
                text(x + 24, 137, f"h{chr(0x2080 + i % 10) if i < 10 else chr(0x2081) + chr(0x2080 + i - 10)}", 15, INK if v else "#5a5063", "m")]
    down, up = [i for i, v in enumerate(row) if v < 0], [i for i, v in enumerate(row) if v > 0]
    lines = [("lda" if k == 0 else "adc", i, MINUS) for k, i in enumerate(down)] + [("eor", "#$FF", INK)] + [("adc", i, PLUS) for i in up]
    height = 176 + 25 * len(lines) + 30
    out += [rect(x0, 160, 250, 25 * len(lines) + 24, PANEL, 8), text(196, 188, t["code"], 14, DIM, "s", "end")]
    sub = lambda i: "h" + "".join(chr(0x2080 + int(d)) for d in str(i)) if isinstance(i, int) else i
    for k, (op, a, c) in enumerate(lines):
        out += [text(x0 + 28, 188 + k * 25, op, 16, c, "m", "start"), text(x0 + 76, 188 + k * 25, sub(a), 16, c, "m", "start")]
    brace = lambda a, b, c, s: [f'<path d="M478 {176 + a * 25} h10 v{(b - a) * 25 + 16} h-10" fill="none" stroke="{c}" stroke-width="1.5"/>',
                                text(504, 189 + (a + b) * 12.5, s, 15.5, c, "s", "start")]
    d, notes = len(down), t["notes"]
    out += brace(0, d - 1, MINUS, notes[0]) + brace(d, d, INK, notes[1]) + brace(d + 1, len(lines) - 1, PLUS, notes[2])
    out.append(text(504, 189 + (len(lines) - 0.2) * 25 - 8, notes[3], 15.5, DIM, "s", "start"))
    return page(lang, height, t["program"], out)


def share(man, t, lang, fill):
    out = []
    chip = lambda x, y, c, hot, w=34: rect(x, y, w, 30, GOLD if hot else NONE, 6) + text(x + w / 2, y + 20.5, c, 16, BG if hot else INK, "m", weight=600 if hot else 400)
    for x, name, rows, count in ((36, "before", ("abc", "abd", "abef"), "count_before"), (462, "now", ("sc", "sd", "sef"), "count_after")):
        out += [rect(x, 76, 382, 214, PANEL, 8), text(x + 22, 107, t[name], 18, INK, "t", "start"), text(x + 360, 107, t[count], 14.5, GOLD, "s", "end")]
        for k, row in enumerate(rows):
            y = 126 + k * 38
            out.append(text(x + 22, y + 20, t["units"][k], 14, DIM, "s", "start"))
            at = x + 104
            for j, c in enumerate(row):
                if j:
                    out.append(text(at + 8, y + 20, "+", 15, DIM, "m"))
                    at += 16
                out.append(chip(at, y, c, c in "abs"))
                at += 34
        if name == "now":
            y = 248
            out += [chip(x + 22, y, "s", True), text(x + 68, y + 20, "=", 15, DIM, "m"), chip(x + 80, y, "a", False), text(x + 122, y + 20, "+", 15, DIM, "m"),
                    chip(x + 130, y, "b", False), text(x + 178, y + 20, t["once"], 13.5, DIM, "s", "start")]
    out.append(arrow([(424, 183), (456, 183)], GOLD))
    return page(lang, 316, t["share"], out)


def enlarge(source, target, scale=3):
    """An 8-bit RGB(A) PNG, every pixel a sharp square."""
    data, at, body = source.read_bytes(), 8, b""
    while at < len(data):
        n, kind = struct.unpack(">I4s", data[at:at + 8])
        part = data[at + 8:at + 8 + n]
        if kind == b"IHDR":
            w, h, depth, colour, _, _, laced = struct.unpack(">IIBBBBB", part)
        body += part if kind == b"IDAT" else b""
        at += n + 12
    assert depth == 8 and colour in (2, 6) and not laced
    raw, size = zlib.decompress(body), 3 if colour == 2 else 4
    old, out = bytearray(w * size), []
    for y in range(h):
        mode, row = raw[y * (w * size + 1)], bytearray(raw[y * (w * size + 1) + 1:(y + 1) * (w * size + 1)])
        for i in range(w * size):
            a, b, c = row[i - size] if i >= size else 0, old[i], old[i - size] if i >= size else 0
            p = a + b - c
            row[i] = row[i] + (0, a, b, a + b >> 1, min((a, b, c), key=lambda v: abs(p - v)))[mode] & 255
        old = row
        out.append((b"\0" + b"".join(bytes(row[i:i + 3]) * scale for i in range(0, w * size, size))) * scale)
    chunk = lambda kind, part: struct.pack(">I", len(part)) + kind + part + struct.pack(">I", zlib.crc32(kind + part))
    target.write_bytes(data[:8] + chunk(b"IHDR", struct.pack(">IIBBBBB", w * scale, h * scale, 8, 2, 0, 0, 0))
                       + chunk(b"IDAT", zlib.compress(b"".join(out), 9)) + chunk(b"IEND", b""))


def main():
    banks, sec, *shots = sys.argv[1:]
    man, out = OldMan(ROOT / "rpg/teller.json"), ROOT / "docs"
    out.mkdir(exist_ok=True)
    for lang, t in TEXT.items():
        for f in (overview, letter, program, share):
            (out / f"{f.__name__}.{lang}.svg").write_text(f(man, t, lang, dict(banks=banks, sec=sec)))
    for shot in shots:
        name, source = shot.split("=")
        enlarge(Path(source), out / f"{name}.png")
    print(f"diagrams: {4 * len(TEXT)} in docs/, {sum(p.stat().st_size for p in out.glob('*.svg')) // 1024} KB")


if __name__ == "__main__":
    main()
