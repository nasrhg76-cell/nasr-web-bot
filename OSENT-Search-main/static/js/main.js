let type = "email";
document.querySelectorAll(".option-btn").forEach(function (b) {
  b.addEventListener("click", function () {
    document.querySelectorAll(".option-btn").forEach(function (x) { x.classList.remove("active"); });
    b.classList.add("active");
    type = b.dataset.type;
  });
});
async function run() {
  const q = document.getElementById("searchQuery").value.trim();
  const box = document.getElementById("resultsContent");
  const sec = document.getElementById("results");
  sec.style.display = "block";
  sec.classList.add("active", "show"); var rc = sec.querySelector(".results-container"); if (rc) rc.classList.remove("d-none"); var rc = sec.querySelector(".results-container"); if (rc) rc.classList.remove("d-none");
  box.textContent = "جاري البحث...";
  try {
    const r = await fetch("/api/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ type: type, query: q })
    });
    const d = await r.json();
    box.textContent = "";
    if (d.error) { box.textContent = d.error; return; }
    Object.entries(d.results).forEach(function (kv) {
      const row = document.createElement("div");
      row.style.margin = "6px 0";
      const k = document.createElement("strong");
      k.textContent = kv[0] + ": ";
      row.appendChild(k);
      if (String(kv[1]).startsWith("http")) {
        const a = document.createElement("a");
        a.href = kv[1]; a.target = "_blank"; a.textContent = kv[1];
        row.appendChild(a);
      } else {
        row.appendChild(document.createTextNode(String(kv[1])));
      }
      box.appendChild(row);
    });
  } catch (e) { box.textContent = "خطأ: " + e; }
}
document.getElementById("searchButton").addEventListener("click", run);
document.getElementById("searchQuery").addEventListener("keydown", function (e) { if (e.key === "Enter") run(); });
