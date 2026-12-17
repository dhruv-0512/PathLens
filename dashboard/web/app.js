const names = new Map(Object.entries({
  stage_a: "Stage A qualification", builds: "Build attempts", cells: "Loss cells",
  pilot: "Pilot branches", scores: "Pilot inference", icmp: "ICMP phases",
  replay: "Trace replay", security: "Security cases", ml: "Historical synthetic replay",
  benchmark: "Earlier synthetic benchmark · v6.1", ml_full: "Full ML benchmark · v6.1",
  ml_robust: "ML robustness benchmark · v1",
  controls: "Alarm controls", dev: "Synthetic development", stress: "Synthetic stress", validation: "Synthetic validation"
}))
const source = document.querySelector("#source")
const report = document.querySelector("#report")
const statusLine = document.querySelector("#status")
const title = document.querySelector("#title")
const retry = document.querySelector("#retry")
const count = n => n.toLocaleString("en-US")
const pct = n => (100 * n).toFixed(2) + "%"
const words = s => s.replaceAll("_", " ")
const element = (tag, text = "", cls = "") => {
  const node = document.createElement(tag)
  node.textContent = text
  node.className = cls
  return node
}

function svgNode(tag, attrs) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag)
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value)
  return node
}

function plot(row, synthetic, ceiling=1) {
  const svg = svgNode("svg", {viewBox:"0 0 320 26", role:"img",
    "aria-label":row ? words(row.metric) + " " + pct(row.value) : "Rate scale from zero to "+Math.round(100*ceiling)+" percent"})
  const x = value => 16 + value * 288 / ceiling
  const line = (a, b, y, end, stroke, width=1) =>
    svg.append(svgNode("line", {x1:a, x2:b, y1:y, y2:end, stroke, "stroke-width":width}))
  for (let i=0; i<=4; i++) {
    const at = x(ceiling*i/4)
    if (row) line(at, at, 0, 26, "#dce4ec")
    else {
      const tick = svgNode("text", {x:at, y:18, "text-anchor":i===0?"start":i===4?"end":"middle", fill:"#42556c", "font-size":12})
      tick.textContent = Math.round(i*25*ceiling) + "%"
      svg.append(tick)
    }
  }
  if (!row) return svg
  const color = synthetic ? "#4945bd" : "#00776c"
  const nominal = row.dimensions.nominal_percent
  const y = nominal == null ? 13 : 16
  line(x(0), x(ceiling), y, y, "#dce4ec")
  if (nominal != null) {
    svg.append(svgNode("rect", {x:x(nominal/100)-4,y:1,width:8,height:8,fill:"#42556c"}))
  }
  if (row.low != null && row.high != null) {
    line(x(row.low), x(row.high), y, y, color, 2)
    for (const v of [row.low,row.high]) line(x(v),x(v),y-5,y+5,color,1.5)
  }
  const at = x(row.value)
  svg.append(synthetic
    ? svgNode("rect", {x:at-4,y:y-4,width:8,height:8,fill:color,transform:"rotate(45 "+at+" "+y+")"})
    : svgNode("circle", {cx:at,cy:y,r:nominal==null?4:2.5,fill:color}))
  return svg
}

function tableFor(data, synthetic, selectCell, rowControls) {
  const cells = data.id === "cells"
  const panel = element("section")
  panel.append(element("h2", cells ? "Configured vs measured loss" : data.records[0]?.metric==="loss" && ["pilot","replay"].includes(data.id) ? "Selected branch loss" : names.get(data.id)),
    element("p", (cells ? "■ Configured   ·   " : "") +
      (synthetic ? "◆ " : "● ") + words(data.evidence_kind) +
      "   ·   Whiskers show recorded bounds. — means unreported.", data.evidence_kind))
  const scroll = element("div", "", "scroll")
  scroll.tabIndex = 0
  scroll.setAttribute("role","region")
  scroll.setAttribute("aria-label","Scrollable observations")
  const table = element("table")
  const head = element("thead")
  const tr = element("tr")
  let ceiling = 1
  if (cells) {
    const peak = data.records.reduce((top,r)=>Math.max(top,r.high??r.value,r.dimensions.nominal_percent/100),0)
    ceiling = Math.max(1,Math.ceil(peak*5))/5
    table.className = "lossCells"
  }
  const labels = cells ? ["Condition","Configured","Loss scale","Observed","95% Wilson CI","Lost / n"] :
    ["Dimensions","Metric","Rate scale","Rate","Bounds","Count / n"]
  labels.forEach((label,i) => {
    const th = element("th", label)
    th.scope = "col"
    if (i===2) th.replaceChildren(plot(null,false,ceiling))
    tr.append(th)
  })
  head.append(tr)
  const body = element("tbody")
  for (const row of data.records) {
    const d = row.dimensions
    const dims = Object.entries(d).map(([k,v]) => words(k)+" "+v).join(" · ")
    const bounds = row.low == null || row.high == null ? "—" : pct(row.low)+" – "+pct(row.high)
    const values = [cells ? d.condition : dims || "All", cells ? d.nominal_percent+"%" : words(row.metric),
      "", pct(row.value), bounds, (row.numerator == null ? "—" : count(row.numerator))+
        " / "+count(row.denominator)+" "+words(row.population)]
    const line = element("tr")
    if (selectCell) {
      line.addEventListener("click",()=>selectCell(row))
      line.addEventListener("pointerenter",event=>{
        if (event.buttons===1 && event.pointerType==="mouse") selectCell(row)
      })
    }
    values.forEach((value,i) => {
      const td = element("td",value)
      if (selectCell && i===0) {
        const button = element("button",value)
        button.setAttribute("aria-label","Select "+value+" "+d.nominal_percent+"%")
        button.addEventListener("click",event=>{
          event?.stopPropagation()
          selectCell(row)
        })
        td.replaceChildren(button)
        rowControls.set(row,{button,line})
      }
      if (i===2) td.append(plot(row,synthetic,ceiling))
      line.append(td)
    })
    body.append(line)
  }
  table.append(head,body)
  scroll.append(table)
  panel.append(scroll)
  return panel
}

const routes = {upper:"A–L–U–R–B", lower:"A–L–D–R–B", shared:"Both routes"}
const pairs = {upper:"L–U and U–R", lower:"L–D and D–R", shared:"A–L and R–B"}

function diamond(branch, choose) {
  const map = svgNode("svg", {viewBox:"0 0 420 208", class:"diamond", role:"img",
    "aria-label":"Selected route · "+(routes[branch]??"unknown")+". Use the branch selector to change route."})
  const points = {A:[26,104], L:[104,104], U:[210,26], D:[210,182], R:[316,104], B:[394,104]}
  for (const [a,b,group] of [["A","L","shared"],["R","B","shared"],
    ["L","U","upper"],["U","R","upper"],["L","D","lower"],["D","R","lower"]]) {
    const [x1,y1] = points[a], [x2,y2] = points[b]
    const on = routes[branch] && (group==="shared" || branch===group)
    const edge = svgNode("line",{x1,y1,x2,y2,stroke:on?"#00776c":"#67798e",
      "stroke-width":on?8:3,"stroke-dasharray":on?"none":"7 5"})
    if (choose) edge.addEventListener("click",()=>choose(group))
    map.append(edge)
  }
  for (const [name,[x,y]] of Object.entries(points)) {
    const path = name==="U"?"upper":name==="D"?"lower":null
    const group = svgNode("g",{class:path?"branch":""})
    if (path && choose) group.addEventListener("click",()=>choose(path))
    const label = svgNode("text",{x,y:y+6,"text-anchor":"middle",fill:"white","font-size":18})
    label.textContent = name
    group.append(svgNode("ellipse",{cx:x,cy:y,rx:20,ry:20,
      fill:path && path===branch?"#00776c":"#20344e"}),label)
    map.append(group)
  }
  return map
}

function explorer(data) {
  const cells = data.id==="cells", pilot = data.id==="pilot"
  const panel = element("section"), controls = element("div","","filters")
  const output = element("div"), chart = element("div")
  output.setAttribute("aria-live","polite")
  panel.append(element("h2","Measurement paths"),controls,output,chart)
  function field(name) {
    const label = element("label",name), select = element("select")
    select.setAttribute("aria-label",name)
    label.append(select)
    controls.append(label)
    select.addEventListener("change",refresh)
    return select
  }
  function options(select, values) {
    const list = [...new Set(values)].map(String)
    const before = select.value
    if (select.options.length===list.length && list.every((v,i)=>select.options[i].value===v)) return
    select.replaceChildren(...list.map(value=>{
      const option = element("option",value)
      option.value = value
      return option
    }))
    select.value = list.includes(before) ? before : list[0]
    select.disabled = list.length<2
  }
  const condition = cells || pilot ? field(cells?"Injected condition":"Trial condition") : null
  const policy = cells ? null : field("Policy")
  const branch = cells ? null : field("Branch")
  const budget = field(cells?"Configured loss (%)":"Budget (probes)")
  const method = cells ? null : field("Estimator")
  const slider = element("input")
  slider.type = "range"
  slider.min = "0"
  slider.step = "1"
  const replay = element("label")
  controls.append(replay)
  slider.addEventListener("input",()=>{
    budget.value = budget.options[Number(slider.value)].value
    refresh()
  })
  const truth = element("button","Reveal evaluation truth")
  truth.addEventListener("click",()=>{
    truth.setAttribute("aria-pressed",truth.getAttribute("aria-pressed")==="true"?"false":"true")
    refresh()
  })
  truth.setAttribute("aria-pressed","false")
  if (!cells) controls.append(truth)
  const rows = data.records
  const values = (list,key)=>list.map(r=>r.dimensions[key])
  if (condition) options(condition,values(rows,cells?"condition":"trial"))
  if (cells) panel.append(element("p","Select U, D or a shared end link. Shared cells pool both calibrated paths."))
  if (!cells) {
    options(branch,["upper","lower"])
    options(method,pilot?["bayes","naive","vote"]:values(rows,"method"))
  }
  const rowControls = new Map()
  const brush = element("input")
  brush.setAttribute("aria-label","Brush loss cells")
  if (cells) {
    brush.type = "range"
    brush.min = "0"
    brush.max = String(rows.length-1)
    brush.step = "1"
    brush.disabled = rows.length<2
    const label = element("label","Brush loss cells")
    label.append(brush)
    controls.append(label)
    function selectCell(row) {
      condition.value = row.dimensions.condition
      options(budget,values(rows.filter(r=>r.dimensions.condition===condition.value),"nominal_percent").sort((a,b)=>a-b))
      budget.value = String(row.dimensions.nominal_percent)
      refresh()
    }
    brush.addEventListener("input",()=>selectCell(rows[Number(brush.value)]))
    chart.append(tableFor(data,false,selectCell,rowControls))
  }
  function refresh() {
    let selected = rows
    let series = [], budgets
    if (cells) {
      selected = rows.filter(r=>r.dimensions.condition===condition.value)
      budgets = values(selected,"nominal_percent")
    } else {
      if (pilot) selected = rows.filter(r=>r.dimensions.trial===condition.value)
      options(policy,values(selected,"policy"))
      selected = selected.filter(r=>r.dimensions.policy===policy.value)
      series = (data.checkpoints??[]).filter(s=>s.policy===policy.value && (!pilot || s.trial===condition.value))
      budgets = pilot ? series.map(s=>s.budget) : values(selected,"budget")
    }
    options(budget,budgets.length?budgets.sort((a,b)=>a-b):["Full summary"])
    const point = series.find(s=>s.budget===Number(budget.value))
    replay.hidden = series.length<2 || !point || series.length!==budget.options.length
    if (replay.hidden) replay.replaceChildren()
    if (!replay.hidden) {
      if (!replay.contains(slider)) replay.replaceChildren(element("span","Replay saved checkpoints"),slider)
      slider.max = String(budget.options.length-1)
      slider.value = String(budget.selectedIndex)
      slider.setAttribute("aria-valuetext",budget.value+" probes")
    }
    const route = cells?condition.value:branch.value
    const detail = element("div","","detail")
    detail.append(element("strong","Calibrated path · "+route+" · "+(routes[route]??"unknown")))
    const layout = element("div","","pathview")
    layout.append(diamond(route,path=>{
      const control = cells?condition:branch
      if ([...control.options].some(o=>o.value===path)) {
        control.value = path
        refresh()
      }
    }),detail)
    const table = element("table")
    const header = element("tr")
    for (const name of ["Group","Indistinguishable serial links","On selected route"]) header.append(element("th",name))
    table.append(header)
    for (const [group,links] of Object.entries(pairs)) {
      const tr = element("tr")
      tr.append(element("td",group),element("td",links),
        element("td",group==="shared" || route==="shared" || route===group?"Yes":"No"))
      table.append(tr)
    }
    const scroll = element("div","","scroll")
    scroll.tabIndex = 0
    scroll.setAttribute("role","region")
    scroll.setAttribute("aria-label","Indistinguishable serial links")
    scroll.append(table)
    const links = element("details")
    links.append(element("summary","Indistinguishable serial links"),scroll)
    output.replaceChildren(layout,links)
    let row, delay
    if (!cells) chart.replaceChildren()
    if (cells) {
      row = selected.find(r=>r.dimensions.nominal_percent===Number(budget.value))
      if (row) {
        brush.value = String(rows.indexOf(row))
        brush.setAttribute("aria-valuetext",route+" "+budget.value+"% configured")
      }
      for (const [item,{button,line}] of rowControls) {
        button.setAttribute("aria-pressed",String(item===row))
        line.className = item===row?"selectedCell":""
      }
      detail.append(element("p","Injected target · "+route+" group · "+budget.value+"% configured"),
        element("p","Estimated group · unavailable in qualification"))
    } else {
      const obs = point?.branches[route]
      if (obs?.sent) {
        row = {metric:"loss",dimensions:{branch:route,policy:policy.value,budget:point.budget},
          numerator:obs.lost,denominator:obs.sent,value:obs.lost/obs.sent,population:"packets"}
        delay = obs.mean_delay_ms
      } else if (pilot && !point) {
        const original = selected.find(r=>r.dimensions.branch===route)
        if (original) row = {...original,dimensions:{branch:route,policy:policy.value}}
      }
      const inferred = point?.groups[method.value]
      detail.append(element("p","Inferred group · "+(inferred===null?"abstained":inferred??"unknown")))
      if (!point) detail.append(element("p","Saved checkpoint unavailable. Summary only.","warning"))
      const shown = truth.getAttribute("aria-pressed")==="true"
      truth.textContent = shown?"Hide evaluation truth":"Reveal evaluation truth"
      if (shown && pilot) {
        const target = selected[0].dimensions.target
        detail.append(element("p","Injected target · "+({ur:"U–R",dr:"D–R",shared:"shared"}[target]??"unknown"),"warning"))
      }
      if (shown && !pilot) {
        const hits = selected.filter(r=>r.dimensions.budget===Number(budget.value) && r.dimensions.method===method.value)
        detail.append(element("p","Evaluation · "+(!hits.length?"unknown":hits[0].value?"group hit":"group miss")+
          ". Injected link unavailable.","warning"))
        if (hits.length) chart.append(tableFor({...data,records:hits},false))
      }
    }
    detail.append(element("p",row?count(row.numerator)+" lost / "+count(row.denominator)+" sent · "+pct(row.value):
      point?"0 sent · loss unknown":"Observed counts unknown","measured"),
      element("p",cells?"Exposed packets pooled across builds":delay==null?"Delay unknown":"Mean UDP delay · "+Number(delay.toPrecision(6))+
        " ms (receive timestamp minus send start, received probes only)"))
    if (!cells && row) chart.append(tableFor({...data,records:[row]},false))
  }
  refresh()
  return panel
}

const comparisons = new Map([
  ["scores", "Measured · online pilot"],
  ["dev", "Synthetic · diamond development"],
  ["validation", "Synthetic · held-out validation"],
  ["stress", "Synthetic · two-fault stress"],
  ["replay", "Historical replay"]
])

function comparison(data) {
  const pilot = data.id === "scores"
  const replay = data.id === "replay"
  const panel = element("section")
  panel.append(element("h2", "Strategy comparison · " + comparisons.get(data.id)),
    element("p", pilot ?
      "V1 online pilot. Group accuracy includes abstentions as misses. Each group contains two indistinguishable links. Few trials and no shared-group interventions prevent reliable policy ranking." :
      replay ? "V1 historical replay. Recorded and rescheduled policies reuse one trace. A miss may include abstention. Separate abstentions and trial intervals are unavailable." :
      "Synthetic link ranking. Group accuracy is unavailable. Top-1 counts abstentions as misses. " +
      (data.id === "stress" ? "Finding either fault counts as a hit." :
       data.id === "dev" ? "Serial links share exposure." : "Additional attachment points change link visibility.")),
    element("p", "V2 · No live results in this snapshot. Detection asks whether a fault exists. Conditional localization asks where it is given a fault. These scores cannot measure healthy-control false alarms or compare V1 with V2. Calibration bins are excluded."))
  if (data.status !== "available" || !data.records.length) {
    panel.append(element("p","Comparison unavailable. A complete report with scored outcomes is required.","warning"))
    return panel
  }
  panel.append(element("p","Serial links traversed by exactly the same probes have identical path signatures. More probes on those paths cannot distinguish which link failed. Correct group localization need not identify the exact link."))
  const metrics = pilot ? {correct:"Group accuracy", abstain:"Group abstention",
    exact:"Exact-link accuracy", exact_abstain:"Exact-link abstention"} :
    replay ? {group_hit:"Group hit"} :
    {top1:"Link top-1", top3:"Link top-3", abstain:"Link abstention"}
  const filters = element("div","","filters")
  function field(label, entries) {
    const wrapper = element("label",label)
    const select = element("select")
    select.setAttribute("aria-label",label)
    for (const [value,text] of entries) {
      const option = element("option",text)
      option.value = value
      select.append(option)
    }
    select.value = entries[0][0]
    select.addEventListener("change",render)
    wrapper.append(select)
    filters.append(wrapper)
    return select
  }
  const rows = data.records
  const methods = ["bayes","vote","naive"].filter(m=>rows.some(r=>r.dimensions.method===m))
  const method = field("Estimator",methods.map(m=>[m,m]))
  const metric = field("Outcome",Object.entries(metrics))
  const policies = ["uniform","random","adaptive"]
  if (replay) policies.push("recorded")
  const budgets = [...new Set(rows.map(r=>r.dimensions.budget))].sort((a,b)=>a-b)
  const policyFilter = field("Probe policy",[["all","All policies"],...policies.map(p=>[p,p])])
  const budgetFilter = field("Probe budget",[["all","All budgets"],...budgets.map(b=>[String(b),b+" probes"])])
  const controls = [method,metric,policyFilter,budgetFilter]
  const reset = element("button","Reset comparison")
  filters.append(reset)
  function restore(params) {
    controls.forEach((control,i)=>{
      control.value = Array.from(control.options).find(o=>o.value===params[i])?.value ?? control.options[0].value
    })
    render()
  }
  reset.addEventListener("click",()=>restore([]))
  const scroll = element("div","","scroll")
  scroll.tabIndex = 0
  scroll.setAttribute("role","region")
  scroll.setAttribute("aria-label","Outcomes by probe budget")
  const notice = element("p","","warning")
  notice.setAttribute("role","status")
  panel.append(filters,element("p","Choose one policy to compare estimators. All policies compares schedules for the selected estimator."),element("p",replay ? "Each cell shows one saved outcome (n = 1 trace)." :
    "Rate on a fixed 0–100% scale · 95% Wilson interval · scored trials (n). Policies share trials and budgets reuse prefixes. Never add sample sizes across cells. Intervals describe rates, not paired differences."),
    notice,scroll)
  function render() {
    const state = selection()
    if (state.id===data.id) {
      const changed = controls.some(c=>c.value!==c.options[0].value)
      const suffix = changed ? (state.kind?"/":"//")+controls.map(c=>c.value).join("/") : ""
      globalThis.history?.replaceState(null,"",fragment(data.id,state.kind)+suffix)
    }
    const byMethod = policyFilter.value!=="all"
    const columns = byMethod ? methods : policies
    method.disabled = byMethod
    const table = element("table","","comparison")
    table.append(element("caption",byMethod ? "Estimators · "+policyFilter.value+" policy" : "Probe policies · "+method.value))
    const head = element("thead")
    const header = element("tr")
    for (const name of ["Probes",...columns]) {
      const th = element("th",name)
      th.scope = "col"
      if (!replay && name!=="Probes") th.append(plot(null))
      header.append(th)
    }
    head.append(header)
    const body = element("tbody")
    const index = new Map()
    for (const row of rows) {
      const d = row.dimensions
      if (byMethod ? d.policy!==policyFilter.value : d.method!==method.value) continue
      if (row.population!==(replay?"traces":"trials") || row.unit!=="fraction") continue
      const key = [d.budget,byMethod?d.method:d.policy,row.metric].join("/")
      index.set(key,index.has(key)?null:row)
    }
    let missing = false
    let unequal = false
    for (const budget of budgets) {
      if (budgetFilter.value!=="all" && String(budget)!==budgetFilter.value) continue
      const line = element("tr")
      const label = element("th",String(budget))
      label.scope = "row"
      line.append(label)
      const sizes = new Set()
      for (const column of columns) {
        const prefix = budget+"/"+column+"/"
        const row = index.get(prefix+metric.value)
        const cell = element("td")
        if (!row) {
          missing = true
          cell.textContent = "Unreported"
        } else if (replay) {
          cell.textContent = row.value ? "Hit" : "Miss"
        } else {
          sizes.add(row.denominator)
          cell.append(element("strong",pct(row.value),data.evidence_kind),
            element("span"," · n = "+count(row.denominator)),
            element("div",row.low==null || row.high==null ? "Interval unavailable" : pct(row.low)+" – "+pct(row.high)),
            plot(row,!pilot))
          if (!metric.value.endsWith("abstain")) {
            const abstain = index.get(prefix+(metric.value==="exact"?"exact_abstain":"abstain"))
            cell.append(element("div","Abstention · "+(abstain?.denominator===row.denominator ?
              pct(abstain.value) : "unreported or incompatible")))
          }
        }
        line.append(cell)
      }
      unequal ||= sizes.size>1
      body.append(line)
    }
    notice.textContent = (missing ? "Missing policy or outcome at some budgets. Only compare complete rows. " : "") +
      (unequal ? "Trial counts differ within a budget. Pairing cannot be assumed." : "")
    table.append(head,body)
    scroll.replaceChildren(table)
  }
  restore(selection().id===data.id ? selection().params : [])
  return panel
}

function qualification(audit, builds) {
  const cards = element("div","","cards")
  function validated(data,metric,population) {
    if (data?.status!=="available") return
    return data.records.find(r=>r.metric===metric && r.population===population &&
      Number.isSafeInteger(r.denominator) && r.denominator>0 &&
      Number.isSafeInteger(r.numerator) && r.numerator>=0 && r.numerator<=r.denominator &&
      r.value===r.numerator/r.denominator)
  }
  for (const [row,label,note] of [
    [validated(builds,"complete","builds"),"Complete builds","of recorded attempts"],
    [validated(audit,"loss","exposed_packets"),"Exposed diagnostic loss","lost / exposed"],
    [validated(audit,"unaffected_delivery","healthy_and_unaffected_packets"),
      "Healthy & unaffected delivery","received / sent"]
  ]) {
    const card = element("article")
    const counts = row && count(row.numerator)+" / "+count(row.denominator)
    const buildsCard = row?.population==="builds"
    card.append(element("p",label),element("b",row ? buildsCard ? counts : pct(row.value) : "Unknown"),
      element("p",row && !buildsCard ? counts+" "+note : note))
    cards.append(card)
  }
  const block = validated(audit,"block_absence","calibration_packets")
  report.append(cards,element("p","Intentional path blocks during calibration · "+
    (block ? count(block.numerator)+" absent / "+count(block.denominator)+" sent" : "counts unknown")+
    ". Excluded from diagnostic rates."))
}

async function read(path, signal) {
  const response = await fetch(path,{signal,cache:"no-store",mode:"same-origin",redirect:"error"})
  if (!response.ok) throw Error()
  const data = await response.json()
  if (data.schema_version !== 1) throw Error()
  return data
}

let active
function evidenceTable(caption, headers, rows, detail) {
  const scroll = element("div","","scroll")
  scroll.tabIndex = 0
  scroll.setAttribute("role","region")
  scroll.setAttribute("aria-label",caption)
  const table = element("table","","comparison")
  const head = element("thead"), body = element("tbody")
  const line = element("tr")
  for (const label of headers) {
    const cell = element("th",label)
    cell.scope = "col"
    line.append(cell)
  }
  head.append(line)
  for (const [label,...values] of rows) {
    const tr = element("tr"), name = element("th",label)
    name.scope = "row"
    tr.append(name)
    for (const [i,r] of values.entries()) {
      const td = element("td",typeof r==="string" ? r : "—")
      if (r?.denominator > 0) {
        td.textContent = pct(r.value)
        td.append(element("div",count(r.numerator)+" / "+count(r.denominator)))
      }
      if (detail) {
        const definitions = ["Degradation above baseline on either path",
          "Bulk loss above probe loss on a matched path",
          "Application loss above probe loss on a matched path"]
        const title = label+" · "+headers[i+1]
        const button = element("button","Inspect","heat")
        button.setAttribute("aria-label",title)
        if (r?.denominator>0) button.setAttribute("data-level",String(Math.ceil(r.value*4)))
        button.addEventListener("click",()=>{
          detail.textContent = title+" · "+definitions[i]+". "+(r?.denominator>0 ?
            count(r.numerator)+" / "+count(r.denominator)+" seeds ("+pct(r.value)+")." : "Unreported.")
        })
        td.append(button)
      }
      tr.append(td)
    }
    body.append(tr)
  }
  table.append(element("caption",caption),head,body)
  scroll.append(table)
  return scroll
}

function benchmarkPanel(records) {
  const panel = element("section"), filters = element("div","","filters"), output = element("div")
  panel.append(element("h2","Fresh synthetic · exploratory held-out experiments"),
    element("p","Simulated profiles only. These results do not establish real-world effectiveness. Calibration uses a fixed development cutoff."),
    filters,output)
  const unique = values => [...new Set(values)]
  const variant = d => d.method+" · "+d.policy
  function selector(name,values) {
    const label = element("label",name+" "), select = element("select")
    select.setAttribute("aria-label",name)
    for (const value of unique(values)) {
      const option = element("option",words(value))
      option.value = value
      select.append(option)
    }
    select.value = values[0]
    select.addEventListener("change",render)
    label.append(select)
    filters.append(label)
    return select
  }
  const dims = records.map(r=>r.dimensions)
  const budget = selector("Budget",dims.map(d=>d.budget))
  const stress = selector("Stress case",unique(dims.map(d=>d.condition)).sort((a,b)=>Number(b==="id")-Number(a==="id")))
  const model = selector("Model",dims.map(variant))
  const rate = r => Number.isFinite(r?.value) ? pct(r.value) : "Unreported"
  function render() {
    const rows = records.filter(({dimensions:d})=>d.budget===budget.value && d.condition===stress.value)
    const info = rows[0]?.dimensions
    output.replaceChildren()
    if (!info) return output.append(element("p","Condition unavailable"))
    const get = (name,metric,label,prediction)=>rows.find(({dimensions:d,metric:m})=>
      variant(d)===name && m===metric && d.label===label && d.prediction===prediction)
    const detector = get("statistical · raw","coverage")
    const comparisonRows = unique(rows.map(r=>variant(r.dimensions))).map(name=>{
      const a = get(name,"accuracy"), c = get(name,"coverage")
      return [words(name),String(a?.denominator ?? "Unreported"),String(a?.numerator ?? "Unreported"),
        String(c?.numerator ?? "Unreported"),rate(c),rate(a),rate(get(name,"selective_accuracy")),
        !c || !detector ? "Unreported" : c.value===detector.value ? "Equal rate" : "Unmatched coverage"]
    })
    output.append(element("p",info.outcomes+" outcomes · "+info.sessions+" sessions · ID means in-distribution. Unavailable models: "+words(info.unavailable || "none")),
      evidenceTable("Coverage and accuracy · all models",["Model","Eligible","Correct","Decided","Coverage","Accuracy","Accuracy on decisions","vs statistical"],comparisonRows),
      element("p","Accuracy includes unresolved cases as misses. Decision sets can differ even at equal coverage. Unreported means missing or undefined."))
    const name = model.value
    const matrix = rows.filter(r=>variant(r.dimensions)===name && r.metric==="confusion")
    if (!matrix.length) return output.append(element("p","Model unavailable","warning"))
    const labels = unique(matrix.map(r=>r.dimensions.label))
    const columns = unique(matrix.map(r=>r.dimensions.prediction))
    output.append(evidenceTable(words(name)+" · confusion counts",["Actual / predicted",...columns.map(words)],
      labels.map(y=>[words(y),...columns.map(p=>String(get(name,"confusion",y,p)?.numerator ?? "Unreported"))])),
      evidenceTable("Per-class results",["Class","Support","Precision","Recall","F1"],
        labels.map(y=>[words(y),String(get(name,"recall",y)?.denominator ?? "Unreported"),
          ...["precision","recall","f1"].map(m=>rate(get(name,m,y)))])))
  }
  render()
  return panel
}

function fullMlPanel(records) {
  const panel = element("section"), filters = element("div","","filters"), output = element("div")
  panel.append(element("h2","Synthetic ML benchmark · v6.1 full model set"),
    element("p","Exploratory held-out synthetic results only. Each condition has 20 evaluation sessions and 200 paired cases. Accuracy intervals use 1,000 whole-session bootstrap resamples conditional on the fitted models. Macro-F1 confidence intervals were not included in the artifact."),
    filters,output)
  const unique = values => [...new Set(values)]
  const methodNames = {centroid:"Nearest Centroid", logistic:"Logistic Regression",
    random_forest:"Random Forest", xgboost:"XGBoost", statistical:"Statistical detector"}
  const variantName = d => methodNames[d.method]+" · "+d.policy
  const variants = records.map(r=>variantName(r.dimensions))
  function selector(name,values) {
    const label = element("label",name+" "), select = element("select")
    select.setAttribute("aria-label",name)
    for (const value of unique(values)) {
      const option = element("option",words(value)); option.value=value; select.append(option)
    }
    select.value=values[0]; select.addEventListener("change",render); label.append(select); filters.append(label)
    return select
  }
  const dims = records.map(r=>r.dimensions)
  const budget = selector("Budget",["short","full"])
  const order = ["id","weak","burst","route_mix"]
  const condition = selector("Stress condition",order.filter(x=>unique(dims.map(d=>d.condition)).includes(x)))
  const model = selector("Model variant",variants)
  const display = row => row ? pct(row.value) : "Unreported"
  const ci = row => row?.low != null ? pct(row.low)+"–"+pct(row.high) : "Not provided"
  function render() {
    const rows = records.filter(({dimensions:d})=>d.budget===budget.value && d.condition===condition.value)
    const variant = variantName
    const get = (name,metric,label,prediction)=>rows.find(({dimensions:d,metric:m})=>
      variant(d)===name && m===metric && d.label===label && d.prediction===prediction)
    const summary = unique(rows.map(r=>variant(r.dimensions))).map(name=>{
      const a=get(name,"accuracy"), f=get(name,"macro_f1"), c=get(name,"coverage"), u=get(name,"abstention_rate"), s=get(name,"selective_accuracy")
      return [name,String(a?.denominator??"—"),String(a?.numerator??"—"),display(a),ci(a),display(f),display(c),display(u),display(s)]
    })
    output.replaceChildren(element("p",(budget.value==="short"?"192":"1,536")+
      " measurement outcomes per case · "+condition.value+" · accuracy counts abstentions as errors. The statistical detector has a raw mode only; learned models include raw and development-calibrated modes."),
      evidenceTable("Accuracy, macro F1 and decision coverage",["Model · mode","Eligible","Correct","Accuracy","95% accuracy CI","Macro F1","Coverage","Abstention rate","Accuracy on decisions"],summary),
      element("p","Macro F1 is the unweighted mean over five fault-profile classes. The published aggregate does not contain session-level confusion matrices, so macro-F1 intervals cannot be independently reconstructed from this file."))
    const name=model.value
    const matrix=rows.filter(r=>variant(r.dimensions)===name && r.metric==="confusion")
    if (!matrix.length) return output.append(element("p","Selected model variant unavailable","warning"))
    const labels=unique(matrix.map(r=>r.dimensions.label))
    const columns=unique(matrix.map(r=>r.dimensions.prediction))
    output.append(evidenceTable(name+" · confusion counts",["Actual / predicted",...columns.map(words)],
      labels.map(y=>[words(y),...columns.map(p=>String(get(name,"confusion",y,p)?.numerator??0))])),
      evidenceTable("Per-class scores",["Class","Support","Precision","Recall","F1"],labels.map(y=>[
        words(y),String(get(name,"recall",y)?.denominator??"—"),
        ...["precision","recall","f1"].map(metric=>display(get(name,metric,y)))
      ])))
  }
  render()
  return panel
}

function robustMlPanel(records) {
  const panel=element("section"), filters=element("div","","filters"), output=element("div")
  panel.append(element("h2","Synthetic ML generalization benchmark · v1"),
    element("p","Fresh disjoint synthetic sessions. Results are conditional on the frozen generator and fitted models; intervals resample whole held-out sessions. Statistical, supervised and hybrid outputs use endpoint measurements only. Weak-loss profiles are observable synthetic labels, not intent."),filters,output)
  const unique=values=>[...new Set(values.filter(v=>v!=null))]
  const dims=records.map(r=>r.dimensions)
  const selector=(label,values)=>{
    const wrap=element("label",label+" "),select=element("select")
    select.setAttribute("aria-label",label)
    unique(values).forEach(v=>{const option=element("option",words(v));option.value=v;select.append(option)})
    select.value=values[0];select.addEventListener("change",render);wrap.append(select);filters.append(wrap);return select
  }
  const budget=selector("Budget",["short","full"])
  const condition=selector("Condition",["id_iid","weak_iid","moderate_iid","background_shift","weak_correlated","id_correlated"])
  const methodNames={statistical:"Statistical detector",centroid:"Nearest Centroid",logistic:"Logistic Regression",random_forest:"Random Forest",xgboost:"XGBoost",hybrid:"Hybrid detector"}
  const method=selector("Model",ROBUST_METHODS_ORDER.filter(v=>unique(dims.map(d=>d.method)).includes(v)))
  const regime=selector("Training regime",unique(dims.map(d=>d.regime)))
  const feature=selector("Feature transform",unique(dims.map(d=>d.feature)))
  const policy=selector("Decision policy",unique(dims.map(d=>d.policy)))
  const get=(rows,key)=>rows.find(r=>r.metric===key)
  const fmt=row=>row?pct(row.value):"—"
  const interval=row=>row?.low!=null?pct(row.low)+"–"+pct(row.high):"—"
  function render(){
    const chosen=records.filter(r=>{const d=r.dimensions;return d.budget===budget.value&&d.condition===condition.value&&d.method===method.value&&d.regime===regime.value&&d.feature===feature.value&&d.policy===policy.value})
    const all=records.filter(r=>{const d=r.dimensions;return d.budget===budget.value&&d.condition===condition.value})
    const variants=unique(all.filter(r=>r.metric==="accuracy").map(r=>[r.dimensions.method,r.dimensions.regime,r.dimensions.feature,r.dimensions.policy].join("/")))
    const rows=variants.map(v=>{const [m,g,f,p]=v.split("/");const group=all.filter(r=>{const d=r.dimensions;return d.method===m&&d.regime===g&&d.feature===f&&d.policy===p});const a=get(group,"accuracy"),b=get(group,"balanced_accuracy"),mp=get(group,"macro_precision"),mr=get(group,"macro_recall"),mf=get(group,"macro_f1"),c=get(group,"coverage"),u=get(group,"abstention_rate");return [methodNames[m]+" · "+g+" · "+f+" · "+p,fmt(a),interval(a),fmt(b),fmt(mp),fmt(mr),fmt(mf),interval(mf),fmt(c),fmt(u)]})
    output.replaceChildren(element("p",budget.value+" budget · "+words(condition.value)+" · held-out sessions only. Accuracy includes abstentions as errors."),
      evidenceTable("Generalization comparison",["Model · regime · feature · policy","Accuracy","95% session CI","Balanced accuracy","Macro precision","Macro recall","Macro F1","95% session CI","Coverage","Abstention"],rows))
    const deltas=all.filter(r=>r.metric==="paired_delta"&&r.dimensions.comparison!=="hybrid_vs_statistical"&&["accuracy","macro_f1"].includes(r.dimensions.measure))
    if(deltas.length)output.append(evidenceTable("Paired multi-intensity minus ID-only training",["Learner · features / policy · metric","Difference","95% session CI"],deltas.map(r=>[r.dimensions.comparison+" · "+r.dimensions.contrast+" · "+r.dimensions.measure,pct(r.value),interval(r)])))
    const chosenAccuracy=get(chosen,"accuracy")
    const ci=chosenAccuracy?"95% whole-session CI: "+interval(chosenAccuracy):""
    output.append(element("p",(methodNames[method.value]??method.value)+" · "+words(regime.value)+" · "+words(feature.value)+" · "+words(policy.value)+" · "+ci))
    const matrix=chosen.filter(r=>r.metric==="confusion")
    if(!chosen.length){const fallback=records.find(r=>r.dimensions.budget===budget.value&&r.dimensions.condition===condition.value&&r.dimensions.method===method.value);if(fallback){regime.value=fallback.dimensions.regime;feature.value=fallback.dimensions.feature;policy.value=fallback.dimensions.policy;return render()}output.append(element("p","No result for this selection"));return}
    if(matrix.length){const labels=unique(matrix.map(r=>r.dimensions.label)),pred=unique(matrix.map(r=>r.dimensions.prediction));output.append(evidenceTable("Interactive confusion matrix · row-normalized counts",["Actual / predicted",...pred.map(words)],labels.map(y=>[words(y),...pred.map(p=>{const row=matrix.find(r=>r.dimensions.label===y&&r.dimensions.prediction===p);return row?String(row.numerator)+" ("+pct(row.value)+")":"0"})])))}
    const recalls=chosen.filter(r=>r.metric==="per_class_recall");if(recalls.length)output.append(evidenceTable("Per-class recall",["Class","Recall","95% session CI"],recalls.map(r=>[words(r.dimensions.label),fmt(r),interval(r)])))
    const runtimes=chosen.filter(r=>r.metric.startsWith("runtime_"));if(runtimes.length)output.append(evidenceTable("Measured software overhead",["Component","Microseconds per case"],runtimes.map(r=>[words(r.metric.slice(8)),r.value.toFixed(2)])))
    const fitTimes=records.filter(r=>r.metric.startsWith("fit_")&&r.dimensions.budget===budget.value&&r.dimensions.method===method.value&&r.dimensions.regime===regime.value&&r.dimensions.feature===feature.value)
    if(fitTimes.length)output.append(evidenceTable("Training and preprocessing fit time",["Component","Milliseconds per fitted model"],fitTimes.map(r=>[words(r.metric.slice(4)),r.value.toFixed(2)])))
    const delta=all.filter(r=>r.metric==="paired_delta"&&r.dimensions.comparison==="hybrid_vs_statistical"&&r.dimensions.measure==="accuracy")
    if(delta.length)output.append(evidenceTable("Hybrid minus statistical detector",["Paired difference","95% session CI"],delta.map(r=>[pct(r.value),interval(r)])))
  }
  render();return panel
}

const ROBUST_METHODS_ORDER=["statistical","centroid","logistic","random_forest","xgboost","hybrid"]

function offlineEvidence(data) {
  const panel = element("section")
  const ml = data.id === "ml", controls = data.id === "controls"
  panel.append(element("h2",ml ? "Historical synthetic replay · nearest-centroid vs statistical detector" :
    controls ? "Simulation · discrepancy alarms" : "Synthetic cases · any-path alarms","synthetic"))
  if (ml) {
    panel.append(element("p","Historical test set · "+
      (data.test_sessions ?? "unreported")+" sessions. Cases are grouped within sessions. Draws and budgets overlap. This replay reuses earlier test cases."),
      element("p","Forced centroid always chooses the nearest class. Threshold centroid can abstain based on distance. Its development cutoff targets the statistical detector’s decision count, allowing ties. Test coverage can differ."),
      element("p","Coverage counts decisions. Unresolved cases are abstentions. Correct and error rates use all cases, with abstentions counted as errors. Wrong uses decisions only. Common accuracy uses cases both paired methods decided, a selected subset that does not imply matched coverage. Detector rows reuse cases across pairs."))
  } else {
    panel.append(element("p",controls ?
      "Each rate counts trials with a discrepancy alarm. Recognition is the simulated probability of identifying a probe. TPR and FPR are the report’s positive and false-positive rates. Bounds are marginal Wilson intervals." :
      "Each count is seeds with an alarm on either path / tested seeds. Excess tests general degradation against baseline. Differential treatment compares bulk loss with probes. The application gap compares application loss with probes. Both comparisons use matched paths."),
      element("p","Different route mixes can create a pooled gap even when rates agree within each path. Benign QoS can produce the same pattern as selective loss. Alarms cannot establish intent. Silence does not establish equality or rule out shared degradation."))
  }
  if (!data.records.length) return panel
  if (data.status === "available" && !controls) {
    panel.append(element("p","— means unreported or undefined."))
    if (ml) {
      for (const budget of ["short","full"]) {
        const rows = data.records.filter(r=>r.dimensions.budget===budget)
        if (!rows.length) continue
        const metrics = [["coverage","Coverage"],["abstain","Unresolved"],["correct","Correct"],
          ["error","Error"],["wrong","Wrong / decisions"],["common_correct","Common accuracy"]]
          .filter(([key])=>rows.some(r=>r.metric===key))
        const policies = [...new Set(rows.map(r=>r.dimensions.policy))]
        panel.append(evidenceTable(budget==="short"?"Short budget":"Full budget · reported counts only",
          ["Policy",...metrics.map(m=>m[1])],policies.map(p=>[p,...metrics.map(([key])=>
            rows.find(r=>r.dimensions.policy===p && r.metric===key))])))
      }
    } else {
      const cases = [...new Set(data.records.map(r=>r.dimensions.scenario))]
      const detail = element("p","Inspect a cell for its alarm definition and seed counts.","detail")
      detail.setAttribute("role","status")
      panel.append(element("p","Deeper teal indicates higher alarm frequency in 25 percentage point bands. White means zero. Dashed means missing. Identical loss patterns cannot distinguish benign prioritization from deliberate discrimination because the measurements contain no information about motive."),
        detail,evidenceTable("Alarm frequency by synthetic case · Excess loss measures degradation",
        ["Scenario","Excess loss","Bulk vs probe","Application vs probe"],
        cases.map(s=>[s,...["excess","bulk_gap","application_gap"].map(key=>
          data.records.find(r=>r.dimensions.scenario===s && r.metric===key))]),detail))
    }
  }
  const all = element("details")
  all.open = controls || data.status==="partial"
  all.append(element("summary","Reported observations and rate plots"),tableFor(data,true))
  panel.append(all)
  return panel
}

const kindFilter = document.querySelector("#kind")
const matches = document.querySelector("#matches")
const tools = document.querySelector("#tools")
function selection() {
  const [id,kind,...params] = globalThis.location?.hash.slice(1).split("/") ?? []
  return {id,kind,params:params??[]}
}
function fragment(id,kind) {
  return "#"+id+(kind ? "/"+kind : "")
}
const pages = document.querySelector("#pages")
const menu = document.querySelector("#menu")
const theme = document.querySelector("#theme")
const historyPanel = document.querySelector("#history")
const picker = document.querySelector("#picker")
const sections = [
  ["Overview", ["stage_a","builds"], "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z"],
  ["Paths", ["cells","pilot","icmp"], "M3 12l9-9 9 9-9 9z M3 12h18"],
  ["Inference", ["scores","dev","validation","stress"], "M4 20V4 M4 20h17 M7 15l5-6 4 3 5-8"],
  ["Probe strategies", ["replay"], "M2 12h5l3-9 4 18 3-9h5"],
  ["Security", ["security","controls"], "M12 2l8 3v6q0 7-8 11-8-4-8-11V5z"],
  ["ML", ["ml_robust","ml_full","benchmark","ml"], "M5 5h14v14H5z M9 9h6v6H9z M12 2v3 M12 19v3 M2 12h3 M19 12h3"],
  ["History", ["history"], "M3 11a9 9 0 1 1 2 7 M3 5v6h6 M12 6v6l4 3"]
]
function navigation(items,id) {
  pages.replaceChildren()
  for (const [label,ids,path] of sections) {
    const target = ids.find(key=>key==="history" || items.some(item=>item.id===key))
    if (!target) continue
    const link = element("a")
    link.href = fragment(target,selection().kind)
    if (ids.includes(id)) link.setAttribute("aria-current","page")
    const icon = svgNode("svg",{viewBox:"0 0 24 24",fill:"none",stroke:"currentColor",
      "stroke-width":1.8,"stroke-linejoin":"round","aria-hidden":"true"})
    icon.append(svgNode("path",{d:path}))
    link.append(icon,element("span",label))
    pages.append(link)
  }
}
function expand(open) {
  menu.setAttribute("aria-expanded",String(open))
}
menu.addEventListener("click",()=>expand(menu.getAttribute("aria-expanded")!=="true"))
pages.addEventListener("click",()=>{
  if (menu.getAttribute("aria-expanded")==="true") title.focus()
  expand(false)
})
function dismissMenu(event) {
  if (event.key==="Escape" && menu.getAttribute("aria-expanded")==="true") {
    expand(false)
    menu.focus()
  }
}
menu.addEventListener("keydown",dismissMenu)
pages.addEventListener("keydown",dismissMenu)
function setDark(on) {
  theme.setAttribute("aria-pressed",String(on))
  document.documentElement?.setAttribute("data-theme",on?"dark":"light")
}
try { setDark((localStorage.getItem("pathlens-theme") ?? localStorage.getItem("tomonet-theme"))==="dark") } catch { setDark(false) }
theme.addEventListener("click",()=>{
  const dark = theme.getAttribute("aria-pressed")!=="true"
  setDark(dark)
  try { localStorage.setItem("pathlens-theme",dark?"dark":"light") } catch { /* session only */ }
})
let catalogItems = []
function historyList(items,id) {
  catalogItems = items
  navigation(items,id)
  const kinds = ["", ...new Set(items.map(item=>item.evidence_kind))]
  const kind = kinds.includes(selection().kind) ? selection().kind : ""
  kindFilter.replaceChildren()
  for (const key of kinds) {
    const option = element("option",words(key)||"All evidence")
    option.value = key
    kindFilter.append(option)
  }
  kindFilter.value = kind
  matches.replaceChildren()
  for (const item of items) {
    if (kind && item.evidence_kind!==kind) continue
    const link = element("a",names.get(item.id)+" · "+words(item.evidence_kind)+" · "+item.status)
    if (item.dataset) link.append(element("span"," · "+words(item.dataset)+" · "+words(item.conditions)))
    link.href = fragment(item.id,kind)
    if (item.id===id) link.setAttribute("aria-current","page")
    matches.append(link)
  }
  globalThis.history?.replaceState(null,"",fragment(id,kind)+
    (selection().id===id && comparisons.has(id) && selection().params.length ?
      (kind?"/":"//")+selection().params.join("/") : ""))
}

const meanings = new Map(Object.entries({
  unaffected_delivery:"Received healthy and unaffected diagnostic packets",
  block_absence:"Absent during intentional pre/post calibration blocks",
  delivery:"Received packets including windows with deliberate blocks",
  loss:"Lost packets", stable:"Stable attempts", cleaned:"Cleaned attempts",
  complete:"Completed attempts", exact:"Correct exact link", exact_abstain:"No exact link call",
  group_hit:"Recorded group hit on one reused trace", alarm:"Reported scenario alarm",
  application_gap:"Any path with an application versus probe alarm",
  bulk_gap:"Any path with a bulk versus probe alarm", excess:"Any path with an excess alarm",
  top1:"True link ranked first", top3:"True link among first three",
  coverage:"Decided cases", error:"Incorrect or unresolved cases", wrong:"Incorrect decisions",
  common_correct:"Correct among cases decided by both paired methods"
}))
function reportTools(detail) {
  if (!detail.records.length) return
  const box = element("details")
  const list = element("dl")
  box.append(element("summary","Metric definitions · "+names.get(detail.id)),list)
  const seen = new Set()
  for (const {metric,population} of detail.records) {
    if (seen.has(metric)) continue
    seen.add(metric)
    const call = detail.id==="scores" ? "group" : detail.id==="ml" ? "classification" : "link"
    const meaning = meanings.get(metric) ?? (metric==="correct" ? "Correct "+call :
      metric==="abstain" ? "No "+call+" decision" : words(metric))
    list.append(element("dt",words(metric)),element("dd",meaning+" / "+words(population)))
  }
  tools.append(box)
  if (detail.status!=="available") return
  box.append(element("p","Download all aggregate rows for "+names.get(detail.id)+
    " including any recorded targets or outcomes. Rates are fractions."))
  for (const ext of ["json","csv"]) {
    const link = element("a","Download "+ext.toUpperCase())
    link.href = "/downloads/"+detail.id+"."+ext
    tools.append(link)
  }
}

async function load(selected) {
  active?.abort()
  active = new AbortController()
  const {signal} = active
  const controller = active
  const timeout = setTimeout(() => controller.abort(),15000)
  statusLine.textContent = "Loading snapshot…"
  report.replaceChildren()
  tools.replaceChildren()
  retry.hidden = true
  historyPanel.hidden = true
  picker.hidden = false
  retry.disabled = true
  try {
    const {sources} = await read("/api/catalog",signal)
    const items = sources.filter(s => names.has(s.id))
    const usable = s => s.status === "available" && s.record_count > 0
    const chosen = items.find(s => s.id === selected) ??
      items.find(s => s.id === "stage_a" && usable(s)) ??
      items.find(s => s.id === "cells" && usable(s)) ??
      items.find(s => s.evidence_kind === "measured" && usable(s)) ??
      items.find(usable) ?? items[0]
    if (controller !== active) return
    const browsing = selected==="history"
    const section = sections.find(([,ids])=>ids.includes(chosen?.id))
    source.replaceChildren()
    source.disabled = !chosen
    for (const item of items) {
      if (!section?.[1].includes(item.id)) continue
      const option = element("option",names.get(item.id)+" · "+item.status)
      option.value = item.id
      source.append(option)
    }
    if (!chosen) {
      pages.replaceChildren()
      title.textContent = "Evidence dashboard"
      statusLine.textContent = "Empty catalog. No sources to show."
      return
    }
    source.value = chosen.id
    historyList(items,browsing?"history":chosen.id)
    picker.hidden = browsing
    historyPanel.hidden = !browsing
    if (browsing) {
      title.textContent = "History"
      statusLine.textContent = ""
      return
    }
    title.textContent = names.get(chosen.id)
    const stage = chosen.id === "stage_a"
    const ids = stage ? ["stage_a","builds","cells"] : [chosen.id]
    const results = await Promise.all(ids.map(async id => {
      try {
        const data = await read("/api/experiments/"+id,signal)
        if (data.id !== id || !Array.isArray(data.records)) throw Error()
        return data
      } catch {
        return {id,status:"unavailable",records:[]}
      }
    }))
    if (controller !== active) return
    retry.hidden = results.every(d=>d.status==="available")
    const [detail,builds,cells] = results
    const synthetic = ["synthetic","simulation"].includes(chosen.evidence_kind)
    statusLine.textContent = (synthetic ? "◆ " : "● ")+words(chosen.evidence_kind)+" · "+
      results.map(d => names.get(d.id)+" · "+d.status).join(" · ")
    statusLine.className = chosen.evidence_kind
    for (const d of results) {
      if (d.status !== "available" || !d.records.length) {
        const message = d.status === "partial" ? "Partial report. Only validated rows shown." :
          d.status === "available" ? "Empty report." : "Unavailable. Retry reads the server snapshot."
        report.append(element("p",names.get(d.id)+" — "+message,"warning"))
      }
    }
    reportTools(detail)
    if (stage) qualification(detail,builds)
    const view = stage ? cells : detail
    if (view.id==="ml_robust") {
      if (view.records.length) report.append(robustMlPanel(view.records))
      return
    }
    if (view.id==="ml_full") {
      if (view.records.length) report.append(fullMlPanel(view.records))
      return
    }
    if (view.id==="benchmark") {
      if (view.records.length) report.append(benchmarkPanel(view.records))
      return
    }
    if (["security","controls","ml"].includes(view.id)) {
      report.append(offlineEvidence(view))
      return
    }
    if (comparisons.has(view.id)) {
      const panel = comparison(view)
      if (view.id === "replay") {
        const disclosure = element("details")
        disclosure.append(element("summary","Reveal historical strategy outcomes"),panel)
        if (view.records.length) report.append(explorer(view))
        report.append(disclosure)
        return
      }
      report.append(panel)
      if (view.records.length) {
        const all = element("details")
        all.append(element("summary","All scored observations"),tableFor(view,synthetic))
        report.append(all)
      }
      return
    }
    if (view.id==="cells" && !view.records.length) {
      report.append(element("p","Calibrated path unknown · no loss cells available."))
    }
    if (view.records.length) {
      report.append(["cells","pilot"].includes(view.id) ?
        explorer(view) : tableFor(view,synthetic))

    }
  } catch {
    if (controller === active) {
      report.replaceChildren()
      retry.hidden = false
      statusLine.textContent = "Snapshot unavailable. Check the local server and retry."
    }
  } finally {
    clearTimeout(timeout)
    if (controller === active) retry.disabled = false
  }
}
source.addEventListener("change", () => load(source.value))
retry.addEventListener("click", () => load(selection().id || source.value))
kindFilter.addEventListener("change",()=>{
  const id = historyPanel.hidden ? source.value : "history"
  globalThis.history.replaceState(null,"",fragment(id,kindFilter.value))
  historyList(catalogItems,id)
})
globalThis.addEventListener?.("hashchange",async ()=>{
  await load(selection().id)
  title.focus()
})
load(selection().id)
