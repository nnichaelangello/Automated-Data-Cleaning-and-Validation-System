const byId = (id) => document.getElementById(id)
const samples = [
  ["finance", "Keuangan", "Transaksi dan nilai kosong", "↗"],
  ["retail", "Retail", "Pesanan dan kontak pelanggan", "◇"],
  ["healthcare", "Kesehatan", "Pengukuran dengan tipe campuran", "✚"],
  ["logistics", "Logistik", "Duplikasi dan anomali pengiriman", "⇄"],
  ["education", "Pendidikan", "Pendaftaran dan umpan balik", "▤"],
]
const tabs = ["Ringkasan", "Data bersih", "Kolom", "Validasi", "Grafik"]
let selected = null
let current = null
let busy = false

function element(tag, content, className) {
  const node = document.createElement(tag)
  if (content !== undefined) node.textContent = content
  if (className) node.className = className
  return node
}

function status(message) {
  byId("status").textContent = message
}

function setBusy(value) {
  busy = value
  byId("run").disabled = value || !selected
  byId("run").textContent = value ? "Menganalisis…" : "Analisis dataset →"
  document
    .querySelectorAll(".examples button, #pick, #method, #delimiter")
    .forEach((button) => (button.disabled = value))
}

function choose(file) {
  if (!file || busy) return
  if (file.size > 4 * 1024 * 1024) {
    status("Ukuran file melebihi batas 4 MiB.")
    return
  }
  selected = file
  byId("fileName").textContent = file.name
  byId("fileHint").textContent =
    Math.max(1, Math.round(file.size / 1024)) + " KiB · Siap dianalisis"
  status("")
  setBusy(false)
}

function showWorkspace() {
  byId("past").hidden = true
  byId("home").hidden = false
  byId("results").hidden = !current
  byId("workspace").classList.add("current")
  byId("history").classList.remove("current")
}

function table(headers, rows) {
  const wrap = element("div", undefined, "table-wrap")
  const node = element("table")
  const head = node.createTHead().insertRow()
  headers.forEach((value) => head.append(element("th", value)))
  const body = node.createTBody()
  rows.forEach((values) => {
    const row = body.insertRow()
    values.forEach((value) => row.append(element("td", value ?? "—")))
  })
  wrap.append(node)
  return wrap
}

function download(name, title) {
  const link = element("a", title)
  link.href = "/runs/" + current.overview.id + "/" + name
  link.download = name
  return link
}

function showTab(tab) {
  const panel = byId("detail")
  panel.replaceChildren()
  Array.from(byId("tabs").children).forEach((button) => {
    button.classList.toggle("active", button.textContent === tab)
    button.setAttribute("aria-pressed", String(button.textContent === tab))
  })
  if (tab === "Ringkasan") {
    current.summary.paragraphs.forEach((text) =>
      panel.append(element("p", text)),
    )
    if (current.summary.narrative)
      panel.append(element("p", current.summary.narrative))
    if (current.summary.model_status)
      panel.append(element("p", current.summary.model_status))
    panel.append(download("cleaning_log.json", "Unduh log perubahan ↓"))
  } else if (tab === "Data bersih") {
    panel.append(element("p", "Pratinjau hingga 10 baris pertama."))
    panel.append(table(current.preview[0], current.preview.slice(1)))
    panel.append(download("cleaned_data.csv", "Unduh CSV bersih ↓"))
  } else if (tab === "Kolom") {
    panel.append(
      table(
        ["Kolom", "Tipe", "Semantik", "Unik", "Kosong"],
        current.columns.map((c) => [
          c.name,
          c.type,
          c.semantic,
          c.unique,
          c.missing,
        ]),
      ),
    )
  } else if (tab === "Validasi") {
    panel.append(
      element(
        "p",
        current.issue_count +
          " temuan aturan · skor kesehatan " +
          current.health +
          "/100.",
      ),
    )
    if (current.issues.length)
      panel.append(
        table(
          ["Baris hasil", "Kolom", "Aturan", "Tingkat"],
          current.issues.map((i) => [i.record, i.column, i.rule, i.severity]),
        ),
      )
    panel.append(
      element(
        "p",
        current.anomalies.status === "evaluated"
          ? current.anomalies.records.length + " baris ditandai model anomali."
          : "Data belum cukup untuk analisis anomali.",
      ),
    )
    if (current.anomalies.records.length)
      panel.append(
        table(
          ["Baris hasil", "Model", "Tingkat"],
          current.anomalies.records
            .slice(0, 100)
            .map((a) => [a.record, a.methods.join(", "), a.severity]),
        ),
      )
    panel.append(download("validation_report.json", "Unduh semua temuan ↓"))
  } else {
    const image = element("img")
    image.src = "/runs/" + current.overview.id + "/profiling.png"
    image.alt = "Peta nilai kosong, distribusi numerik dan korelasi dataset"
    panel.append(image)
  }
}

function showResult(result) {
  current = result
  showWorkspace()
  byId("resultTitle").textContent = result.overview.name
  byId("download").href = "/runs/" + result.overview.id + "/reports.zip"
  byId("metrics").replaceChildren()
  const values = [
    ["Baris bersih", result.after.rows],
    ["Kolom", result.overview.columns],
    ["Skor kualitas", result.after.score + "/100"],
    ["Sel kosong tersisa", result.after.missing],
  ]
  for (const [title, value] of values) {
    const tile = element("div", undefined, "metric")
    tile.append(element("small", title), element("strong", value))
    byId("metrics").append(tile)
  }
  showTab(tabs[0])
  byId("results").scrollIntoView({ block: "start" })
}

async function analyze(sample) {
  if (busy || (!sample && !selected)) return
  setBusy(true)
  status("Memeriksa kolom, membersihkan data, dan membuat laporan…")
  try {
    const params = new URLSearchParams({ method: byId("method").value })
    if (sample) params.set("sample", sample)
    else {
      params.set("name", selected.name)
      params.set(
        "delimiter",
        byId("delimiter").value === "tab" ? "\t" : byId("delimiter").value,
      )
    }
    const response = await fetch("/api/run?" + params, {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream" },
      body: sample ? "" : selected,
    })
    const result = await response.json()
    if (!response.ok) throw new Error(result.error || "Analisis gagal.")
    status("")
    showResult(result)
  } catch (error) {
    status(error.message)
  } finally {
    setBusy(false)
  }
}

for (const [key, name, caption, icon] of samples) {
  const button = element("button", undefined, "example " + key)
  const labels = element("span")
  labels.append(element("strong", name), element("small", caption))
  button.append(
    element("span", icon, "example-icon"),
    labels,
    element("span", "→", "arrow"),
  )
  button.onclick = () => analyze(key)
  byId("examples").append(button)
}
for (const tab of tabs) {
  const button = element("button", tab)
  button.onclick = () => showTab(tab)
  byId("tabs").append(button)
}
byId("pick").onclick = () => byId("file").click()
byId("start").onclick = () => {
  byId("pick").focus()
  byId("pick").scrollIntoView({ block: "center" })
}
byId("file").onchange = (event) => choose(event.target.files[0])
byId("drop").ondragover = (event) => {
  event.preventDefault()
  byId("drop").classList.add("over")
}
byId("drop").ondragleave = () => byId("drop").classList.remove("over")
byId("drop").ondrop = (event) => {
  event.preventDefault()
  byId("drop").classList.remove("over")
  choose(event.dataTransfer.files[0])
}
byId("run").onclick = () => analyze("")
byId("workspace").onclick = showWorkspace
byId("history").onclick = async () => {
  if (busy) return
  try {
    const response = await fetch("/api/history")
    if (!response.ok) throw new Error("Riwayat gagal dimuat.")
    const runs = await response.json()
    const list = byId("historyList")
    list.replaceChildren()
    if (!runs.length)
      list.append(
        element(
          "p",
          "Belum ada analisis. Pilih contoh atau unggah CSV di Workspace.",
        ),
      )
    for (const run of runs) {
      const button = element("button", undefined, "example")
      button.append(
        element("strong", run.name),
        element("small", run.rows + " baris"),
        element("span", "Buka →", "arrow"),
      )
      button.onclick = async () => {
        try {
          const response = await fetch("/runs/" + run.id + "/result")
          if (!response.ok) throw new Error("Hasil sudah kedaluwarsa.")
          status("")
          showResult(await response.json())
        } catch (error) {
          status(error.message)
        }
      }
      list.append(button)
    }
    status("")
    byId("past").hidden = false
    byId("home").hidden = true
    byId("results").hidden = true
    byId("history").classList.add("current")
    byId("workspace").classList.remove("current")
  } catch (error) {
    status(error.message)
  }
}
