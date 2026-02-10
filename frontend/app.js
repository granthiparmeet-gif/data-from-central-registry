const tableBody = document.querySelector("#keywords-body");
const addRowBtn = document.querySelector("#add-row");
const analyzeBtn = document.querySelector("#analyze-btn");
const resultsSection = document.querySelector("#results-section");
const detailContainer = document.querySelector("#detail-panel");
const datasetHint = document.querySelector("#dataset-hint");
const loader = document.querySelector("#analyze-loader");

const state = {
  rows: [{ keyword: "pay", exclude: "payment" }, { keyword: "cloud", exclude: "cloudflare" }],
  results: [],
  loading: false,
  sortColumn: "keyword",
  sortAsc: true,
  detail: null,
};

const headers = [
  { label: "Keyword", key: "keyword" },
  { label: "Prefix Count", key: "prefix" },
  { label: "Suffix Count", key: "suffix" },
  { label: "Middle Count", key: "middle" },
  { label: "Total Count", key: "total" },
];

function renderRows() {
  tableBody.innerHTML = state.rows
    .map(
      (row, index) => `
        <tr>
          <td>
            <input data-index="${index}" data-field="keyword" value="${row.keyword}" placeholder="keyword" />
          </td>
          <td>
            <input data-index="${index}" data-field="exclude" value="${row.exclude}" placeholder="comma-separated exclusions" />
          </td>
          <td>
            <button class="small-btn" data-action="remove" data-index="${index}">Remove</button>
          </td>
        </tr>`
    )
    .join("");
}

function addRow() {
  state.rows.push({ keyword: "", exclude: "" });
  renderRows();
}

function removeRow(index) {
  if (state.rows.length === 1) {
    state.rows[0] = { keyword: "", exclude: "" };
  } else {
    state.rows.splice(index, 1);
  }
  renderRows();
  attachRowListeners();
}

function attachRowListeners() {
  tableBody.querySelectorAll("input").forEach((input) => {
    input.addEventListener("input", (event) => {
      const target = event.currentTarget;
      const idx = Number(target.dataset.index);
      const field = target.dataset.field;
      state.rows[idx][field] = target.value;
    });
  });

  tableBody.querySelectorAll("button[data-action=remove]").forEach((button) => {
    button.addEventListener("click", () => {
      removeRow(Number(button.dataset.index));
    });
  });
}

function getSortIcon(column) {
  if (state.sortColumn !== column) return "";
  return state.sortAsc ? "▲" : "▼";
}

function getSortedResults() {
  const copy = [...state.results];
  return copy.sort((a, b) => {
    const key = state.sortColumn;
    let left = a[key];
    let right = b[key];
    if (key === "keyword") {
      left = left.toLowerCase();
      right = right.toLowerCase();
    }
    if (left < right) return state.sortAsc ? -1 : 1;
    if (left > right) return state.sortAsc ? 1 : -1;
    return 0;
  });
}

function renderResults() {
  const sorted = getSortedResults();
  if (!sorted.length) {
    resultsSection.innerHTML = "";
    detailContainer.innerHTML = "";
    return;
  }

  const rows = sorted
    .map(
      (row) => `
      <tr>
        <td>${row.keyword}</td>
        <td><span class="count-button" data-cat="prefix" data-keyword="${row.keyword}">${row.prefix_count}</span></td>
        <td><span class="count-button" data-cat="suffix" data-keyword="${row.keyword}">${row.suffix_count}</span></td>
        <td><span class="count-button" data-cat="middle" data-keyword="${row.keyword}">${row.middle_count}</span></td>
        <td><span class="count-button" data-cat="total" data-keyword="${row.keyword}">${row.total_count}</span></td>
      </tr>`
    )
    .join("");

  resultsSection.innerHTML = `
    <div class="results-card">
      <h2>Keyword Breakdown</h2>
      <table class="results-table">
        <thead>
          <tr>
            ${headers
              .map((header) => `
                <th data-column="${header.key}">
                  <div style="display:flex;align-items:center;">
                    ${header.label}
                    <span class="sort-buttons">
                      <span data-dir="asc">▲</span>
                      <span data-dir="desc">▼</span>
                    </span>
                  </div>
                </th>
              `)
              .join("")}
          </tr>
        </thead>
        <tbody>
          ${rows}
        </tbody>
      </table>
    </div>
  `;

  const headerButtons = resultsSection.querySelectorAll("th");
  headerButtons.forEach((th) => {
    const column = th.dataset.column;
    th.addEventListener("click", (event) => {
      const dir = event.target.closest("span[data-dir]")?.dataset.dir;
      if (dir) {
        state.sortColumn = column;
        state.sortAsc = dir === "asc";
      } else {
        if (state.sortColumn === column) {
          state.sortAsc = !state.sortAsc;
        } else {
          state.sortColumn = column;
          state.sortAsc = true;
        }
      }
      renderResults();
    });
  });

  resultsSection.querySelectorAll(".count-button").forEach((button) => {
    button.addEventListener("click", () => {
      const category = button.dataset.cat;
      const keyword = button.dataset.keyword;
      detailContainer.scrollIntoView({ behavior: "smooth", block: "start" });
      fetchDetails(keyword, category);
    });
  });
}

function renderDetailPanel() {
  if (!state.detail) {
    detailContainer.innerHTML = "";
    return;
  }

  const content = state.detail.loading
    ? '<div class="loader" aria-label="loading"></div>'
    : `
        <h3>Matches for "${state.detail.keyword}" (${state.detail.category})</h3>
        <ol class="detail-list">
          ${state.detail.lines.map((line) => `<li>${line}</li>`).join("")}
        </ol>
        <button class="small-btn" id="close-detail">Close</button>
      `;

  detailContainer.innerHTML = `<div class="detail-panel">${content}</div>`;
  const close = detailContainer.querySelector("#close-detail");
  if (close) {
    close.addEventListener("click", () => {
      state.detail = null;
      renderDetailPanel();
    });
  }
}

async function fetchDetails(keyword, category) {
  state.detail = { keyword, category, loading: true, lines: [] };
  renderDetailPanel();
  try {
    const response = await fetch(`/details/${encodeURIComponent(keyword)}/${category}`);
    if (!response.ok) {
      state.detail = { keyword, category, loading: false, lines: [`${response.statusText}`] };
      renderDetailPanel();
      return;
    }
    const text = await response.text();
    const lines = text
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean)
      .slice(0, 200);
    state.detail = { keyword, category, loading: false, lines };
    renderDetailPanel();
  } catch (error) {
    state.detail = { keyword, category, loading: false, lines: [error.message] };
    renderDetailPanel();
  }
}

async function analyze() {
  const payload = state.rows
    .map((row) => ({ keyword: row.keyword.trim(), exclude: row.exclude.split(",").map((token) => token.trim()).filter(Boolean) }))
    .filter((entry) => entry.keyword);

  if (!payload.length) {
    datasetHint.textContent = "Add at least one keyword before analyzing.";
    return;
  }

  state.loading = true;
  analyzeBtn.disabled = true;
  loader.style.display = "inline-block";
  datasetHint.textContent = "Streaming results from the server across every CSV split...";
  state.detail = null;
  renderDetailPanel();

  try {
    const response = await fetch("/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      const error = await response.text();
      datasetHint.textContent = `Server error: ${error}`;
      return;
    }
    const results = await response.json();
    state.results = results.map((item) => ({
      keyword: item.keyword,
      prefix: item.prefix_count,
      suffix: item.suffix_count,
      middle: item.middle_count,
      total: item.total_count,
    }));
    datasetHint.textContent = `Processed across ${state.results.length} keyword rules.`;
    renderResults();
  } catch (error) {
    datasetHint.textContent = `Network error: ${error.message}`;
  } finally {
    state.loading = false;
    analyzeBtn.disabled = false;
    loader.style.display = "none";
  }
}

addRowBtn.addEventListener("click", () => {
  addRow();
  attachRowListeners();
});

analyzeBtn.addEventListener("click", async () => {
  await analyze();
});

renderRows();
attachRowListeners();
renderResults();
renderDetailPanel();
