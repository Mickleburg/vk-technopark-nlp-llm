const el = id => document.getElementById(id);
const fmt = x => x.toFixed(3).replace(".", ",").replace("-", "−");
const change = x => (x > 0.0005 ? "+" : "") + fmt(Math.abs(x) < 0.0005 ? 0 : x);
const chosen = {top:"Первый в рейтинге",priority:"Высокая ROC-AUC",qwen:"Qwen3",required:"Обязательный шаг",fixed:"По порядку"};
const split = {group:"Новые клиенты",time:"Будущие даты",duplicates:"Дубликаты в одной группе",cv:"Кросс-валидация"};
let url, version = 0;

function statusText(message, style = "") {
  el("status").className = style;
  el("status").textContent = message;
}
function part(parent, tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  parent.append(node);
  return node;
}
function title(r) {
  const list = new Intl.ListFormat("ru").format(r.suspects);
  const test = {time:"На будущих датах",duplicates:"После группировки дубликатов",group:"На новых группах"};
  if (el("case").value === "groups") test.group = "На новых клиентах";
  const what = r.kind === "cv" ? "" : test[r.kind];
  const condition = list && what ? what + " без " + list : list ? "Без " + list : what;
  if (!condition) return "Явных признаков утечки нет";
  if (Math.abs(r.delta) < 0.0005) return condition + " ROC-AUC не изменилась";
  return condition + " ROC-AUC " + (r.delta > 0 ? "снизилась" : "выросла") + " на " + fmt(Math.abs(r.delta));
}
function explain(r) {
  const sample = el("case").value;
  if (sample === "bank" && r.suspects.includes("duration"))
    return "Банк выбирает клиента до звонка. Длительность разговора в этот момент ещё неизвестна.";
  if (sample === "strong")
    return "Это ложная тревога. В этом примере score известен заранее, поэтому его можно оставить.";
  if (sample === "mixed")
    return "Каждый из двух столбцов выдаёт ответ. Если убрать только один, второй по-прежнему позволяет угадать все ответы.";
  if (sample === "groups")
    return "В исходном тесте " + Math.round(100*r.overlap) + "% строк принадлежали клиентам из обучающей выборки. При новом разбиении каждый клиент попадает только в одну выборку.";
  if (r.kind === "time")
    return "Для проверки прогноза мы отложили последние по времени записи. Падение качества может объясняться изменением самих данных.";
  if (r.overlap !== null)
    return "В исходном тесте доля строк из групп, которые встречались при обучении, составила " + Math.round(100*r.overlap) + "%. Теперь группы не пересекаются.";
  if (r.suspects.length)
    return "Проверьте, доступны ли эти данные в момент прогноза. В расчёте мы убрали подозрительные столбцы, исходный файл не меняли.";
  return "Ни один из проверенных признаков не превысил порог. Для окончательной оценки нужна независимая выборка.";
}
function draw(r) {
  const label = r.kind === "group" && el("case").value === "custom" ? "Новые группы" : split[r.kind];
  const results = el("experiments"), after = el("after"), scale = el("scale");
  [results, after, scale].forEach(box => box.replaceChildren());
  const min = Math.min(r.baseline, r.final ?? 1, ...r.trace.map(s => s.auc)) >= 0.5 ? 0.5 : 0;
  const pct = x => (100*(x-min)/(1-min)) + "%";
  el("results").style.setProperty("--axis",pct(r.baseline));
  const ticks = min ? 5 : 4;
  for (let i=0; i<=ticks; i++) {
    const x = min+i*(1-min)/ticks;
    part(scale,"span",x.toLocaleString("ru")).style.left = pct(x);
  }
  function line(container, name, value, source, css = "") {
    const tr = part(container,"div","");
    tr.className = "line " + css;
    part(tr,"span",name);
    const plot = part(tr,"div","");
    plot.className = min ? "plot five" : "plot";
    plot.style.setProperty("--pos",pct(value));
    plot.append(document.createElement("i"));
    part(tr,"span",fmt(value)).title = value.toFixed(6).replace(".",",");
    part(tr,"span",css === "base" ? "—" : change(value-r.baseline));
    part(tr,"span",source);
  }
  line(results,"Исходная модель",r.baseline,"Разбиение 75/25","base");
  for (const step of r.trace) {
    line(results,step.feature === null ? label : "Без " + step.feature,step.auc,
         chosen[step.source],step.flag ? "hit" : "");
  }
  if (r.suspects && (r.suspects.length > 1 || (r.suspects.length && r.kind !== "cv")))
    line(after,"Без " + r.suspects.join(", "),r.final,r.kind === "cv" ? "Вместе" : label,"hit");
  el("cross").hidden = !(r.suspects?.length && r.kind === "cv");
  if (!el("cross").hidden)
    el("cross").textContent = "На трёх разбиениях без " + r.suspects.join(" и ") + " средняя ROC-AUC составила " + fmt(r.joint) + ".";
  el("metadata").replaceChildren();
  part(el("metadata"),"span",r.rows.toLocaleString("ru") + " " + count(r.rows,["строка","строки","строк"]) + ", " + r.features + " " + count(r.features,["признак","признака","признаков"]) + ". Целевой столбец «" + r.target + "».");
  if (r.fits) part(el("metadata"),"span","Extra Trees обучили " + r.fits + " " + count(r.fits,["раз","раза","раз"]) + " за " + r.seconds.toFixed(1).replace(".",",") + " с.");
  el("report").hidden = false;
}
function count(n, forms) {
  const form = new Intl.PluralRules("ru").select(n);
  return forms[form==="one" ? 0 : form==="few" ? 1 : 2];
}
function render(r,saved) {
  statusText(saved ? "Сохранённый результат" : "Проверка завершена");
  el("headline").textContent = title(r);
  el("meaning").textContent = explain(r);
  draw(r);
  el("actions").replaceChildren();
  const picks = r.trace.filter(s=>s.source==="qwen").map(s=>s.feature===null ? "сменить разбиение" : "убрать " + s.feature);
  part(el("actions"),"p",picks.length ? "С учётом уже измеренных значений Qwen3 предложила " + picks.join(", затем ") + "." :
       "В этом запуске порядок определили правила. Qwen3 не выбирала шаги.");
  el("ranking").replaceChildren();
  for (const s of r.ranking) {
    const tr = el("ranking").insertRow();
    for (const value of [s.feature,fmt(s.single),fmt(s.corr)]) tr.insertCell().textContent = value;
  }
  if (url) URL.revokeObjectURL(url);
  url = URL.createObjectURL(new Blob([JSON.stringify(r,null,2)],{type:"application/json"}));
  el("download").href = url;
  el("supplement").hidden = el("download").hidden = false;
}
function reset() {
  el("report").hidden = el("supplement").hidden = el("download").hidden = true;
  for (const d of document.querySelectorAll("details")) d.open = false;
  return ++version;
}
async function check(response) {
  if (response.status === 404) throw Error("Нет сохранённого результата. Запустите проверку.");
  if (response.status >= 500) throw Error("Расчёт прервался. Проверьте данные и наличие модели.");
  if (!response.ok) throw Error((await response.json()).error);
  return response;
}
async function refresh() {
  const key = reset();
  const custom = el("case").value === "custom";
  el("custom").hidden = !custom;
  if (custom || el("mode").value !== "qwen") {
    statusText(custom ? "Выберите CSV и цель с двумя классами. Для проверки разбиения можно указать группу или время." : "Проверим до трёх первых признаков из рейтинга и сменим разбиение. Qwen3 не понадобится.");
    return;
  }
  try {
    const response = await check(await fetch("/reports/" + el("case").value));
    const report = await response.json();
    if (version === key) render(report,true);
  } catch(e) { if (version === key) statusText(e.message); }
}
el("case").onchange = el("mode").onchange = refresh;
el("file").onchange = async () => {
  const key = reset();
  for (const id of ["target","group","time"]) el(id).replaceChildren();
  if (!el("file").files.length) return refresh();
  try {
    const response = await check(await fetch("/columns",{method:"POST",body:new FormData(el("form"))}));
    const data = await response.json();
    if (key !== version) return;
    for (const id of ["target","group","time"]) {
      if (id !== "target") el(id).add(new Option("Не задано",""));
      for (const name of data.columns) el(id).add(new Option(name,name));
    }
    el("target").value = data.columns.at(-1);
    statusText("Целью выбран последний столбец. При необходимости измените его.");
  } catch(e) { if (key === version) statusText(e.message,"error"); }
};
for (const id of ["target","group","time"]) el(id).onchange = () => {
  reset();
  if (id !== "target" && el(id).value) el(id === "group" ? "time" : "group").value = "";
  statusText("Параметры изменились. Запустите проверку.");
};
async function run(values) {
  const response = await check(await fetch("/audit", {
    method:"POST",body:values,headers:{Accept:"application/x-ndjson"}
  }));
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "", current;
  while (true) {
    const {value,done} = await reader.read();
    if (done) throw Error("Сервер прервал расчёт. Запустите проверку ещё раз.");
    const lines = (buffer+value).split("\n");
    buffer = lines.pop();
    for (const line of lines) {
      const event = JSON.parse(line);
      if (event.error) throw Error(event.error);
      if ("final" in event) return render(event,false);
      if ("baseline" in event) current = {...event,trace:[]};
      else current.trace.push(event.step);
      draw(current);
      const n = current.trace.length;
      el("headline").textContent = n === current.budget ? "Считаем итоговую ROC-AUC" : "Эксперимент " + (n+1) + " из " + current.budget;
      el("meaning").textContent = "Сравниваем каждый результат с исходной ROC-AUC " + fmt(current.baseline) + ".";
    }
  }
}
el("form").onsubmit = async event => {
  event.preventDefault();
  reset();
  const form = el("form"), values = new FormData(form);
  if (values.get("case") !== "custom") values.delete("file");
  else if (!values.get("target")) return statusText("Загрузите CSV и выберите целевой столбец.","error");
  for (const field of form.elements) field.disabled = true;
  const start = Date.now();
  const tick = () => statusText("Идёт расчёт, " + Math.floor((Date.now()-start)/1000) + " с","wait");
  tick();
  const timer = setInterval(tick,1000);
  try { await run(values); }
  catch(e) { reset(); statusText(e.message,"error"); }
  finally { clearInterval(timer); for (const field of form.elements) field.disabled = false; }
};
refresh();
