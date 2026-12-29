const el = (id) => document.getElementById(id)
const stages = [
  "Dataset",
  "Eksplorasi",
  "Preprocessing",
  "Model & evaluasi",
  "Hasil",
]
const icons = ["▦", "◒", "≋", "◇", "↗"]
const roleNames = {
  numeric: "Numerik",
  categorical: "Kategorikal",
  date: "Tanggal",
  text: "Teks",
  mixed: "Campuran",
  empty: "Kosong",
}
const tasks = {
  none: "Tanpa model",
  classification: "Klasifikasi",
  regression: "Regresi",
  clustering: "Clustering",
}
const defaults = {
  impute: "median",
  clip: "keep",
  transform: "keep",
  scale: "standard",
  category_fill: "mode",
  encoding: "onehot",
  dates: "calendar",
  text: "length",
}
let catalog, dataset, recipe, source, result
let featurePool = []
let stage = 0,
  revision = 0,
  locked = false,
  checked = false,
  timer

function node(tag, label, cls) {
  const item = document.createElement(tag)
  if (label !== undefined) item.textContent = label
  if (cls) item.className = cls
  return item
}
function note(text = "") {
  el("notice").textContent = text
}
async function request(url, options) {
  const response = await fetch(url, options)
  const data = await response.json()
  if (!response.ok) throw Error(data.error || "Permintaan gagal.")
  return data
}
function postRecipe(path) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ dataset: dataset.id, recipe }),
  })
}
function field(container, title, entries, value, change, id) {
  const label = node("label", title)
  const select = node("select")
  if (id) select.id = id
  for (const [key, text, reason] of entries) {
    const option = node("option", text + (reason ? " — " + reason : ""))
    option.value = key
    option.disabled = Boolean(reason)
    select.append(option)
  }
  select.value = value
  select.onchange = () => change(select.value)
  label.append(select)
  container.append(label)
  return select
}
function table(headers, rows) {
  const wrap = node("div", undefined, "table-wrap"),
    table = node("table")
  const header = table.createTHead().insertRow()
  headers.forEach((text) => header.append(node("th", text)))
  const body = table.createTBody()
  rows.forEach((values) => {
    const row = body.insertRow()
    values.forEach((value) => {
      const cell = row.insertCell()
      if (value instanceof Node) cell.append(value)
      else cell.textContent = value ?? "—"
    })
  })
  wrap.append(table)
  return wrap
}
function role(name) {
  return Object.hasOwn(recipe.roles, name)
    ? recipe.roles[name]
    : dataset.columns.find((c) => c.name === name)?.type
}
function withRole(type) {
  return dataset.columns.filter((c) => role(c.name) === type).map((c) => c.name)
}
function targetOptions(task) {
  return dataset.columns.filter((c) =>
    task === "regression"
      ? role(c.name) === "numeric" && c.valid >= 4 && c.unique > 1
      : role(c.name) === "categorical" &&
        c.unique >= 2 &&
        c.unique <= 50 &&
        c.min_class >= 2,
  )
}
function evalOptions() {
  const target = dataset.columns.find((c) => c.name === recipe.target)
  return [
    ["holdout20", "Holdout 80/20"],
    ["holdout30", "Holdout 70/30"],
    ["cv3", "Cross-validation 3 fold"],
    ["cv5", "Cross-validation 5 fold"],
  ].map(([key, label]) => {
    const folds = key === "cv3" ? 3 : 5
    const test = Math.max(
      2,
      Math.ceil(((target?.valid || 0) * Number(key.slice(-2))) / 100),
    )
    let valid = Boolean(target)
    if (target)
      valid = key.startsWith("cv")
        ? target.valid >= folds &&
          (recipe.task !== "classification" || target.min_class >= folds)
        : recipe.task !== "classification" ||
          (test >= target.unique && target.valid - test >= target.unique)
    return [key, label, valid ? "" : "Data tidak cukup"]
  })
}
function possible(kind) {
  const needs = catalog.charts[kind].axes
  if (needs[0] === "numeric2") return withRole("numeric").length >= 2
  return needs.every(
    (type) => withRole(type).length >= needs.filter((t) => t === type).length,
  )
}
function fresh() {
  const selected = dataset.columns
    .filter((c) => !c.semantic && !["empty", "mixed"].includes(c.type))
    .map((c) => c.name)
  return {
    version: 1,
    roles: {},
    features: selected.length ? selected : dataset.columns.map((c) => c.name),
    deduplicate: false,
    complete_rows: false,
    filters: [],
    comparisons: [],
    parameters: {},
    column_options: {},
    reduction: "keep",
    preprocessing: { ...defaults },
    charts: [],
    task: "none",
    target: null,
    model: null,
    evaluation: "holdout20",
    k: 3,
  }
}
function align() {
  if (["regression", "classification"].includes(recipe.task)) {
    const eligible = targetOptions(recipe.task)
    if (!eligible.length) recipe.task = "none"
    else if (!eligible.some((c) => c.name === recipe.target))
      recipe.target = eligible[0].name
  }
  if (!["classification", "regression"].includes(recipe.task))
    recipe.target = null
  recipe.features = featurePool.filter((name) => name !== recipe.target)
  recipe.column_options = Object.fromEntries(
    Object.entries(recipe.column_options ?? {}).filter(([key]) =>
      recipe.features.includes(key),
    ),
  )
  if (recipe.task === "none") {
    recipe.model = null
    recipe.parameters = {}
  } else if (!Object.hasOwn(catalog.models[recipe.task], recipe.model))
    recipe.model = Object.keys(catalog.models[recipe.task])[0]
  recipe.comparisons = (recipe.comparisons ?? []).filter(
    (key) =>
      recipe.task !== "none" &&
      key !== recipe.model &&
      Object.hasOwn(catalog.models[recipe.task], key),
  )
  if (
    recipe.target &&
    !evalOptions().some(
      ([key, , reason]) => key === recipe.evaluation && !reason,
    )
  )
    recipe.evaluation =
      evalOptions().find(([, , reason]) => !reason)?.[0] ?? "holdout20"
  for (const [key, entry] of Object.entries(catalog.prep))
    if (!recipe.features.some((name) => role(name) === entry.role))
      recipe.preprocessing[key] = "keep"
}
function buttons() {
  el("execute").disabled = locked || !checked
  el("next").disabled = locked || !dataset || stage >= 3
  el("load").disabled = locked || !dataset
  el("save").disabled = locked || !dataset
  for (const id of ["choose", "iris", "diabetes", "sheet", "sep"])
    el(id).disabled = locked
  for (const name of ["pane1", "pane2", "pane3", "schema"])
    el(name).inert = locked
}
function sidebar() {
  const summaries = [
    dataset?.name || "CSV atau Excel",
    recipe ? recipe.charts.length + " grafik" : "Statistik dan grafik",
    recipe ? recipe.features.length + " fitur" : "Transformasi kolom",
    tasks[recipe?.task] || "Pilih tugas",
    result ? "Laporan tersedia" : "Laporan dan unduhan",
  ]
  el("steps").replaceChildren()
  stages.forEach((label, index) => {
    const item = node(
      "button",
      undefined,
      "step" + (index === stage ? " selected" : ""),
    )
    item.disabled = locked || (!dataset && index > 0)
    item.setAttribute("aria-current", index === stage ? "step" : "false")
    item.append(node("span", icons[index], "step-index"))
    const text = node("span")
    text.append(node("strong", label), node("small", summaries[index]))
    item.append(text)
    item.onclick = () => go(index)
    el("steps").append(item)
  })
}
function go(index) {
  stage = index
  for (let i = 0; i < 5; i++) el("pane" + i).hidden = i !== index
  sidebar()
  buttons()
}
function invalidate() {
  const current = ++revision
  checked = false
  result = null
  showResult()
  clearTimeout(timer)
  el("checkTitle").textContent = "Memeriksa workflow"
  el("checkText").textContent = "Memeriksa tipe, fitur, dan jumlah baris."
  buttons()
  timer = setTimeout(async () => {
    try {
      const data = await postRecipe("/api/check")
      if (current !== revision) return
      checked = true
      el("checkTitle").textContent = "Workflow siap dijalankan"
      el("checkText").textContent =
        data.rows +
        " baris setelah seleksi · " +
        recipe.features.length +
        " fitur masukan."
    } catch (error) {
      if (current !== revision) return
      el("checkTitle").textContent = "Periksa konfigurasi"
      el("checkText").textContent = error.message
    }
    buttons()
  }, 180)
}
function refresh() {
  align()
  renderSchema()
  renderFilters()
  renderCharts()
  renderPrep()
  renderModel()
  invalidate()
  sidebar()
}
function renderSchema() {
  const box = el("schema")
  box.replaceChildren(node("h3", "Skema kolom"))
  const rows = dataset.columns.map((c) => {
    const select = node("select")
    select.setAttribute("aria-label", "Tipe " + c.name)
    for (const [key, label] of Object.entries(roleNames)) {
      const opt = node(
        "option",
        label + (key === c.type ? " · terdeteksi" : ""),
      )
      opt.value = key
      opt.disabled =
        (key === "empty" && c.valid > 0) ||
        (["mixed", "empty"].includes(key) && key !== c.type)
      select.append(opt)
    }
    select.value = role(c.name)
    select.onchange = () => {
      recipe.roles = { ...recipe.roles, [c.name]: select.value }
      delete recipe.column_options[c.name]
      recipe.charts = recipe.charts.filter(
        (s) =>
          possible(s.kind) &&
          s.columns.every((n, i) => role(n) === catalog.charts[s.kind].axes[i]),
      )
      refresh()
    }
    return [c.name, select, c.unique, c.missing]
  })
  box.append(table(["Kolom", "Tipe analisis", "Unik", "Kosong"], rows))
  const details = node("details")
  details.append(
    node("summary", "Pratinjau data sumber"),
    table(
      dataset.columns.map((c) => c.name),
      dataset.preview,
    ),
  )
  box.append(details)
}
let filterColumn = "",
  filterMethod = "equal",
  filterValue = ""
function renderFilters() {
  el("filterPanel").hidden = false
  const box = el("filterFields")
  box.replaceChildren()
  const names = dataset.columns.map((c) => c.name)
  if (!names.includes(filterColumn)) filterColumn = names[0]
  field(
    box,
    "Kolom filter",
    names.map((name) => [name, name]),
    filterColumn,
    (name) => {
      filterColumn = name
      filterValue = ""
      renderFilters()
    },
    "filterColumn",
  )
  const methods = Object.entries(catalog.filters).filter(([, item]) =>
    item.roles.includes(role(filterColumn)),
  )
  if (!methods.some(([key]) => key === filterMethod))
    filterMethod = methods[0][0]
  field(
    box,
    "Kondisi",
    methods.map(([key, item]) => [key, item.label]),
    filterMethod,
    (key) => {
      filterMethod = key
      renderFilters()
    },
    "filterMethod",
  )
  if (!["missing", "present"].includes(filterMethod)) {
    const label = node("label", "Nilai pembanding"),
      input = node("input")
    input.id = "filterValue"
    input.type =
      role(filterColumn) === "numeric"
        ? "number"
        : role(filterColumn) === "date"
          ? "date"
          : "text"
    input.value = filterValue
    input.oninput = () => (filterValue = input.value)
    label.append(input)
    box.append(label)
  }
  el("addFilter").disabled = recipe.filters.length >= 12
  el("filterList").replaceChildren()
  recipe.filters.forEach((rule, i) => {
    const row = node("div", undefined, "plot-row"),
      remove = node("button", "Hapus", "mini")
    row.append(
      node("strong", rule.column),
      node(
        "span",
        catalog.filters[rule.method].label + " " + (rule.value || ""),
      ),
      remove,
    )
    remove.onclick = () => {
      recipe.filters.splice(i, 1)
      refresh()
    }
    el("filterList").append(row)
  })
}
el("addFilter").onclick = () => {
  if (!["missing", "present"].includes(filterMethod) && !filterValue) {
    note("Isi nilai pembanding.")
    return
  }
  recipe.filters.push({
    column: filterColumn,
    method: filterMethod,
    value: filterValue,
  })
  note("")
  refresh()
}
let chartKind = "histogram",
  chartCols = []
function renderCharts() {
  const box = el("plotFields")
  box.replaceChildren()
  if (!possible(chartKind)) chartKind = "missing"
  field(
    box,
    "Visualisasi",
    Object.entries(catalog.charts).map(([key, c]) => [
      key,
      c.label,
      possible(key) ? "" : "Tipe kolom tidak tersedia",
    ]),
    chartKind,
    (k) => {
      chartKind = k
      chartCols = []
      renderCharts()
    },
    "chartKind",
  )
  const axes = catalog.charts[chartKind].axes.filter((a) => a !== "numeric2")
  chartCols = chartCols.slice(0, axes.length)
  axes.forEach((type, i) => {
    const names = withRole(type).filter(
      (n) => !chartCols.slice(0, i).includes(n),
    )
    if (!names.includes(chartCols[i])) chartCols[i] = names[0]
    field(
      box,
      "Kolom " + (i + 1),
      names.map((n) => [n, n]),
      chartCols[i],
      (n) => {
        chartCols[i] = n
        renderCharts()
      },
    )
  })
  el("plotList").replaceChildren()
  recipe.charts.forEach((spec, i) => {
    const row = node("div", undefined, "plot-row"),
      remove = node("button", "Hapus", "mini")
    remove.onclick = () => {
      recipe.charts.splice(i, 1)
      refresh()
    }
    row.append(
      node("strong", catalog.charts[spec.kind].label),
      node("span", spec.columns.join(" / ")),
      remove,
    )
    el("plotList").append(row)
  })
  el("addPlot").disabled = recipe.charts.length >= 12
}
let customColumn = ""
function renderCustom() {
  const box = el("custom")
  box.replaceChildren()
  if (!recipe.features.includes(customColumn)) customColumn = recipe.features[0]
  if (!customColumn) return
  field(
    box,
    "Fitur",
    recipe.features.map((n) => [n, n]),
    customColumn,
    (n) => {
      customColumn = n
      renderCustom()
    },
    "customColumn",
  )
  for (const [key, spec] of Object.entries(catalog.prep)) {
    if (role(customColumn) !== spec.role) continue
    const current = Object.hasOwn(recipe.column_options, customColumn)
      ? recipe.column_options[customColumn]
      : {}
    field(
      box,
      spec.label,
      [["inherit", "Ikuti pengaturan umum"], ...Object.entries(spec.choices)],
      current[key] ?? "inherit",
      (value) => {
        const updated = { ...current }
        if (value === "inherit") delete updated[key]
        else updated[key] = value
        recipe.column_options = {
          ...recipe.column_options,
          [customColumn]: updated,
        }
        refresh()
      },
      "custom-" + key,
    )
  }
}
function renderPrep() {
  el("features").replaceChildren()
  for (const c of dataset.columns) {
    const label = node("label"),
      input = node("input")
    input.type = "checkbox"
    input.checked = recipe.features.includes(c.name)
    input.disabled = c.name === recipe.target
    input.onchange = () => {
      featurePool = featurePool.filter((n) => n !== c.name)
      if (input.checked) featurePool.push(c.name)
      refresh()
    }
    label.append(
      input,
      document.createTextNode(
        c.name + (c.name === recipe.target ? " · target" : ""),
      ),
    )
    el("features").append(label)
  }
  renderCustom()
  const reduce = el("reduction")
  reduce.replaceChildren()
  const numericOutput = recipe.features.every((name) => {
    const type = role(name)
    const key = { categorical: "encoding", text: "text", date: "dates" }[type]
    const custom = Object.hasOwn(recipe.column_options, name)
      ? recipe.column_options[name]
      : {}
    return (
      type === "numeric" ||
      (key && (custom[key] ?? recipe.preprocessing[key] ?? "keep") !== "keep")
    )
  })
  if (!numericOutput) recipe.reduction = "keep"
  field(
    reduce,
    "Reduksi dimensi",
    [
      ["keep", "Pertahankan fitur"],
      ["pca2", "PCA · 2 komponen", numericOutput ? "" : "Fitur belum numerik"],
      [
        "pca95",
        "PCA · 95% varians",
        numericOutput ? "" : "Fitur belum numerik",
      ],
    ],
    recipe.reduction,
    (value) => {
      recipe.reduction = value
      refresh()
    },
    "reductionMethod",
  )
  el("dedup").checked = recipe.deduplicate
  el("dropna").checked = recipe.complete_rows
  el("prep").replaceChildren()
  for (const [key, spec] of Object.entries(catalog.prep)) {
    const select = field(
      el("prep"),
      spec.label,
      Object.entries(spec.choices),
      recipe.preprocessing[key],
      (v) => {
        recipe.preprocessing[key] = v
        refresh()
      },
      "prep-" + key,
    )
    if (!recipe.features.some((n) => role(n) === spec.role)) {
      select.disabled = true
      select.parentElement.className = "inactive"
      select.parentElement.append(
        node(
          "small",
          "Memerlukan fitur " + roleNames[spec.role].toLowerCase() + ".",
        ),
      )
    }
  }
}
function renderModel() {
  const box = el("modelFields")
  box.replaceChildren()
  field(
    box,
    "Tugas",
    Object.entries(tasks).map(([key, label]) => [
      key,
      label,
      ["classification", "regression"].includes(key) &&
      !targetOptions(key).length
        ? "Target sesuai belum tersedia"
        : key === "clustering" && dataset.rows < 3
          ? "Perlu 3 baris"
          : "",
    ]),
    recipe.task,
    (key) => {
      recipe.task = key
      recipe.target = null
      recipe.parameters = {}
      recipe.comparisons = []
      refresh()
    },
    "task",
  )
  if (recipe.target)
    field(
      box,
      "Target",
      targetOptions(recipe.task).map((c) => [c.name, c.name]),
      recipe.target,
      (name) => {
        recipe.target = name
        refresh()
      },
      "target",
    )
  if (recipe.task !== "none")
    field(
      box,
      "Algoritme",
      Object.entries(catalog.models[recipe.task]),
      recipe.model,
      (name) => {
        recipe.model = name
        recipe.parameters = {}
        refresh()
      },
      "model",
    )
  if (recipe.target)
    field(
      box,
      "Evaluasi",
      evalOptions(),
      recipe.evaluation,
      (key) => {
        recipe.evaluation = key
        refresh()
      },
      "evaluation",
    )
  if (
    recipe.task === "clustering" &&
    [recipe.model, ...recipe.comparisons].some((key) => key !== "dbscan")
  ) {
    const label = node("label", "Jumlah cluster"),
      input = node("input")
    input.type = "number"
    input.min = 2
    input.max = dataset.rows - 1
    input.value = recipe.k
    input.onchange = () => {
      recipe.k = Number(input.value)
      refresh()
    }
    label.append(input)
    box.append(label)
  }
  for (const key of catalog.model_parameters[recipe.model] || []) {
    const [title, defaultValue, min, max, step] = catalog.parameters[key]
    const label = node("label", title),
      input = node("input")
    input.type = "number"
    input.min = min
    input.max = max
    input.step = step
    input.placeholder =
      key === "max_depth" ? "Default algoritme" : String(defaultValue)
    input.value = recipe.parameters?.[key] ?? ""
    input.onchange = () => {
      recipe.parameters ??= {}
      if (input.value === "") delete recipe.parameters[key]
      else recipe.parameters[key] = Number(input.value)
      refresh()
    }
    label.append(input)
    box.append(label)
  }
  const compare = el("compare")
  compare.replaceChildren()
  if (recipe.task !== "none") {
    compare.append(
      node("h3", "Bandingkan model"),
      node(
        "small",
        "Pilih hingga tiga pembanding dengan data dan strategi evaluasi yang sama.",
      ),
    )
    const chips = node("div", undefined, "chips")
    for (const [key, title] of Object.entries(catalog.models[recipe.task])) {
      if (key === recipe.model) continue
      const label = node("label"),
        input = node("input")
      input.type = "checkbox"
      input.checked = recipe.comparisons.includes(key)
      input.disabled = !input.checked && recipe.comparisons.length >= 3
      input.onchange = () => {
        recipe.comparisons = recipe.comparisons.filter((value) => value !== key)
        if (input.checked) recipe.comparisons.push(key)
        refresh()
      }
      label.append(input, document.createTextNode(title))
      chips.append(label)
    }
    compare.append(chips)
  }
  el("modelNote").textContent = recipe.target
    ? "Target dikeluarkan dari fitur. Imputasi, encoding, dan penskalaan dipelajari dari data latih pada setiap split."
    : recipe.task === "clustering"
      ? "Evaluasi cluster mencakup silhouette, Davies–Bouldin, dan proyeksi visual."
      : "Workflow menghasilkan data hasil preprocessing dan grafik EDA yang dipilih."
}
function showResult() {
  const box = el("resultBody")
  box.replaceChildren()
  el("zip").hidden = !result
  el("resultHint").textContent = result
    ? result.input +
      " · " +
      result.processed_rows +
      " baris · " +
      result.processed_columns +
      " kolom hasil"
    : "Jalankan workflow untuk melihat statistik, grafik, dan hasil transformasi."
  if (!result) return
  const base = "/workflow-results/" + result.id + "/"
  el("zip").href = base + "workflow.zip"
  if (Object.keys(result.metrics).length) {
    box.append(
      node("h3", "Evaluasi · " + result.assessed_rows + " baris"),
      table(
        ["Metrik", "Nilai"],
        Object.entries(result.metrics).map(([k, v]) => [
          k,
          v == null ? "Tidak terdefinisi" : Number(v.toFixed(4)),
        ]),
      ),
    )
  }
  if (result.comparisons.length) {
    const keys = Object.keys(result.metrics)
    const rows = [
      { model: result.model, metrics: result.metrics },
      ...result.comparisons,
    ].map((entry) => [
      catalog.models[result.task][entry.model],
      ...keys.map((key) =>
        entry.metrics[key] == null
          ? "—"
          : Number(entry.metrics[key].toFixed(4)),
      ),
    ])
    box.append(
      node("h3", "Perbandingan model"),
      table(["Algoritme", ...keys], rows),
    )
  }
  for (const [file, label] of result.charts) {
    const detail = node("details")
    detail.open = result.charts.length <= 3
    const image = node("img")
    image.src = base + file
    image.alt = label
    image.loading = "lazy"
    detail.append(node("summary", label), image)
    box.append(detail)
  }
  box.append(
    node("h3", "Data hasil preprocessing"),
    table(result.preview.columns, result.preview.data),
    node("h3", "Statistik sumber"),
  )
  box.append(
    table(
      ["Kolom", "Tipe", "Kosong", "Unik", "Rata-rata", "Median", "Min", "Max"],
      result.statistics.map((c) => [
        c.name,
        roleNames[c.role],
        c.missing,
        c.unique,
        c.mean?.toFixed(3),
        c["50%"],
        c.min,
        c.max,
      ]),
    ),
  )
  box.append(node("h3", "File hasil"))
  const links = node("div", undefined, "chips")
  for (const file of result.files) {
    const a = node("a", file)
    a.href = base + file
    a.download = file
    links.append(a)
  }
  box.append(links)
}
async function importSource(file, sample = "", list = true) {
  if (locked || !catalog) return
  const candidate = file || null
  if (candidate && candidate.size > 8 * 1024 * 1024) {
    note("Batas unggahan 8 MiB.")
    return
  }
  locked = true
  checked = false
  revision++
  clearTimeout(timer)
  dataset = null
  recipe = null
  result = null
  showResult()
  el("schema").replaceChildren()
  el("filterPanel").hidden = true
  go(0)
  el("subtitle").textContent = "Pilih sumber data."
  el("checkTitle").textContent = "Menunggu dataset"
  el("checkText").textContent = "Menyiapkan skema kolom."
  buttons()
  sidebar()
  note("Membaca dataset…")
  try {
    const query = new URLSearchParams({
      name: candidate?.name || "dataset.csv",
      delimiter: el("sep").value === "tab" ? "\t" : el("sep").value,
    })
    if (sample) query.set("sample", sample)
    const opts = {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream" },
      body: candidate ?? "",
    }
    let sheets = []
    if (candidate && /\.xlsx?$/i.test(candidate.name)) {
      if (list) {
        const workbook = await request("/api/sheets?" + query, opts)
        sheets = workbook.sheets
        source = candidate
        el("sheet").replaceChildren(
          ...sheets.map((name) => new Option(name, name)),
        )
        el("sheetLabel").hidden = false
      }
      query.set("sheet", el("sheet").value)
    }
    const info = await request("/api/dataset?" + query, opts)
    dataset = info
    source = candidate
    recipe = fresh()
    featurePool = [...recipe.features]
    el("sheetLabel").hidden = !info.sheets.length
    el("subtitle").textContent =
      info.name +
      (info.sheet ? " / " + info.sheet : "") +
      " · " +
      info.rows +
      " baris · " +
      info.columns.length +
      " kolom"
    go(0)
    refresh()
    note("")
  } catch (error) {
    note(error.message)
  } finally {
    locked = false
    buttons()
    sidebar()
  }
}
el("choose").onclick = () => el("fileInput").click()
el("fileInput").onchange = (event) => {
  const file = event.target.files[0]
  if (file) importSource(file)
  event.target.value = ""
}
el("sheet").onchange = () => source && importSource(source, "", false)
el("sep").onchange = () =>
  source && /\.csv$/i.test(source.name) && importSource(source)
el("iris").onclick = () => importSource(null, "iris")
el("diabetes").onclick = () => importSource(null, "diabetes")
el("uploadZone").ondragover = (e) => {
  e.preventDefault()
  el("uploadZone").classList.add("drag")
}
el("uploadZone").ondragleave = () => el("uploadZone").classList.remove("drag")
el("uploadZone").ondrop = (e) => {
  e.preventDefault()
  el("uploadZone").classList.remove("drag")
  if (e.dataTransfer.files[0]) importSource(e.dataTransfer.files[0])
}
el("next").onclick = () => go(Math.min(3, stage + 1))
el("dedup").onchange = (e) => {
  recipe.deduplicate = e.target.checked
  refresh()
}
el("dropna").onchange = (e) => {
  recipe.complete_rows = e.target.checked
  refresh()
}
el("addPlot").onclick = () => {
  recipe.charts.push({ kind: chartKind, columns: chartCols.slice() })
  refresh()
}
el("save").onclick = () => {
  const a = node("a")
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(recipe, null, 2)], { type: "application/json" }),
  )
  a.download = "workflow.json"
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
el("load").onclick = () => el("recipeFile").click()
el("recipeFile").onchange = async (event) => {
  const file = event.target.files[0]
  if (!file) return
  locked = true
  buttons()
  sidebar()
  try {
    const loaded = JSON.parse(await file.text())
    await request("/api/check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dataset: dataset.id, recipe: loaded }),
    })
    recipe = {
      ...fresh(),
      ...loaded,
      preprocessing: {
        ...Object.fromEntries(
          Object.keys(catalog.prep).map((k) => [k, "keep"]),
        ),
        ...loaded.preprocessing,
      },
    }
    featurePool = [...recipe.features]
    if (recipe.target) featurePool.push(recipe.target)
    refresh()
    note("Resep dimuat.")
  } catch (error) {
    note(error.message)
  } finally {
    locked = false
    buttons()
    sidebar()
    event.target.value = ""
  }
}
el("execute").onclick = async () => {
  if (!checked || locked) return
  locked = true
  buttons()
  sidebar()
  note("Menjalankan workflow…")
  try {
    result = await postRecipe("/api/workflow")
    showResult()
    go(4)
    note("")
  } catch (error) {
    note(error.message)
  } finally {
    locked = false
    buttons()
    sidebar()
  }
}
async function start() {
  locked = true
  buttons()
  sidebar()
  try {
    catalog = await request("/api/catalog")
    locked = false
    buttons()
    sidebar()
  } catch (error) {
    note("Katalog metode gagal dimuat. " + error.message)
  }
}
start()
