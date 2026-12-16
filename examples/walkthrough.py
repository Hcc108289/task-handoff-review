"""Generate a self-contained, keyboard-operable offline replay of verified CLI facts."""
from base64 import b64encode
from hashlib import sha256
from html import escape
from pathlib import Path
from urllib.parse import quote
import json

CSS = """
:root{color-scheme:light;--ink:#292735;--muted:#5a5366;--line:#ded5df;--paper:#faf6fb;
--white:#fff;--purple:#593d76;--teal:#1f6058;--amber:#85451a;--warn:#fbede0}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);
font:16px/1.6 system-ui,"Microsoft YaHei","PingFang SC",sans-serif}
[hidden]{display:none!important}main{max-width:1060px;padding:25px 23px 44px;margin:auto}
header{border-top:4px solid var(--ink);padding:13px 0 4px}
h1,h2,h3{line-height:1.17;letter-spacing:-.018em}
h1{font-size:clamp(29px,5.4vw,58px);margin:.41rem 0 .58rem}
h2{font-size:clamp(23px,4vw,35px);margin:0 0 .66rem}
h3{font-size:1.15rem;margin:.29rem 0 .45rem}
p{margin:.43rem 0 .69rem}.lead{color:var(--muted);max-width:42rem}
.overline,.tag,.status-word,.matrix dt{font-size:.79rem;font-weight:800;color:var(--muted);letter-spacing:.07em;margin:0}
.overline,.status-word{font-family:ui-monospace,Consolas,monospace}.tag{color:var(--purple);display:block;margin-bottom:.54rem}
.notice{border-left:4px solid var(--purple);background:#ede4f4;margin:.85rem 0 1rem;padding:8px 12px;border-radius:4px}
.overview{border:1px solid #c0abcb;background:var(--white);border-radius:5px;padding:12px 16px;margin:.7rem 0 .85rem}
.overview h2{margin:.28rem 0 .54rem}.matrix{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px 15px;margin:.6rem 0}
.matrix dt{font-size:.78rem;color:var(--purple)}.matrix dd{margin:.15rem 0 .32rem;font-weight:640;overflow-wrap:anywhere}
button{font:inherit;font-weight:680;background:var(--white);color:var(--purple);
border:1px solid #b19bc0;border-radius:5px;min-height:44px;cursor:pointer;padding:6px 13px}
button:hover{background:#f4ebf8}button.primary{background:var(--purple);color:white;border-color:var(--purple)}
button.primary:hover{background:#4d3466}
button:disabled,button.primary:disabled{cursor:not-allowed;color:#4d4651;background:#eee8ee;border-color:#bcb0be}
a{color:var(--purple);text-decoration:underline;text-underline-offset:.17em}
a:hover{text-decoration-thickness:2px}
a:focus-visible,button:focus-visible,summary:focus-visible,[tabindex="-1"]:focus-visible{
outline:3px solid var(--amber);outline-offset:3px}
.buttons{display:flex;gap:8px;flex-wrap:wrap;margin:.72rem 0}
.pending{border:2px solid #af805b;background:#fff7eb;padding:13px 16px;margin:.88rem 0;border-radius:5px}
.pending .tag{color:var(--amber)}.pending dl{margin:.55rem 0 .7rem}
section.section{border-top:1px solid var(--line);margin:1.2rem 0 1.55rem;padding-top:1.08rem}
#steps{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:.76rem 0}
article{border:1px solid var(--line);background:var(--white);border-top:3px solid #9888ab;
border-radius:4px;padding:11px 14px;overflow-wrap:anywhere}
article[data-status="confirmed"]{border-top-color:var(--teal)}
article[data-status="unknown"]{border-top-color:var(--amber);background:var(--warn)}
article[data-status="confirmed"] .status-word{color:var(--teal)}
article[data-status="unknown"] .status-word{color:var(--amber)}
details{border:1px solid var(--line);background:var(--white);border-radius:4px;padding:8px 14px;margin:.75rem 0}
summary{min-height:36px;cursor:pointer;padding:5px 0;font-weight:750}
ul{margin:.37rem 0;padding-left:1.34rem}li{margin:.3rem 0}
footer{border-top:1px solid var(--line);padding-top:.72rem;color:var(--muted);font-size:.89rem}
.hint{font-size:.91rem;color:var(--muted)}code{overflow-wrap:anywhere}
.sr-only{position:absolute;inline-size:1px;block-size:1px;margin:-1px;padding:0;clip-path:inset(50%);overflow:hidden;white-space:nowrap}
@media(max-width:620px){main{padding:15px 16px 29px}#steps{grid-template-columns:1fr}
.matrix{grid-template-columns:1fr;gap:.3rem}.buttons{gap:7px}}
@media print{body{background:white}main{max-width:none;padding:0}article,section{break-inside:avoid}button{display:none}}
"""


def e(x):
    return escape(str(x), quote=True)


def link(label, relative):
    return f'<a href="{e(quote(relative))}">{e(label)}</a>'


def item(p):
    body = (f'<article data-status="{e(p["kind"])}"><span class="status-word">{e(p["status"])}</span>'
            f'<h3>{e(p["name"])}</h3><p>{e(p["hint"])}</p>')
    if p.get("path"):
        body += link(p["link"],p["path"])
    return body + "</article>"


def page(kit):
    initial = kit["states"]["initial"]
    cards = "".join(item(p) for p in initial["tasks"])
    archive = "".join(f'<li>{link(label, p)}</li>' for label,p in kit["evidence"])
    payload = (json.dumps(kit, ensure_ascii=True, sort_keys=True, separators=(",",":"))
               .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))
    script = "const kit = " + payload + ";\n" + (Path(__file__).with_name("rehearsal.js")).read_text("utf-8")
    digest = b64encode(sha256(script.encode("utf-8")).digest()).decode("ascii")
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-{digest}'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>断线后怎么接下一步 | Task Handoff Review</title><style>{CSS}</style></head>
<body><main><header><p class="overline">TASK HANDOFF REVIEW · 课程材料接力演练</p>
<h1>断线了，先看哪部分可信</h1><p class="lead">一位没看过聊天记录的接手者，需要确认哪些已核、哪些还未知、谁能改方向。</p></header>
<p class="notice"><b>这是可操作的离线演练。</b> 控件切换的是这页，用真实本地执行的合成回执说明结果；不会写入台账或启动任务。</p>
<div class="overview"><span class="tag">当前方向</span><h2 id="scope-title" tabindex="-1">{e(initial["goal"])}</h2>
<dl class="matrix"><div><dt>最后可核对</dt><dd id="last-confirmed">{e(initial["confirmed"])}</dd></div>
<div><dt>谁需决定</dt><dd id="decision-owner">{e(initial["owner"])}</dd></div>
<div><dt>可做下一步</dt><dd id="next-step">{e(initial["next"])}</dd></div>
<div><dt>费用与未知</dt><dd id="cost-hint">{e(initial["cost"])}</dd></div></dl>
<p><a id="state-receipt" href="{e(quote(initial["receipt"]))}">查看这一步的真实回执</a></p>
<div class="buttons" id="controls" hidden>
<button type="button" id="handoff" class="primary">核对接力</button>
<button type="button" id="preview" aria-controls="pending-box">预览改为学生版</button>
<button type="button" id="undo" aria-controls="pending-box" hidden>预览撤销</button>
<button type="button" id="reset">重置练习</button></div>
<p class="hint" id="scripts-only" hidden>这页不保存输入；刷新会回到初始演练。不活动的时候，不会显示正在运行或猜测完成比例。</p></div>
<p id="announcement" class="sr-only" role="status" aria-live="polite"></p>
<noscript><p class="notice">浏览器未开启脚本。仍可看下面的文件和终端操作，网页没有改动任何方向。</p></noscript>
<section class="pending" id="pending-box" aria-labelledby="pending-title" hidden><span class="tag">只预览 · 尚未改变方向</span>
<h2 id="pending-title" tabindex="-1"></h2><p id="pending-caption"></p>
<dl class="matrix"><div><dt>可保留</dt><dd id="preserved"></dd></div>
<div><dt>要重做或验收</dt><dd id="reworked"></dd></div></dl>
<p><a id="pending-proof">查看只读预览证据</a></p>
<div class="buttons"><button type="button" id="cancel">取消预览</button><button type="button" class="primary" id="confirm"></button></div></section>
<section class="section"><span class="tag">01 / 分清三件事</span><h2>可以用的、不能信的、还没轮到的</h2>
<div id="steps">{cards}</div><p class="hint" id="branch-caption">{e(initial["branch"])}</p></section>
<section class="section"><span class="tag">02 / 对照来路</span><h2>旧路径和新路径都可查看</h2>
<ul>{archive}</ul></section>
<section class="section"><span class="tag">03 / 真正使用</span><h2>也可以只用终端</h2>
<details><summary>最短复跑、交接与私有资料</summary><p>从可信源码目录运行 <code>python -B examples/demo.py HARMONY_DEMO</code>，
打开新目录的 <code>00-start.html</code>。在真实工作区改变状态，使用终端的显式命令和回执，不要把本页点击当成授权。
公开包不含私有任务账，真实 artefact、收据和整库快照留在所有 Git 仓库之外。</p></details></section>
<footer>作者用虚构材料复跑；没有真人首次接手、恢复成功率、误触率或节省时间的证据。</footer>
</main><script>{script}</script></body></html>"""
