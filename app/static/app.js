const uploadForm = document.getElementById("upload-form");
const fileInput = document.getElementById("csv-file");
const analyzeButton = document.getElementById("analyze-button");
const messageBox = document.getElementById("message");
const resultsSection = document.getElementById("results");
const downloadButton = document.getElementById("download-button");
let latestFlaggedRows = [];

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;"
  })[char]);
}

function formatNumber(value) {
  return Number(value || 0).toLocaleString();
}

uploadForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  messageBox.textContent = "";
  messageBox.className = "message";
  const file = fileInput.files[0];
  if (!file) return;
  if (!file.name.toLowerCase().endsWith(".csv")) {
    messageBox.textContent = "Please choose a CSV file.";
    return;
  }

  const body = new FormData();
  body.append("file", file);
  analyzeButton.disabled = true;
  analyzeButton.textContent = "Analyzing...";

  try {
    const response = await fetch("/api/analyze", { method: "POST", body });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "Analysis failed.");
    renderResults(result);
    messageBox.textContent = "Analysis completed successfully.";
    messageBox.className = "message success";
    await loadHistory();
  } catch (error) {
    messageBox.textContent = error.message;
    resultsSection.classList.add("hidden");
  } finally {
    analyzeButton.disabled = false;
    analyzeButton.textContent = "Analyze dataset";
  }
});

function renderResults(result) {
  const summary = result.summary;
  latestFlaggedRows = result.flagged_rows || [];
  resultsSection.classList.remove("hidden");
  document.getElementById("report-title").textContent = "Dataset overview";
  document.getElementById("report-subtitle").textContent = `${result.filename} · Report #${result.report_id}`;
  document.getElementById("metric-rows").textContent = formatNumber(summary.rows);
  document.getElementById("metric-columns").textContent = formatNumber(summary.columns);
  document.getElementById("metric-missing").textContent = formatNumber(summary.missing_cells);
  document.getElementById("metric-duplicates").textContent = formatNumber(summary.duplicate_rows);
  document.getElementById("metric-anomalies").textContent = formatNumber(summary.anomaly_rows);
  document.getElementById("flagged-count").textContent = `${formatNumber(summary.flagged_rows)} records`;
  document.getElementById("truncated-note").classList.toggle("hidden", !result.flagged_rows_truncated);

  renderBars([
    ["Missing-value rows", summary.rows_with_missing_values],
    ["Duplicate rows", summary.duplicate_rows],
    ["Potential anomalies", summary.anomaly_rows],
  ]);
  renderMissingColumns(result.missing_by_column || []);
  renderFlaggedRows(latestFlaggedRows);

  const note = document.getElementById("anomaly-note");
  if (result.anomaly_note) {
    note.textContent = result.anomaly_note;
    note.classList.remove("hidden");
  } else {
    note.textContent = `Isolation Forest checked: ${(result.numeric_columns_used || []).join(", ")}`;
    note.classList.remove("hidden");
  }
  resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
}

function renderBars(items) {
  const container = document.getElementById("findings-chart");
  const maxValue = Math.max(1, ...items.map((item) => Number(item[1])));
  container.innerHTML = items.map(([label, value]) => `
    <div class="bar-row">
      <span>${escapeHtml(label)}</span>
      <div class="bar-track"><div class="bar-fill" style="width:${(Number(value) / maxValue) * 100}%"></div></div>
      <span class="bar-value">${formatNumber(value)}</span>
    </div>`).join("");
}

function renderMissingColumns(items) {
  const container = document.getElementById("missing-table-wrap");
  if (!items.length) {
    container.innerHTML = '<p class="muted">No missing values found.</p>';
    return;
  }
  container.innerHTML = `<table><thead><tr><th>Column</th><th>Missing cells</th></tr></thead><tbody>${items.map((item) =>
    `<tr><td>${escapeHtml(item.column)}</td><td>${formatNumber(item.missing)}</td></tr>`).join("")}</tbody></table>`;
}

function renderFlaggedRows(rows) {
  const container = document.getElementById("flagged-table-wrap");
  if (!rows.length) {
    container.innerHTML = '<p class="muted">No records were flagged by the selected checks.</p>';
    return;
  }
  const columns = Object.keys(rows[0].values);
  const visibleColumns = columns.slice(0, 6);
  const header = `<th>CSV row</th><th>Finding</th>${visibleColumns.map((column) => `<th>${escapeHtml(column)}</th>`).join("")}`;
  const body = rows.map((row) => {
    const tags = row.reasons.map((reason) => `<span class="tag ${reason === "Potential anomaly" ? "anomaly" : ""}">${escapeHtml(reason)}</span>`).join("");
    const cells = visibleColumns.map((column) => `<td>${escapeHtml(row.values[column] ?? "—")}</td>`).join("");
    return `<tr><td>${row.row_number}</td><td>${tags}</td>${cells}</tr>`;
  }).join("");
  container.innerHTML = `<table><thead><tr>${header}</tr></thead><tbody>${body}</tbody></table>`;
}

downloadButton.addEventListener("click", () => {
  if (!latestFlaggedRows.length) return;
  const columns = Object.keys(latestFlaggedRows[0].values);
  const headers = ["csv_row_number", "findings", ...columns];
  const quote = (value) => `"${String(value ?? "").replace(/"/g, '""')}"`;
  const lines = [headers.map(quote).join(",")];
  latestFlaggedRows.forEach((row) => {
    lines.push([row.row_number, row.reasons.join("; "), ...columns.map((column) => row.values[column])].map(quote).join(","));
  });
  const blob = new Blob([lines.join("\r\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "dataguard_flagged_rows.csv";
  link.click();
  URL.revokeObjectURL(url);
});

async function loadHistory() {
  const container = document.getElementById("history-list");
  try {
    const response = await fetch("/api/history");
    if (!response.ok) throw new Error("Could not load history.");
    const reports = await response.json();
    if (!reports.length) {
      container.innerHTML = '<p class="muted">No analyses saved yet.</p>';
      return;
    }
    container.innerHTML = reports.map((report) => `
      <div class="history-item"><strong>${escapeHtml(report.filename)}</strong>
      <span>${formatNumber(report.rows)} rows · ${formatNumber(report.anomaly_rows)} anomalies · ${report.created_at ? new Date(report.created_at).toLocaleString() : ""}</span></div>`).join("");
  } catch (error) {
    container.innerHTML = '<p class="muted">History is unavailable. Check the database connection.</p>';
  }
}

document.getElementById("refresh-history").addEventListener("click", loadHistory);
loadHistory();
