import json
from collections import Counter
from urllib.error import URLError
from urllib.request import Request, urlopen


def summarize(profile, cleaning, validation, model=None):
    before, after = cleaning["before"], cleaning["after"]
    facts = {
        "rows": profile["rows"],
        "columns": len(profile["columns"]),
        "before": before,
        "after": after,
        "rule_findings": len(validation["issues"]),
        "anomalous_records": len(validation["anomalies"]["records"]),
        "model_status": validation["anomalies"]["status"],
        "health": validation["health_score"],
    }
    facts["column_types"] = dict(
        Counter(column["type"] for column in profile["columns"])
    )
    actions = Counter()
    for change in cleaning["changes"]:
        actions[change["action"]] += change["cells"]
    facts["cleaning_actions"] = dict(actions)
    facts["rule_counts"] = dict(
        Counter(issue["rule"] for issue in validation["issues"])
    )
    paragraphs = [
        f"Pipeline memeriksa {facts['rows']} baris dan {facts['columns']} kolom. "
        f"Setelah pembersihan, tersisa {after['rows']} baris.",
        f"Sel kosong berubah dari {before['missing']} menjadi {after['missing']}. "
        f"Skor kualitas berubah dari {before['score']} menjadi {after['score']}.",
        f"Validasi menemukan {facts['rule_findings']} pelanggaran aturan. "
        f"Skor kesehatan akhir {facts['health']} dari 100.",
    ]
    if facts["model_status"] == "evaluated":
        paragraphs.append(
            f"Model menandai {facts['anomalous_records']} baris untuk ditinjau. "
            "Periksa nilai asli sebelum memutuskan untuk menghapus data."
        )
    else:
        paragraphs.append(
            "Jumlah baris atau variasi numerik belum cukup untuk analisis anomali."
        )
    if after["missing"]:
        paragraphs.append(
            f"Tinjau {after['missing']} sel yang masih kosong bersama pemilik data sebelum mengisinya."
        )
    if facts["rule_counts"].get("outside_range"):
        paragraphs.append(
            "Periksa satuan dan sumber angka yang berada di luar rentang rujukan."
        )
    result = {"source": "statistics", "paragraphs": paragraphs}
    if model:
        prompt = (
            "Jelaskan fakta agregat berikut dalam bahasa Indonesia. Berikan strategi cleaning, "
            "kemungkinan penyebab anomali sebagai hipotesis dan prioritas tindak lanjut. "
            "Gunakan hanya angka yang tersedia: " + json.dumps(facts)
        )
        request = Request(
            "http://127.0.0.1:11434/api/generate",
            method="POST",
            data=json.dumps(
                {"model": model, "stream": False, "prompt": prompt}
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=30) as response:
                narrative = json.load(response)["response"]
            if not isinstance(narrative, str) or not narrative.strip():
                raise ValueError("Ringkasan model kosong.")
            result.update(source="ollama", model=model, narrative=narrative)
        except (OSError, URLError, KeyError, TypeError, ValueError) as error:
            result["model_status"] = f"Ollama tidak tersedia: {error}"
    return result
