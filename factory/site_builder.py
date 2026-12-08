"""Build a static explorer site (docs/index.html) from the pipeline's real outputs.

Usage:  python -m factory.site_builder        (writes docs/index.html)
The page embeds plan, task packages, validation reports and failure-case evidence,
so it can be hosted on GitHub Pages without running Docker.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_URL = "https://github.com/shaikasadahmed2k23/click-task-factory"


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.exists() else ""


def load_json(p: Path, default=None):
    try:
        return json.loads(read(p))
    except Exception:
        return default


def collect() -> dict:
    summary = load_json(ROOT / "reports" / "summary.json", {})
    tasks = []
    for row in summary.get("tasks", []):
        tid = row["task_id"]
        tdir = ROOT / "tasks" / tid
        tests = sorted((tdir / "tests").glob("test_feature_*.py"))
        val = load_json(ROOT / "reports" / tid / "validation.json", {})
        meta = load_json(ROOT / "generations" / tid / "meta.json", {})
        mut = val.get("mutation", {})
        tasks.append({
            **row,
            "title": meta.get("title", tid),
            "identifiers": meta.get("identifiers", []),
            "instruction": read(tdir / "instruction.md"),
            "patch": read(tdir / "solution" / "solution.patch"),
            "test_name": tests[0].name if tests else "",
            "test_code": read(tests[0]) if tests else "",
            "task_toml": read(tdir / "task.toml"),
            "f2p_ids": load_json(tdir / "tests" / "fail_to_pass.json", []),
            "checks": val.get("checks", {}),
            "survivors": mut.get("survivors", []),
            "models": meta.get("models_used", []),
        })
    return {
        "summary": summary,
        "tasks": tasks,
        "failure_cases": read(ROOT / "reports" / "failure_cases.md"),
        "agent_eval": read(ROOT / "reports" / "agent_eval.md"),
        "repo_url": REPO_URL,
    }


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Click Task Factory | Team Falcon | Innodata AI Hackathon 2026</title>
<script src="https://cdn.jsdelivr.net/npm/marked@12/marked.min.js"></script>
<style>
:root{--ink:#0f1016;--grey:#555b6b;--line:#e3e7ef;--tint:#f3f5fa;--blue:#1e5bd8;--orange:#e87a1e;--green:#178f52;--red:#c4372b;--mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
*{box-sizing:border-box}body{margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif;color:var(--ink);background:#fff;line-height:1.5}
a{color:var(--blue)}header{background:#0f1016;color:#fff;padding:28px 0 24px}
.wrap{max-width:1120px;margin:0 auto;padding:0 24px}
header h1{margin:0 0 6px;font-size:30px}header p{margin:0;color:#c9cedb;max-width:780px}
.badges{margin-top:14px;display:flex;gap:8px;flex-wrap:wrap}.badge{font-size:12px;padding:4px 10px;border-radius:99px;background:#22242e;color:#e6e8ee}
.badge.ok{background:#17402c;color:#7ee2a8}
nav{position:sticky;top:0;background:#fff;border-bottom:1px solid var(--line);z-index:5}
nav .wrap{display:flex;gap:22px;overflow-x:auto}nav a{padding:12px 0;text-decoration:none;color:var(--grey);font-size:14px;white-space:nowrap}nav a:hover{color:var(--ink)}
section{padding:34px 0;border-bottom:1px solid var(--line)}h2{margin:0 0 6px;font-size:22px}.sub{color:var(--grey);margin:0 0 20px;font-size:14px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px}
.stat{background:var(--tint);border-radius:12px;padding:16px}.stat b{display:block;font-size:28px;color:var(--blue)}.stat span{font-size:13px;color:var(--grey)}
.flow{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.step{background:var(--blue);color:#fff;border-radius:10px;padding:10px 14px;font-weight:600;font-size:14px}
.step small{display:block;font-weight:400;font-size:11px;opacity:.85}.step.v{background:var(--orange)}.arr{color:var(--grey)}
table{width:100%;border-collapse:collapse;font-size:14px}th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line)}th{background:var(--tint);font-weight:600}
td.c,th.c{text-align:center}.g{color:var(--green);font-weight:600}.r{color:var(--red);font-weight:600}
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px}.tab{border:1px solid var(--line);background:#fff;border-radius:99px;padding:7px 14px;cursor:pointer;font-size:13px}
.tab.on{background:var(--ink);color:#fff;border-color:var(--ink)}
.panel{border:1px solid var(--line);border-radius:14px;overflow:hidden}.phead{padding:16px 18px;background:var(--tint)}
.phead h3{margin:0 0 4px;font-size:18px}.phead .meta{font-size:13px;color:var(--grey)}
.chk{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}.chk span{font-size:12px;padding:3px 9px;border-radius:99px;background:#e3f4ea;color:#135f38}.chk span.f{background:#fbe3e0;color:#8a2219}
.subtabs{display:flex;border-bottom:1px solid var(--line)}.st{padding:10px 16px;cursor:pointer;font-size:13px;color:var(--grey);border-bottom:2px solid transparent}.st.on{color:var(--ink);border-color:var(--orange)}
.body{padding:18px;max-height:620px;overflow:auto}.md h1{font-size:20px}.md h2{font-size:17px}.md code{background:var(--tint);padding:1px 4px;border-radius:4px;font-family:var(--mono);font-size:12.5px}
.md pre code{background:none;padding:0}pre{background:#0f1016;color:#e6e8ee;padding:14px;border-radius:10px;overflow:auto;font-family:var(--mono);font-size:12.5px;line-height:1.45;margin:0}
.diff .a{color:#7ee2a8}.diff .d{color:#ff9b8f}.diff .h{color:#8fb7ff}
.note{background:#fff7ee;border:1px solid #f6d9b8;border-radius:10px;padding:14px 16px;font-size:14px}
.cmd{font-family:var(--mono);background:var(--tint);padding:2px 6px;border-radius:5px;font-size:13px}
footer{padding:28px 0;color:var(--grey);font-size:13px}
</style></head><body>
<header><div class="wrap">
<h1>Click Task Factory</h1>
<p>An automated pipeline that turns <b>pallets/click 8.5.1</b> into validated <b>Harbor 0.25</b> feature-development tasks for evaluating AI coding agents. Team Falcon, Innodata AI Hackathon 2026, Track 1 (Coding Task Factory).</p>
<div class="badges" id="badges"></div>
</div></header>
<nav><div class="wrap"><a href="#overview">Overview</a><a href="#pipeline">Pipeline</a><a href="#results">Results</a><a href="#tasks">Task explorer</a><a href="#failures">Failure cases</a><a href="#run">Run it</a><a id="repolink" href="#">GitHub repo</a></div></nav>

<section id="overview"><div class="wrap">
<h2>Overview</h2><p class="sub">Numbers below are read from the pipeline's own reports in the repository.</p>
<div class="stats" id="stats"></div>
</div></section>

<section id="pipeline"><div class="wrap">
<h2>Pipeline</h2><p class="sub"><span class="cmd">python -m factory all</span> runs every stage. If a check fails, logs are fed back to the model (self-repair, max 2 retries).</p>
<div class="flow">
<div class="step">analyze<small>AST surface of click</small></div><span class="arr">&rarr;</span>
<div class="step">plan<small>1 task per category</small></div><span class="arr">&rarr;</span>
<div class="step">generate<small>Claude Code headless</small></div><span class="arr">&rarr;</span>
<div class="step">package<small>Harbor layout, auto-prune</small></div><span class="arr">&rarr;</span>
<div class="step v">validate<small>nop / oracle / mutation / novelty / lint</small></div><span class="arr">&rarr;</span>
<div class="step">diversity<small>Jaccard &le; 0.5</small></div><span class="arr">&rarr;</span>
<div class="step">harbor run<small>official nop + oracle</small></div>
</div>
<p class="sub" style="margin-top:18px">Every task is checked in Docker: the untouched repo must score <b>0.0</b>, the reference solution <b>1.0</b>, all <b>2434</b> existing click tests are regression guards (any failure gives 0.0), feature tests that already pass at base are pruned, and mutants of the solution must be caught by the tests.</p>
</div></section>

<section id="results"><div class="wrap">
<h2>Validation results</h2><p class="sub">Native checks run the real <span class="cmd">test.sh</span> in Docker. Harbor columns are the official <span class="cmd">harbor run -a nop / -a oracle</span> rewards.</p>
<div style="overflow-x:auto"><table id="restable"></table></div>
<p class="sub" id="divline" style="margin-top:12px"></p>
</div></section>

<section id="tasks"><div class="wrap">
<h2>Task explorer</h2><p class="sub">Each task is a Harbor package. <b>instruction.md</b> is the only file the AI under evaluation sees.</p>
<div class="tabs" id="tabs"></div><div class="panel" id="panel"></div>
</div></section>

<section id="failures"><div class="wrap">
<h2>Failure-case evidence</h2><p class="sub">Deliberately broken drafts were pushed through the real pipeline to show what each check catches.</p>
<div class="md" id="fail"></div>
</div></section>

<section id="run"><div class="wrap">
<h2>Run it yourself</h2>
<div class="note">The factory needs <b>Docker</b> (every task builds and runs in containers), so it runs locally rather than on a web host. This page is a live view of its real outputs. To reproduce everything with no API key:</div>
<pre style="margin-top:14px" id="runcmd"></pre>
</div></section>
<footer><div class="wrap">Team Falcon &middot; Shaik Asad Ahmed &middot; pipeline code MIT, click is BSD-3-Clause &middot; generated by <span class="cmd">python -m factory.site_builder</span></div></footer>

<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);
const esc=s=>(s||'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const md=s=>window.marked?marked.parse(s||''):'<pre>'+esc(s)+'</pre>';
const T=D.tasks,S=D.summary;
document.getElementById('repolink').href=D.repo_url;
const cost=T.reduce((a,t)=>a+(t.cost_usd||0),0),turns=T.reduce((a,t)=>a+(t.turns||0),0);
const kills=T.map(t=>parseInt((t.mutation.match(/\((\d+)%\)/)||[])[1]||0));
document.getElementById('badges').innerHTML=[
 (S.all_ok?'<span class="badge ok">ALL OK: True</span>':'<span class="badge">ALL OK: False</span>'),
 '<span class="badge">base commit cf19179e (click 8.5.1)</span>','<span class="badge">Harbor 0.25</span>',
 '<span class="badge">Claude Code + Sonnet 5.5</span>'].join('');
document.getElementById('stats').innerHTML=[
 [T.length,'distinct feature tasks'],['2434','regression tests per task'],
 [T.every(t=>t.harbor_nop===0&&t.harbor_oracle===1)?'0.0 / 1.0':'see table','nop / oracle on every task'],
 [Math.min(...kills)+'-'+Math.max(...kills)+'%','mutants killed per task'],
 [S.diversity?S.diversity.max_jaccard:'-','max pairwise Jaccard (limit 0.5)'],
 ['$'+cost.toFixed(2),'total generation cost ('+turns+' turns)']
].map(([b,s])=>`<div class="stat"><b>${b}</b><span>${s}</span></div>`).join('');
const ok=v=>v?'<span class="g">&#10003;</span>':'<span class="r">&#10007;</span>';
const num=(v,e)=>`<span class="${v===e?'g':'r'}">${v.toFixed(1)}</span>`;
document.getElementById('restable').innerHTML='<tr><th>Task</th><th>Category</th><th class="c">F2P</th><th class="c">Native nop / oracle</th><th class="c">Harbor nop / oracle</th><th class="c">Mutation</th><th class="c">Lint</th><th class="c">Novel</th><th class="c">Attempts</th><th class="c">Cost</th></tr>'+
 T.map(t=>`<tr><td><b>${t.task_id}</b></td><td>${t.category}</td><td class="c">${t.f2p}</td><td class="c">${num(t.native_nop,0)} / ${num(t.native_oracle,1)}</td><td class="c">${num(t.harbor_nop,0)} / ${num(t.harbor_oracle,1)}</td><td class="c">${t.mutation}</td><td class="c">${ok(t.lint_clean)}</td><td class="c">${ok(t.novelty)}</td><td class="c">${t.attempts}</td><td class="c">$${(t.cost_usd||0).toFixed(2)}</td></tr>`).join('');
if(S.diversity)document.getElementById('divline').innerHTML=`Diversity: unique categories = <b>${S.diversity.unique_categories}</b>, max pairwise Jaccard of touched (file, function) sets = <b>${S.diversity.max_jaccard}</b> (threshold ${S.diversity.threshold}).`;
const diff=p=>'<pre class="diff">'+esc(p).split('\n').map(l=>l.startsWith('+++')||l.startsWith('---')?`<span class="h">${l}</span>`:l.startsWith('+')?`<span class="a">${l}</span>`:l.startsWith('-')?`<span class="d">${l}</span>`:l.startsWith('@@')?`<span class="h">${l}</span>`:l).join('\n')+'</pre>';
let cur=0,sub='instruction';
function render(){
 document.getElementById('tabs').innerHTML=T.map((t,i)=>`<button class="tab ${i===cur?'on':''}" onclick="cur=${i};render()">${t.task_id}</button>`).join('');
 const t=T[cur];
 const checks=Object.entries(t.checks||{}).map(([k,v])=>`<span class="${v?'':'f'}">${v?'&#10003;':'&#10007;'} ${k.replace(/_/g,' ')}</span>`).join('');
 const surv=(t.survivors||[]).map(s=>`${s.file}:${s.line}  ${s.desc}`).join('\n')||'none';
 const subs={instruction:['instruction.md',`<div class="md">${md(t.instruction)}</div>`],
  patch:['solution.patch (oracle)',diff(t.patch)],
  tests:[t.test_name,`<pre>${esc(t.test_code)}</pre>`],
  f2p:['fail_to_pass.json',`<pre>${esc(JSON.stringify(t.f2p_ids,null,1))}</pre><p class="sub" style="margin-top:10px">pass_to_pass.json lists all 2434 existing click tests.</p>`],
  toml:['task.toml',`<pre>${esc(t.task_toml)}</pre>`],
  mut:['mutation survivors',`<p class="sub">${t.mutation} mutants killed. Surviving mutants (analysis in TECHNICAL.md, section 7; some are real test gaps):</p><pre>${esc(surv)}</pre>`]};
 document.getElementById('panel').innerHTML=`<div class="phead"><h3>${esc(t.title)}</h3><div class="meta">category: <b>${t.category}</b> &middot; new identifiers: <b>${(t.identifiers||[]).join(', ')}</b> &middot; generated by ${t.models.join(' + ')} in ${t.turns} turns ($${(t.cost_usd||0).toFixed(2)})</div><div class="chk">${checks}</div></div>
 <div class="subtabs">${Object.entries(subs).map(([k,[n]])=>`<div class="st ${k===sub?'on':''}" onclick="sub='${k}';render()">${n}</div>`).join('')}</div>
 <div class="body">${subs[sub][1]}</div>`;
}
render();
document.getElementById('fail').innerHTML=md(D.failure_cases);
document.getElementById('runcmd').textContent=`git clone ${D.repo_url}
cd click-task-factory
python -m venv .venv && .venv/bin/pip install "harbor==0.25.*"   # Windows: .venv\\Scripts\\
.venv/bin/python -m factory all --backend replay                 # needs Docker running
# expected: 5 tasks, nop 0.0 / oracle 1.0 each, diversity OK, ALL OK: True`;
</script></body></html>
"""


def main() -> None:
    data = json.dumps(collect(), ensure_ascii=False).replace("</", "<\\/")
    out = ROOT / "docs" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(PAGE.replace("__DATA__", data), encoding="utf-8", newline="\n")
    (ROOT / "docs" / ".nojekyll").write_text("", encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
