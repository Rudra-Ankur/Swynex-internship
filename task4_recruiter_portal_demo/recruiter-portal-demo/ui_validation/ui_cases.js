// Headless UI validation: loads the real dashboard page from a running server in jsdom and drives it like a recruiter.
// Usage: node ui_cases.js http://127.0.0.1:8766   (started by run_ui_validation.py)
const { JSDOM } = require("jsdom");
const fs = require("fs"), path = require("path");
const BASE = process.argv[2] || "http://127.0.0.1:8000";
const TOKEN = process.env.UI_TOKEN || "";
const sleep = ms => new Promise(r => setTimeout(r, ms));
const J = async (p, o) => (await fetch(BASE + p, { headers: { "Content-Type": "application/json", Authorization: "Bearer " + TOKEN }, ...o })).json();

async function waitFor(fn, ms = 4000) { const t = Date.now(); for (;;) { try { const v = fn(); if (v) return v; } catch (e) {} if (Date.now() - t > ms) return false; await sleep(25); } }
async function openPage(login = true, token = TOKEN) {
  const dom = await JSDOM.fromURL(BASE + "/dashboard", { runScripts: "dangerously", resources: "usable", pretendToBeVisual: true,
    beforeParse(w) { w.fetch = (u, o) => fetch(new URL(u, BASE), o); } });
  const w = dom.window, d = w.document;
  if (login) {
    d.querySelector("#token").value = token; d.querySelector("#signin").click();
    await waitFor(() => d.querySelectorAll("#rows tr").length > 0 || !d.querySelector("#app").hidden && /No candidates|Could not/.test(d.querySelector("#state").textContent));
  } else await sleep(300);
  return { w, d, close: () => w.close() };
}
const rowsOf = d => [...d.querySelectorAll("#rows tr")];
const statusesOf = d => rowsOf(d).map(r => r.querySelector(".badge").textContent);
const chipCount = (d, s) => Number(d.querySelector(`.chip[data-status="${s}"] b`).textContent);
const idle = () => sleep(150);
const mk = async (name, email, extra = {}) => (await J("/candidates", { method: "POST", body: JSON.stringify({ name, email, ...extra }) }));

const results = []; const add = (id, desc, expected, observed, evidence) => results.push({ id, desc, expected, observed, evidence, pass: expected === observed });

(async () => {
  // U0 sign-in gate
  let p = await openPage(false); let { d } = p;
  add("U0a", "Without signing in, no candidate data is shown", "app hidden, 0 rows, sign-in visible", `${d.querySelector("#app").hidden ? "app hidden" : "APP VISIBLE"}, ${rowsOf(d).length} rows, ${d.querySelector("#signedOut").hidden ? "no sign-in" : "sign-in visible"}`, `page text contains emails: ${/@example\.com/.test(d.body.textContent)}`);
  p.close();
  p = await openPage(true, "wrong-token-value"); d = p.d;
  add("U0b", "Wrong token is rejected with a message", "app hidden, 'Invalid token.'", `${d.querySelector("#app").hidden ? "app hidden" : "APP VISIBLE"}, '${d.querySelector("#authMsg").textContent}'`, `rows=${rowsOf(d).length}`);
  p.close();
  const ap = await mk("UI Applicant Synthetic", "ui.applicant@example.com");
  p = await openPage(true, ap.access_token); d = p.d;
  add("U0c", "An applicant's token cannot open the recruiter dashboard", "app hidden, 'That token is not a recruiter token.'", `${d.querySelector("#app").hidden ? "app hidden" : "APP VISIBLE"}, '${d.querySelector("#authMsg").textContent}'`, `rows=${rowsOf(d).length}`);
  p.close();
  p = await openPage(); d = p.d;
  const so = d.querySelector("#signout"); so.click(); await idle();
  add("U0d", "Sign out hides data again", "app hidden, 0 rows", `${d.querySelector("#app").hidden ? "app hidden" : "APP VISIBLE"}, ${rowsOf(d).length} rows`, "after clicking Sign out");
  p.close();

  // U1 initial load
  p = await openPage(); d = p.d;
  const total = (await J("/stats")).total, shown = rowsOf(d).length;
  add("U1", "Dashboard loads candidates from the API (first page)", `${Math.min(10, total)} rows`, `${shown} rows`, `GET /stats total=${total}; table rows rendered=${shown}; banner="${d.querySelector(".banner").textContent.slice(0, 22)}"`);
  const stats = (await J("/stats")).by_status;
  const chipsOk = Object.keys(stats).every(s => chipCount(d, s) === stats[s]) && chipCount(d, "") === total;
  add("U2", "Status chips show the same counts as /stats", "all 9 chips match", chipsOk ? "all 9 chips match" : "mismatch", "chips: " + [...d.querySelectorAll(".chip")].map(c => c.textContent).join(" | "));

  // U3 filter chip
  const target = Object.keys(stats).find(s => stats[s] > 0 && s !== "APPLIED") || "APPLIED";
  d.querySelector(`.chip[data-status="${target}"]`).click(); await waitFor(() => d.querySelector(`.chip[data-status="${target}"]`).getAttribute("aria-pressed") === "true"); await idle();
  const st = statusesOf(d), want = Math.min(10, stats[target]);
  add("U3", `Filter chip ${target} shows only ${target}`, `${want} rows, all ${target}`, `${st.length} rows, ` + (st.every(x => x === target) ? `all ${target}` : "mixed"), `statuses shown=${JSON.stringify([...new Set(st)])}; pager="${d.querySelector("#range").textContent}"`);

  // U4 search
  d.querySelector(".chip[data-status='']").click(); await idle();
  const first = rowsOf(d)[0].children[1].textContent.split(" ")[0].toLowerCase();
  const qEl = d.querySelector("#q"); qEl.value = first; qEl.dispatchEvent(new p.w.Event("input")); await sleep(500);
  const names = rowsOf(d).map(r => (r.children[1].textContent + r.children[2].textContent).toLowerCase());
  add("U4", `Search "${first}" narrows rows`, "≥1 row, all contain term", `${names.length >= 1 ? "≥1" : "0"} row, ${names.every(n => n.includes(first)) ? "all contain term" : "some do not"}`, `rows=${names.length}`);
  qEl.value = "zzzz-no-match"; qEl.dispatchEvent(new p.w.Event("input")); await sleep(500);
  add("U5", "Search with no match shows empty state", "empty message, 0 rows", `${/No candidates match/.test(d.querySelector("#state").textContent) && !d.querySelector("#state").hidden ? "empty message" : "no message"}, ${rowsOf(d).length} rows`, `state text="${d.querySelector("#state").textContent}"`);
  d.querySelector("#clear").click(); await idle();

  // U6 review panel
  const rv = d.querySelector("[data-review]"); const rid = rv.getAttribute("data-review"); rv.click();
  await waitFor(() => d.querySelector("#rvName"));
  const hist = d.querySelectorAll("#history li").length;
  add("U6", "Review screen opens with details + history", "name, status, ≥1 history entry", `${d.querySelector("#rvName").textContent ? "name" : "-"}, ${d.querySelector("#rvStatus .badge") ? "status" : "-"}, ${hist >= 1 ? "≥1 history entry" : "no history"}`, `id=${rid}; recruiter view="${d.querySelector("#rvRecruiter").textContent}"; candidate view="${d.querySelector("#rvCandidate").textContent}"`);
  p.close();

  // U7 legal move through the UI (fresh synthetic candidate)
  const a = await mk("UI Move Synthetic", "ui.move@example.com", { screening_score: 80 });
  const before = (await J("/stats")).by_status;
  p = await openPage(); d = p.d; await p.w.dashboard.openReview(a.id); await waitFor(() => d.querySelector("[data-move='SCREENING']"));
  d.querySelector("[data-move='SCREENING']").click(); await waitFor(() => d.querySelector("#rvStatus .badge")?.textContent === "SCREENING"); await idle();
  const after = (await J("/stats")).by_status, hAfter = d.querySelectorAll("#history li").length;
  add("U7", "Recruiter moves APPLIED→SCREENING in the UI", "badge SCREENING, history 2, APPLIED-1, SCREENING+1",
    `badge ${d.querySelector("#rvStatus .badge").textContent}, history ${hAfter}, APPLIED${after.APPLIED - before.APPLIED}, SCREENING+${after.SCREENING - before.SCREENING}`.replace("APPLIED-1", "APPLIED-1"),
    `API after: APPLIED ${before.APPLIED}→${after.APPLIED}, SCREENING ${before.SCREENING}→${after.SCREENING}; chip SCREENING=${chipCount(d, "SCREENING")}`);
  p.close();

  // U8 reject without reason
  const b = await mk("UI Reject Synthetic", "ui.reject@example.com");
  p = await openPage(); d = p.d; await p.w.dashboard.openReview(b.id); await waitFor(() => d.querySelector("[data-move='REJECTED']"));
  d.querySelector("[data-move='REJECTED']").click(); await idle();
  const stNow = (await J(`/candidates/${b.id}`)).status;
  add("U8", "Reject without a reason is blocked", "error shown, status APPLIED", `${/reason is required/.test(d.querySelector("#actMsg").textContent) ? "error shown" : "no error"}, status ${stNow}`, `message="${d.querySelector("#actMsg").textContent}"`);
  d.querySelector("#reason").value = "Synthetic test: not a fit"; d.querySelector("[data-move='REJECTED']").click();
  await waitFor(() => d.querySelector("#rvStatus .badge")?.textContent === "REJECTED"); await idle();
  add("U9", "Reject with reason succeeds and closes the record", "REJECTED, no further actions", `${d.querySelector("#rvStatus .badge").textContent}, ${d.querySelectorAll("#actions button").length ? "actions left" : "no further actions"}`, `history top="${d.querySelector("#history li:last-child").textContent.slice(0, 60)}"`);
  p.close();

  // U10 guard failure surfaced from API
  const c = await mk("UI Guard Synthetic", "ui.guard@example.com", { screening_score: 40 });
  await J(`/candidates/${c.id}/status`, { method: "PATCH", body: JSON.stringify({ to: "SCREENING", actor: "recruiter" }) });
  p = await openPage(); d = p.d; await p.w.dashboard.openReview(c.id); await waitFor(() => d.querySelector("[data-move='SHORTLISTED']"));
  d.querySelector("[data-move='SHORTLISTED']").click(); await waitFor(() => d.querySelector("#actMsg .err")); 
  const still = (await J(`/candidates/${c.id}`)).status;
  add("U10", "Score 40 cannot be shortlisted; API rule shown in UI", "error 422 shown, status SCREENING", `${/422/.test(d.querySelector("#actMsg").textContent) ? "error 422 shown" : "no 422"}, status ${still}`, `message="${d.querySelector("#actMsg").textContent}"`);
  p.close();

  // U11 XSS safety
  await mk("<img src=x onerror=alert(1)>", "xss.syn@example.com");
  p = await openPage(); d = p.d; const q2 = d.querySelector("#q"); q2.value = "xss.syn"; q2.dispatchEvent(new p.w.Event("input")); await sleep(500);
  add("U11", "Markup in a candidate name is shown as text, not executed", "0 <img> elements, name shown as text", `${d.querySelectorAll("#rows img").length} <img> elements, ${rowsOf(d)[0] && rowsOf(d)[0].children[1].textContent.includes("<img") ? "name shown as text" : "name missing"}`, `cell text="${rowsOf(d)[0] ? rowsOf(d)[0].children[1].textContent : ""}"`);
  // U12 CSV escaping
  const csv = p.w.dashboard.toCsv([{ id: 1, name: '=HYPERLINK("x")', email: 'a,b@example.com', status: "APPLIED" }]);
  add("U12", "CSV export neutralises formulas and quotes commas", "cell starts with '=, email quoted", `${csv.includes(`"'=HYPERLINK`) ? "cell starts with '=" : "formula not neutralised"}, ${csv.includes('"a,b@example.com"') ? "email quoted" : "not quoted"}`, `csv line=${csv.split("\n")[1].slice(0, 70)}`);
  p.close();

  const md = ["# UI validation report (SYNTHETIC data)\n", "Headless DOM run (jsdom) of the real page served by the API.\n", "| ID | Case | Expected | Observed | Evidence | Result |", "|---|---|---|---|---|---|"];
  for (const r of results) { md.push(`| ${r.id} | ${r.desc} | ${r.expected} | ${r.observed} | ${String(r.evidence).replace(/\|/g, "/")} | **${r.pass ? "PASS" : "FAIL"}** |`); console.log(`${r.id.padEnd(4)}${r.pass ? "PASS" : "FAIL"}  expected=${JSON.stringify(r.expected)} observed=${JSON.stringify(r.observed)}`); }
  fs.writeFileSync(path.join(__dirname, "..", "evidence", "ui_validation_report.md"), md.join("\n") + "\n");
  process.exit(results.every(r => r.pass) ? 0 : 1);
})().catch(e => { console.error("UI validation crashed:", e); process.exit(2); });
