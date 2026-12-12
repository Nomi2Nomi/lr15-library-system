// Клиентская часть: обращается к Backend API через nginx по относительному пути /api
const api = (path, opts = {}) =>
  fetch(`/api${path}`, { headers: { "Content-Type": "application/json" }, ...opts })
    .then(async r => { const body = await r.json(); if (!r.ok) throw new Error(body.error || r.status); return body; });

const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const rows = (sel, html) => { document.querySelector(`${sel} tbody`).innerHTML = html; };

async function loadStats() {
  const s = await api("/stats");
  const items = [["Наименований", s.titles], ["Экземпляров", s.copies], ["Читателей", s.readers],
                 ["На руках", s.on_loan], ["Просрочено", s.overdue]];
  document.getElementById("stats").innerHTML = items.map(([t, v], i) =>
    `<div class="card${i === 4 && v > 0 ? " warn" : ""}"><b>${v}</b><span>${t}</span></div>`).join("");
}

async function loadBooks() {
  const q = document.getElementById("q").value.trim();
  const books = await api(`/books${q ? `?q=${encodeURIComponent(q)}` : ""}`);
  rows("#books", books.map(b => `<tr><td>${esc(b.title)}</td><td>${esc(b.author)}</td><td>${esc(b.year)}</td>
    <td>${esc(b.isbn)}</td><td>${b.available} из ${b.copies_total}</td></tr>`).join(""));
  if (!q) document.getElementById("book_id").innerHTML =
    books.map(b => `<option value="${b.id}">${esc(b.title)} (${b.available} св.)</option>`).join("");
}

async function loadReaders() {
  const readers = await api("/readers");
  rows("#readers", readers.map(r => `<tr><td>${esc(r.ticket_number)}</td><td>${esc(r.full_name)}</td><td>${r.active_loans}</td></tr>`).join(""));
  document.getElementById("reader_id").innerHTML =
    readers.map(r => `<option value="${r.id}">${esc(r.full_name)} (${esc(r.ticket_number)})</option>`).join("");
}

async function loadLoans() {
  const loans = await api("/loans?active=true");
  rows("#loans", loans.map(l => `<tr class="${l.overdue ? "overdue" : ""}"><td>${l.id}</td><td>${esc(l.title)}</td>
    <td>${esc(l.full_name)}</td><td>${l.issued_at}</td><td>${l.due_date}</td>
    <td><button class="small" onclick="giveBack(${l.id})">Вернуть</button></td></tr>`).join("")
    || `<tr><td colspan="6">Все книги в библиотеке</td></tr>`);
}

const refresh = () => Promise.all([loadStats(), loadBooks(), loadReaders(), loadLoans()]);

function message(text, ok) { const m = document.getElementById("msg"); m.textContent = text; m.className = ok ? "ok" : "err"; }

window.giveBack = id => api(`/loans/${id}/return`, { method: "POST" })
  .then(() => { message("Книга возвращена", true); refresh(); }).catch(e => message(e.message));

document.getElementById("issue").addEventListener("submit", e => {
  e.preventDefault();
  const body = { book_id: +book_id.value, reader_id: +reader_id.value, days: +days.value };
  api("/loans", { method: "POST", body: JSON.stringify(body) })
    .then(l => { message(`Выдано, вернуть до ${l.due_date}`, true); refresh(); })
    .catch(err => message(err.message));
});
document.getElementById("q").addEventListener("input", loadBooks);

api("/health").then(h => {
  const s = document.getElementById("status"); s.textContent = "система работает"; s.className = "status ok";
  document.getElementById("version").textContent = `версия ${h.version}`;
}).catch(() => { const s = document.getElementById("status"); s.textContent = "API недоступен"; s.className = "status bad"; });
refresh();
