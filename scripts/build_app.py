"""図鑑とバトルシミュレーターを1枚の HTML（build/app.html）にまとめる。

1つのページ・1つの保存場所にすることで、図鑑のブックマークや「チームに追加」を
バトルのチーム編成でそのまま使える（別々のページだと、公開先によっては保存場所が分かれるため）。
CSS はそれぞれ #pd・#bt の中だけに効くように書き換え、画面の切り替えはハッシュで行う。
"""
import base64, html, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BT = ROOT / "battle"
sys.path.insert(0, str(ROOT / "etl"))
sys.path.insert(0, str(ROOT / "scripts"))
from build_html import TYPE_COLORS, text_on, put   # 図鑑と同じタイプ色・文字色
import themes                                       # 配色（明るい・暗い・そのほか）

STELLAR = "#3E7F8C"
GLOBAL_SEL = re.compile(r"^(:root|html|body|\*|\[hidden\]|:focus-visible|#app\b|::|\.t\d+$)")


def between(s, a, b):
    i = s.index(a) + len(a)
    return s[i:s.index(b, i)]


def scope_css(css, scope):
    """各ルールのセレクタの前に scope を付ける（:root・html・body などページ全体のものは そのまま）。"""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out, i = [], 0
    while True:
        j = css.find("{", i)
        if j < 0:
            break
        head, depth, k = css[i:j].strip(), 0, j
        while True:
            depth += {"{": 1, "}": -1}.get(css[k], 0)
            if depth == 0:
                break
            k += 1
        body = css[j + 1:k]
        if head.startswith(("@media", "@supports")):
            out.append(f"{head} {{\n{scope_css(body, scope)}\n}}")
        elif head.startswith("@"):
            out.append(f"{head} {{{body}}}")
        else:
            sels = [x.strip() for x in head.split(",")]
            out.append(", ".join(x if GLOBAL_SEL.match(x) else f"{scope} {x}" for x in sels) + " {" + body + "}")
        i = k + 1
    return "\n".join(out)


SHELL_CSS = """
/* 念のため：どこかが横にはみ出しても、ページ全体が広がって（スマホで縮んで）見えないようにする */
#app { overflow-x: clip; }
#bt { overflow-wrap: anywhere; }
.appnav { display: flex; gap: 4px; padding: 8px 0 2px; margin: 0 -2px; }
.appnav a { flex: 1 1 0; display: flex; align-items: center; justify-content: center; min-height: 40px; padding: 0 6px; border-radius: 999px;
  font-weight: 700; font-size: 14px; color: var(--ink-2); text-decoration: none; white-space: nowrap; }
.appnav a:hover { background: var(--soft); }
.appnav a[aria-current="page"] { background: var(--ink); color: var(--paper); }
/* 配色の切り替え */
.appnav .themebtn { flex: 0 0 auto; width: 40px; min-height: 40px; padding: 0; display: inline-flex; align-items: center; justify-content: center;
  border: 0; border-radius: 999px; background: transparent; color: var(--ink-2); cursor: pointer; }
.appnav .themebtn:hover, .appnav .themebtn[aria-expanded="true"] { background: var(--soft); color: var(--ink); }
.appnav .themebtn svg { width: 20px; height: 20px; }
.themepanel { display: grid; grid-template-columns: repeat(auto-fill, minmax(112px, 1fr)); gap: 6px; margin: 6px 0 4px; padding: 8px;
  background: var(--card); border: 1px solid var(--line); border-radius: 12px; }
.themepanel .ttl { grid-column: 1 / -1; margin: 0 2px 2px; font-size: 12.5px; font-weight: 700; color: var(--ink-2); }
.themepanel .thm { appearance: none; display: flex; align-items: center; gap: 8px; min-height: 46px; padding: 6px 8px; text-align: left;
  border: 1.5px solid var(--line); border-radius: 10px; background: var(--card); color: var(--ink); font: inherit; cursor: pointer; }
.themepanel .thm:hover { border-color: var(--ink-2); }
.themepanel .thm[aria-pressed="true"] { border-color: var(--ink); box-shadow: inset 0 0 0 1px var(--ink); }
.themepanel .sw { position: relative; flex: 0 0 auto; width: 30px; height: 30px; border-radius: 8px; overflow: hidden;
  background: var(--p); border: 1px solid var(--l); }
.themepanel .sw::before { content: ""; position: absolute; left: 5px; right: 5px; top: 7px; height: 15px; border-radius: 3px; background: var(--c); border: 1px solid var(--l); }
.themepanel .sw::after { content: ""; position: absolute; left: 9px; width: 11px; top: 13px; height: 3px; border-radius: 2px; background: var(--i); }
.themepanel .sw.auto { background: linear-gradient(135deg, var(--a) 50%, var(--b) 50%); border-color: var(--line); }
.themepanel .sw.auto::before { display: none; }
.themepanel .sw.auto::after { left: 6px; top: 6px; width: 16px; height: 16px; border-radius: 50%; background: linear-gradient(135deg, var(--ai) 50%, var(--bi) 50%); }
.themepanel .tl { display: flex; flex-direction: column; min-width: 0; font-size: 13.5px; font-weight: 700; line-height: 1.25; }
.themepanel .tl small { font-size: 11px; font-weight: 400; color: var(--ink-2); }
"""
SHELL_JS = r"""(() => {
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* 保存できない環境でも、今の画面には効かせる */ } },
  };

  // 配色：「自動」は端末の明るい・暗いの設定（埋め込み先が付ける data-theme があればそれ）に合わせる。
  // 選んだ配色は data-palette に入れて保存し、次に開いたときは <head> の中で先に当てる
  const THEME_KEY = 'app.theme', TC = /*__THEME_COLORS__*/{};
  const root = document.documentElement, btn = document.getElementById('theme-btn'), panel = document.getElementById('theme-panel');
  function applyTheme(t, save) {
    if (!TC[t]) t = 'auto';
    if (t === 'auto') root.removeAttribute('data-palette'); else root.setAttribute('data-palette', t);
    for (const m of document.querySelectorAll('meta[name="theme-color"]')) m.setAttribute('content', TC[t] || m.dataset.auto);
    for (const b of panel.querySelectorAll('[data-theme-pick]')) b.setAttribute('aria-pressed', String(b.dataset.themePick === t));
    if (save) store.set(THEME_KEY, t);
  }
  function showPanel(on) { panel.hidden = !on; btn.setAttribute('aria-expanded', String(on)); }
  btn.addEventListener('click', () => showPanel(panel.hidden));
  panel.addEventListener('click', e => { const b = e.target.closest('[data-theme-pick]'); if (b) applyTheme(b.dataset.themePick, true); });
  document.addEventListener('keydown', e => { if (e.key === 'Escape' && !panel.hidden) { showPanel(false); btn.focus(); } });
  document.addEventListener('click', e => { if (!panel.hidden && !panel.contains(e.target) && !btn.contains(e.target)) showPanel(false); });
  applyTheme(store.get(THEME_KEY) || 'auto', false);

  // 画面下の注釈（<details data-fold>）は、開いた・閉じたを覚えておく（はじめは閉じておく）。
  // 押した時点でも保存する（toggle イベントは少し遅れて届くので、すぐ開き直すと前の状態に戻ってしまうため）
  for (const d of document.querySelectorAll('details[data-fold]')) {
    const k = 'app.fold.' + d.dataset.fold, sum = d.querySelector(':scope > summary');
    if (store.get(k) === '1') d.open = true;
    if (sum) sum.addEventListener('click', () => store.set(k, d.open ? '0' : '1'));
    d.addEventListener('toggle', () => store.set(k, d.open ? '1' : '0'));
  }

  // 図鑑とバトルを1つのページで切り替える（#/b・#/teams・#/team/…・#/set/…・#/battle・#/sim はバトル側）
  const BT = /^#\/(b|teams|team|set|battle|sim)(\/|$)/;
  const tab = h => (/^#\/(teams|team|set)(\/|$)/.test(h) ? 'teams' : /^#\/sim$/.test(h) ? 'sim' : BT.test(h) ? 'b' : 'pd');
  function sync() {
    const h = location.hash, t = tab(h);
    document.getElementById('pd').hidden = t !== 'pd';
    document.getElementById('bt').hidden = t === 'pd';
    for (const a of document.querySelectorAll('#appnav a')) {
      if (a.dataset.tab === t) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    }
    document.getElementById('appnav').hidden = h === '#/battle';
    showPanel(false);
  }
  window.addEventListener('hashchange', sync);
  sync();
})();"""
THEME_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="2"/>'
              '<path d="M12 3.5a8.5 8.5 0 0 1 0 17z" fill="currentColor"/></svg>')
NAV = ('<nav class="appnav" id="appnav" aria-label="画面の切り替え"><a href="#/" data-tab="pd">図鑑</a><a href="#/teams" data-tab="teams">チーム</a>'
       '<a href="#/b" data-tab="b">対戦</a><a href="#/sim" data-tab="sim">連戦</a>'
       f'<button type="button" class="themebtn" id="theme-btn" aria-expanded="false" aria-controls="theme-panel" title="配色" aria-label="配色">{THEME_ICON}</button></nav>'
       '<div class="themepanel" id="theme-panel" role="group" aria-labelledby="theme-ttl" hidden><p class="ttl" id="theme-ttl">配色</p>'
       + themes.swatches_html() + '</div>')
# 保存してある配色を、最初の描画より前に当てる（明るい画面が一瞬見えないように）
HEAD_THEME = ("<meta name=\"theme-color\" media=\"(prefers-color-scheme: light)\" content=\"{l}\" data-auto=\"{l}\">\n"
              "<meta name=\"theme-color\" media=\"(prefers-color-scheme: dark)\" content=\"{d}\" data-auto=\"{d}\">\n"
              "<script>try{{var t=localStorage.getItem('app.theme');if(t&&t!=='auto'&&{ids}.indexOf(t)>=0)"
              "document.documentElement.setAttribute('data-palette',t)}}catch(e){{}}</script>\n").format(
    l=themes.BY_ID["light"][3]["paper"], d=themes.BY_ID["dark"][3]["paper"], ids=json.dumps([t[0] for t in themes.THEMES]))


def check_js(name, code):
    assert "</script" not in code.lower(), f"{name} に </script が含まれています"
    if not shutil.which("node"):
        return
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(code)
    r = subprocess.run(["node", "--check", f.name], capture_output=True, text=True)
    Path(f.name).unlink()
    if r.returncode:
        sys.exit(f"{name} に構文エラーがあります:\n" + r.stderr)


def main():
    pd_tpl = (ROOT / "src/template.html").read_text(encoding="utf-8")
    bt_tpl = (BT / "src/battle.html").read_text(encoding="utf-8")
    type_css = "\n".join(f".t{i} {{ --tc: {c}; --tf: {text_on(c)}; }}" for i, c in enumerate(TYPE_COLORS + [STELLAR]))
    pd_css = put((ROOT / "src/app.css").read_text(encoding="utf-8"), "/*__TYPE_COLORS__*/", "", "pd types")
    bt_css = put((BT / "src/battle.css").read_text(encoding="utf-8"), "/*__TYPE_COLORS__*/", "", "bt types")
    css = scope_css(pd_css, "#pd") + "\n" + scope_css(bt_css, "#bt") + "\n" + type_css + SHELL_CSS + themes.css() + "\n"   # 配色は最後（上書きする）

    lic = lambda p: html.escape(Path(p).read_text(encoding="utf-8").strip())
    pd_body = put(between(pd_tpl, "<!--PD-->", "<!--/PD-->"), "/*__LICENSE__*/", lic(ROOT / "cache/LICENSE_pokeapi.md"), "pd lic")
    bt_body = between(bt_tpl, "<!--BT-->", "<!--/BT-->").replace('<div id="bt">', '<div id="bt" hidden>', 1)
    bt_body = put(bt_body, "/*__LIC_PS__*/", lic(Path(os.environ.get("PS_DIR", "/tmp/psfull")) / "LICENSE"), "lic-ps")
    bt_body = put(bt_body, "/*__LIC_CHACHA__*/", lic(BT / "node_modules/ts-chacha20/LICENSE"), "lic-chacha")
    bt_body = put(bt_body, "/*__LIC_POKEAPI__*/", lic(ROOT / "cache/LICENSE_pokeapi.md"), "lic-pokeapi")

    head = pd_tpl[:pd_tpl.index("<style>")]
    fonts = re.findall(r'<link rel="stylesheet" href="([^"]+)">', pd_tpl + bt_tpl)
    for href in dict.fromkeys(fonts):          # 両方のページで使うフォントを読み込む（重複は1つに）
        if href not in head:
            head += f'<link rel="stylesheet" href="{href}">\n'
    head += HEAD_THEME
    skeleton = (head + "<style>/*__CSS__*/</style>\n</head>\n<body>\n<div id=\"app\">\n" + NAV + "\n" + pd_body + "\n" + bt_body + "\n</div>\n"
                "<script>/*__SHELL__*/</script>\n"
                '<script id="pd-data" type="application/octet-stream">/*__PD_DATA__*/</script>\n'
                '<script id="bt-data" type="application/octet-stream">/*__BT_DATA__*/</script>\n'
                "<script>/*__ENGINE__*/</script>\n<script>/*__PD_JS__*/</script>\n<script>/*__BT_JS__*/</script>\n</body>\n</html>\n")
    leftover = set(re.findall(r"/\*__[A-Z_]+__\*/", skeleton)) - {f"/*__{x}__*/" for x in ("CSS", "SHELL", "PD_DATA", "BT_DATA", "ENGINE", "PD_JS", "BT_JS")}
    assert not leftover, f"置換漏れ: {leftover}"
    ids = re.findall(r'\sid="([^"]+)"', skeleton)
    dup = sorted({x for x in ids if ids.count(x) > 1})
    assert not dup, f"図鑑とバトルで id が重なっています: {dup}"

    pd_js = (ROOT / "src/app.js").read_text(encoding="utf-8")
    bt_js = (BT / "src/battle.js").read_text(encoding="utf-8")
    engine = (BT / "build/engine.js").read_text(encoding="utf-8")
    shell_js = SHELL_JS.replace("/*__THEME_COLORS__*/{}", themes.theme_colors_js())
    for name, code in (("app.js", pd_js), ("battle.js", bt_js), ("shell", shell_js)):
        check_js(name, code)
    assert "</script" not in engine.lower(), "engine.js に </script が含まれています"
    b64 = lambda p: base64.b64encode(Path(p).read_bytes()).decode("ascii")

    page = put(skeleton, "/*__CSS__*/", css, "css")
    page = put(page, "/*__SHELL__*/", shell_js, "shell")
    page = put(page, "/*__PD_DATA__*/", b64(ROOT / "build/data.json.gz"), "pd data")
    page = put(page, "/*__BT_DATA__*/", b64(BT / "build/battle-data.json.gz"), "bt data")
    page = put(page, "/*__PD_JS__*/", pd_js, "pd js")
    page = put(page, "/*__BT_JS__*/", bt_js, "bt js")
    page = put(page, "/*__ENGINE__*/", engine, "engine")    # 最後に入れる（中の文字列に印が含まれていても影響しないように）

    required = {"図鑑のタッチ判定": "cameFromTouch", "追記式の描画": "appendMore", "エンジン": "PSEngine", "ブックマーク": "pd.bookmarks",
                "チームに追加": "data-tadd", "連戦": "simOne", "hidden の優先": "[hidden] { display: none !important; }",
                "セーフエリア": "viewport-fit=cover", "ダークモード": "prefers-color-scheme: dark", "PokeAPI の出典": "PokeAPI",
                "Showdown のライセンス": "Guangcong Luo", "配色の切り替え": "data-theme-pick", "配色を先に当てる": "localStorage.getItem('app.theme')",
                "注釈の開閉": "data-fold"}
    missing = [k for k, v in required.items() if v not in page]
    if missing:
        sys.exit("生成物に次の機能が入っていません: " + "、".join(missing))
    out = ROOT / "build/app.html"
    out.write_text(page, encoding="utf-8")
    print(f"{out}  {out.stat().st_size / 1e6:.2f} MB")


if __name__ == "__main__":
    main()
