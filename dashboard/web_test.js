// Small DOM substitute for testing the shipped module without sockets or browser installs.
class NodeStub {
  constructor(tag) { this.tag=tag; this.children=[]; this.textContent="" }
  focus() { document.activeElement=this }
  append(...children) { this.children.push(...children) }
  replaceChildren(...children) { this.textContent=""; this.children=children }
  setAttribute(k,v) { this[k]=v }
  getAttribute(k) { return this[k] }
  contains(node) { return this.children.includes(node) }
  get options() { return this.children }
  get selectedIndex() { return this.children.findIndex(o=>o.value===this.value) }
  addEventListener(k,fn) { this[k]=fn }
  find(tag,label) {
    if (this.tag===tag && (!label || this["aria-label"]===label)) return this
    for (const child of this.children) {
      const match = child.find(tag,label)
      if (match) return match
    }
  }
  get text() { return this.textContent+" "+this.children.map(x=>x.text).join(" ") }
  tags(tag) { return Number(this.tag===tag)+this.children.reduce((n,x)=>n+x.tags(tag),0) }
}
const document = {
  querySelector: tag=>new NodeStub(tag),
  createElement: tag=>new NodeStub(tag),
  createElementNS: (_,tag)=>new NodeStub(tag)
}
class AbortController { abort() {} }
function setTimeout() {}
function clearTimeout() {}
const row = {metric:"loss",value:.125,numerator:1,denominator:8,population:"packets",
  dimensions:{condition:"upper",nominal_percent:10},low:.01,high:.4}
function fixture(id,records,kind="measured") {
  return {id,records,evidence_kind:kind,record_count:records.length,status:"available",schema_version:1}
}
const fixtures = {
  security:fixture("security",[{...row,dimensions:{scenario:"<img>"}}],"synthetic"),
  stage_a:fixture("stage_a",[{...row,metric:"delivery"},row]),
  builds:fixture("builds",[{...row,metric:"complete",population:"builds"}]),
  cells:fixture("cells",[row])
}
let offline=false, outcome="pending"
async function fetch(path) {
  return {ok:!offline,json:async()=>path==="/api/catalog" ?
    {schema_version:1,sources:Object.values(fixtures)} : fixtures[path.split("/").pop()]}
}
async function verify() {
  function check(ok,label) { if(!ok) throw Error(label+" "+report.text+" "+statusLine.textContent) }
  try {
    check(source.value==="stage_a" && report.text.includes("1 / 8"),"default")
    check(report.tags("circle")===1 && report.text.includes("1.00% – 40.00%"),"interval")
    source.value="security"
    await source.change()
    check(report.tags("rect")===1 && report.text.includes("<img>") && !report.tags("img"),"synthetic")
    fixtures.security.status="partial"
    await retry.click()
    check(report.text.includes("Partial"),"partial")
    fixtures.security.records=[]
    fixtures.security.status="missing"
    await retry.click()
    check(report.text.includes("Unavailable") && !report.tags("svg"),"missing")
    fixtures.security.status="available"
    await retry.click()
    check(report.text.includes("Empty"),"empty")
    offline=true
    await retry.click()
    check(statusLine.textContent.includes("unavailable") && !retry.disabled,"offline")
    offline=false
    await load("stage_a")
    check(report.tags("circle")===1,"retry")
    const pilot = fixture("pilot",["upper","lower"].map(branch=>({...row,
      dimensions:{trial:"trial-0000",target:"ur",policy:"uniform",branch}})))
    const point = {policy:"uniform",trial:"trial-0000",groups:{bayes:null,vote:"shared"},
      budget:4,branches:{upper:{sent:4,lost:0,mean_delay_ms:0},lower:{sent:0,lost:0}}}
    pilot.checkpoints=[point,{...point,budget:8,branches:{upper:{sent:4,lost:0},lower:{sent:4,lost:1}}}]
    fixtures.pilot=pilot
    await load("pilot")
    function choose(name,value) {
      const select = report.find("select",name)
      select.value = value
      select.change()
    }
    check(report.text.includes("abstained") && report.text.includes("0 ms") &&
      !report.text.includes("Injected target") && !report.text.includes("target ur"),"blind")
    choose("Branch","lower")
    check(report.text.includes("A–L–D–R–B") && report.text.includes("0 sent · loss unknown") &&
      !report.tags("circle") && report.text.includes("Delay unknown"),"zero exposure")
    const slider = report.find("input")
    slider.value="1"
    slider.input()
    check(report.text.includes("1 lost / 4 sent") && report.text.includes("25.00%") &&
      report.tags("circle")===1,"scrub")
    choose("Estimator","vote")
    check(report.text.includes("Inferred group · shared"),"method")
    report.find("button").click()
    check(report.text.includes("Injected target · U–R"),"truth")
    choose("Budget (probes)","4")
    check(slider.value==="0" && !report.tags("circle"),"budget")
    pilot.checkpoints=[]
    await load("pilot")
    check(!report.find("input") && report.text.includes("Summary only") &&
      report.text.includes("1 lost / 8 sent") && !report.text.includes("Injected target"),"missing series")
    fixtures.cells.records.push({...row,dimensions:{condition:"shared",nominal_percent:7}})
    await load("cells")
    choose("Injected condition","shared")
    check(report.text.includes("Both routes") && report.text.includes("7% configured"),"pooled")
    fixtures.replay=fixture("replay",[{...row,metric:"group_hit",value:1,denominator:1,
      dimensions:{policy:"recorded",budget:4,method:"bayes"}}],"measured_replay")
    await load("replay")
    check(report.text.includes("Observed counts unknown") && !report.text.includes("group hit"),"no replay")
    report.find("button").click()
    check(report.text.includes("Evaluation · group hit"),"replay truth")
    outcome="ok"
  } catch(e) { outcome=String(e) }
}

function checkComparison(detail,samples) {
  const panel = comparison(detail)
  const method = panel.find("select","Estimator")
  const metric = panel.find("select","Outcome")
  for (const [m,k,b,p,value] of samples) {
    if (method.value!==m || metric.value!==k) {
      method.value=m
      metric.value=k
      metric.change()
    }
    const line = panel.find("tbody").children.find(r=>r.children[0].textContent===String(b))
    const cell = line.children[["uniform","random","adaptive","recorded"].indexOf(p)+1]
    const rate = x=>(x*100).toFixed(2)+"%"
    const expected = typeof value==="boolean" ? [value?"Hit":"Miss"] :
      [rate(value.rate),"n = "+value.n,rate(value.low)+" – "+rate(value.high)]
    if (!expected.every(t=>cell.text.includes(t))) return [m,k,b,p,cell.text].join(" ")
  }
  if (comparison({...detail,status:"partial"}).tags("table")) return "partial compared"
  const sparse = comparison({...detail,records:detail.records.slice(0,1)})
  if (!sparse.text.includes("Unreported") || !sparse.text.includes("Missing policy"))
    return "missing comparison"
  return "ok"
}

function checkEvidence(data) {
  const empty = offlineEvidence({...data,records:[],test_sessions:undefined})
  if (empty.tags("table") || empty.text.includes("NaN")) return "empty"
  if (data.status!=="available") return "ok"
  const panel = offlineEvidence(data)
  if (data.id==="controls") return panel.text.includes("intent") && panel.tags("table")===1 ? "ok":"controls"
  if (offlineEvidence({...data,status:"partial"}).tags("caption")) return "partial compared"
  if (data.id==="ml" && data.test_sessions && !panel.text.includes(data.test_sessions+" sessions"))
    return "group count"
  const tables = panel.children.filter(n=>n.find("caption"))
  const headings = {coverage:"Coverage",abstain:"Unresolved",correct:"Correct",error:"Error",
    wrong:"Wrong / decisions",common_correct:"Common accuracy",excess:"Excess loss",
    bulk_gap:"Bulk vs probe",application_gap:"Application vs probe"}
  for (const r of data.records) {
    const d = r.dimensions
    const t = tables.find(n=>!d.budget || n.text.toLowerCase().includes(d.budget+" budget"))
    const i = t.find("thead").find("tr").children.findIndex(c=>c.textContent===headings[r.metric])
    const line = t.find("tbody").children.find(n=>n.children[0].textContent===(d.policy??d.scenario))
    const cell = line.children[i]
    if (!cell || !cell.text.includes(count(r.numerator)+" / "+count(r.denominator)) ||
        cell.textContent!==pct(r.numerator/r.denominator)) return r.metric
  }
  return "ok"
}
