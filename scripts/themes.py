"""配色（テーマ）の定義。build/app.html の配色の切り替えと、検証（文字と背景のコントラスト）の両方で使う。

各テーマは同じ名前の CSS 変数をすべて持つ（足りないと、端末がダークモードのときに一部だけ暗い色が残るため）。
  paper 背景 / card カード / ink 文字 / ink2 補助の文字 / line 罫線 / soft 薄い面（押したとき・グラフの地）
  focus キーボード操作の枠 / up・down 能力の上がる・下がる / warn 注意 / hpHi・hpMid・hpLo HPバー / star ブックマークの星
"""

KEYS = ["paper", "card", "ink", "ink2", "line", "soft", "focus", "up", "down", "warn", "hpHi", "hpMid", "hpLo", "star"]
CSS_NAME = {"ink2": "--ink-2", "hpHi": "--hp-hi", "hpMid": "--hp-mid", "hpLo": "--hp-lo"}

# (id, 表示名, 明るい/暗い, 色)
THEMES = [
    ("light", "ライト", "light", dict(paper="#F3F5F8", card="#FFFFFF", ink="#161B28", ink2="#4E5669", line="#D8DEE7", soft="#E9EDF3",
                                    focus="#2F54EB", up="#C2352D", down="#1F5FD1", warn="#B3261E", hpHi="#2E9E5B", hpMid="#E0A100",
                                    hpLo="#D33A2C", star="#B7791F")),
    ("sepia", "セピア", "light", dict(paper="#F2EADB", card="#FBF6EC", ink="#2A2117", ink2="#5F503B", line="#DDD0B8", soft="#E9DFCB",
                                    focus="#9C4F10", up="#B4352A", down="#2856B0", warn="#A62A1F", hpHi="#2E8B4E", hpMid="#C99000",
                                    hpLo="#C7372A", star="#93600F")),
    ("mint", "ミント", "light", dict(paper="#ECF4F0", card="#FBFEFC", ink="#10221A", ink2="#43594F", line="#CFE0D8", soft="#DFEDE6",
                                   focus="#127A5A", up="#BE3A2E", down="#1F5CC9", warn="#AD2A20", hpHi="#23935A", hpMid="#D19A00",
                                   hpLo="#CF3A2C", star="#9A650E")),
    ("sakura", "さくら", "light", dict(paper="#F8EEF2", card="#FFFBFC", ink="#2A1820", ink2="#664D5A", line="#EBD5DE", soft="#F2E2E9",
                                     focus="#B8336A", up="#C0392F", down="#2B5BC8", warn="#AE2620", hpHi="#2E9A5A", hpMid="#D49A00",
                                     hpLo="#D23B30", star="#9C6214")),
    ("dark", "ダーク", "dark", dict(paper="#0E1117", card="#171B24", ink="#E8EBF1", ink2="#A3ABBB", line="#2A3242", soft="#202633",
                                  focus="#8AA4FF", up="#FF8A7F", down="#8BAEFF", warn="#FF8A80", hpHi="#45C47A", hpMid="#F2BE2C",
                                  hpLo="#FF6B5E", star="#F2C14E")),
    ("dim", "グレー", "dark", dict(paper="#22252B", card="#2C3038", ink="#ECEEF2", ink2="#B4B9C3", line="#41464F", soft="#363B44",
                                 focus="#9DB2FF", up="#FF9F95", down="#A3BFFF", warn="#FF9F95", hpHi="#4CC97F", hpMid="#F2C23A",
                                 hpLo="#FF7A6E", star="#F2C55E")),
    ("navy", "ネイビー", "dark", dict(paper="#0A1022", card="#121A31", ink="#E4EAF8", ink2="#A0ACCB", line="#24304F", soft="#1A2441",
                                         focus="#7FA4FF", up="#FF8D84", down="#8FB2FF", warn="#FF8D84", hpHi="#45C47A", hpMid="#F2BE2C",
                                         hpLo="#FF6B5E", star="#F2C14E")),
    ("black", "ブラック", "dark", dict(paper="#000000", card="#0E0E11", ink="#EDEDED", ink2="#A6A6AF", line="#26262C", soft="#17171B",
                                    focus="#8AA4FF", up="#FF8A7F", down="#8BAEFF", warn="#FF8A80", hpHi="#45C47A", hpMid="#F2BE2C",
                                    hpLo="#FF6B5E", star="#F2C14E")),
]
BY_ID = {t[0]: t for t in THEMES}
assert all(set(c) == set(KEYS) for _, _, _, c in THEMES), "テーマの色の名前がそろっていません"


def var(k):
    return CSS_NAME.get(k, "--" + k)


def decl(c, kind):
    return " ".join(f"{var(k)}: {c[k]};" for k in KEYS) + f" color-scheme: {kind};"


def css():
    """data-palette（このページで選ぶ配色）ごとの変数。各ページの CSS より後ろに置いて上書きする。
    「自動」は data-palette なし：端末の設定（prefers-color-scheme）か、埋め込み先が付ける data-theme="light|dark" に従う
    （その2つは各ページの CSS がもともと持っている。ブックマークの星の色だけここで足す）。"""
    L, D = BY_ID["light"][3]["star"], BY_ID["dark"][3]["star"]
    out = [f":root {{ --star: {L}; }}",
           f'@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --star: {D}; }} }}',
           f':root[data-theme="dark"] {{ --star: {D}; }}']
    out += [f':root[data-palette="{tid}"] {{ {decl(c, kind)} }}' for tid, _, kind, c in THEMES]
    return "\n".join(out)


def swatches_html():
    """配色を選ぶボタン（見本つき）。「自動」は明るい・暗いを半分ずつ見せる。"""
    L, D = BY_ID["light"][3], BY_ID["dark"][3]
    auto = (f'<button type="button" class="thm" data-theme-pick="auto" aria-pressed="false">'
            f'<span class="sw auto" style="--a:{L["paper"]};--b:{D["paper"]};--ai:{L["ink"]};--bi:{D["ink"]}"></span>'
            f'<span class="tl">自動<small>端末の設定</small></span></button>')
    items = [auto]
    for tid, label, kind, c in THEMES:
        items.append(f'<button type="button" class="thm" data-theme-pick="{tid}" aria-pressed="false">'
                     f'<span class="sw" style="--p:{c["paper"]};--c:{c["card"]};--i:{c["ink"]};--l:{c["line"]}"></span>'
                     f'<span class="tl">{label}<small>{"明るい" if kind == "light" else "暗い"}</small></span></button>')
    return "".join(items)


def theme_colors_js():
    """配色ごとのブラウザの枠の色（meta theme-color）。"""
    return "{" + ",".join(f'"{tid}":"{c["paper"]}"' for tid, _, _, c in THEMES) + "}"


# ---- コントラスト（WCAG 2.x の相対輝度） ----
def _lum(hexc):
    h = hexc.lstrip("#")
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# 文字として使う色と、その下に来る面。基準：本文 4.5 以上（ink は 7 以上）、枠・星 3 以上
PAIRS = [("ink", "paper", 7), ("ink", "card", 7), ("ink", "soft", 7), ("ink2", "paper", 4.5), ("ink2", "card", 4.5),
         ("up", "card", 4.5), ("down", "card", 4.5), ("warn", "card", 4.5), ("warn", "paper", 4.5),
         ("focus", "paper", 3), ("focus", "card", 3), ("star", "card", 3)]


def contrast_report():
    """[(テーマ, 文字, 面, 比, 基準)] のうち基準に届かないもの。"""
    bad = []
    for tid, _, _, c in THEMES:
        for fg, bg, need in PAIRS:
            r = contrast(c[fg], c[bg])
            if r < need:
                bad.append((tid, fg, bg, round(r, 2), need))
    return bad


if __name__ == "__main__":
    for tid, label, kind, c in THEMES:
        print(f"{label:<8} " + "  ".join(f"{fg}/{bg} {contrast(c[fg], c[bg]):.1f}" for fg, bg, _ in PAIRS))
    print("基準に届かないもの:", contrast_report() or "なし")
