const $ = (id) => document.getElementById(id);

const KIND_LABELS = {
  location: "Location",
  season_weather: "Season / Weather",
  public_place: "Public Place",
  vehicle: "Vehicle",
  animal: "Animal",
  crowd: "Crowd",
  special_prop: "Special Prop",
  landmark_brand_figure: "Landmark / Brand / Figure",
  time_sensitive_fact: "Fact Check",
  other: "Research",
};

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function loadDemo() {
  const resp = await fetch("/api/demo");
  if (!resp.ok) return;
  const data = await resp.json();
  $("screenplay").value = data.screenplay;
}

function renderFactor(card) {
  const wrap = el("article", `card STATUS-${card.status}`);
  const top = el("div", "card-top");
  top.appendChild(el("span", "kind-label", KIND_LABELS[card.kind] || card.kind));
  top.appendChild(el("span", `status-badge ${card.status}`, card.status.replaceAll("_", " ")));
  wrap.appendChild(top);
  wrap.appendChild(el("p", "claim-text", card.claim));
  if (card.evidence && card.evidence.length) {
    const chips = el("div", "sources");
    card.evidence.forEach((ev, i) => {
      const sourceId = ev.evidence_id || (card.evidence_ids && card.evidence_ids[i]) || `e${i + 1}`;
      const a = el("a", "source-chip", `${sourceId} · ${ev.title || ev.url}`);
      a.href = ev.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      chips.appendChild(a);
    });
    wrap.appendChild(chips);
  }
  if (card.production_note) {
    wrap.appendChild(el("p", "note", card.production_note));
  }
  return wrap;
}

function renderBreakdown(breakdown) {
  const dl = $("breakdown-list");
  dl.innerHTML = "";
  const rows = [
    ["INT/EXT", breakdown.int_ext],
    ["Time of day", breakdown.time_of_day],
    ["Locations", breakdown.named_locations],
    ["Weather / seasonal", breakdown.weather_or_seasonal_dependencies],
    ["Public places", breakdown.public_place_dependencies],
    ["Vehicles", breakdown.vehicles],
    ["Animals", breakdown.animals],
    ["Crowds", breakdown.crowds],
    ["Special props", breakdown.special_props],
    ["Landmarks / brands", breakdown.landmarks_brands_public_figures],
    ["Time-sensitive assumptions", breakdown.time_sensitive_assumptions],
  ];
  rows.forEach(([label, value]) => {
    if (!value || (Array.isArray(value) && !value.length)) return;
    dl.appendChild(el("dt", null, label));
    dl.appendChild(el("dd", null, Array.isArray(value) ? value.join(" · ") : String(value)));
  });
}

async function analyze() {
  const screenplay = $("screenplay").value.trim();
  const errorBox = $("input-error");
  errorBox.classList.add("hidden");
  if (!screenplay) {
    errorBox.textContent = "Paste a scene before analyzing.";
    errorBox.classList.remove("hidden");
    return;
  }
  const btn = $("analyze-btn");
  btn.disabled = true;
  $("status-strip").classList.remove("hidden");
  $("brief").classList.add("hidden");
  $("progress-msg").textContent = "Parsing scene · planning bounded research · querying Parallel live search…";
  try {
    const resp = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        screenplay,
        region: $("region").value.trim() || null,
        shoot_window: $("shoot-window").value.trim() || null,
      }),
    });
    if (!resp.ok) {
      const detail = await resp.json().catch(() => ({}));
      throw new Error(detail.detail || `Request failed (${resp.status})`);
    }
    renderBrief(await resp.json());
  } catch (err) {
    errorBox.textContent = err.message;
    errorBox.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    $("status-strip").classList.add("hidden");
  }
}

function renderBrief(brief) {
  $("brief-scene-id").textContent = `SCENE ${brief.scene_id}`;
  $("brief-heading").textContent = brief.heading;
  $("brief-meta").textContent =
    [brief.region && `Region: ${brief.region}`, brief.shoot_window && `Shoot window: ${brief.shoot_window}`]
      .filter(Boolean)
      .join("  ·  ") || "";
  $("brief-stats").textContent = `RESEARCH ${brief.stats.questions_completed}/${brief.stats.questions_total} RESOLVED`;

  const board = $("factor-board");
  board.innerHTML = "";
  brief.factors.forEach((card) => board.appendChild(renderFactor(card)));

  const oqList = $("open-questions");
  oqList.innerHTML = "";
  (brief.open_questions || []).forEach((oq) => {
    const li = el("li", null, "");
    li.appendChild(document.createTextNode(`${oq.text} — `));
    li.appendChild(el("em", null, oq.reason));
    oqList.appendChild(li);
  });
  $("open-questions-wrap").classList.toggle("hidden", !(brief.open_questions || []).length);

  renderBreakdown(brief.breakdown);
  $("breakdown-wrap").classList.toggle(
    "hidden",
    !brief.breakdown || Object.keys(brief.breakdown).length === 0
  );
  $("disclaimer-text").textContent = brief.disclaimer;
  $("brief").classList.remove("hidden");
}

document.addEventListener("DOMContentLoaded", () => {
  $("analyze-btn").addEventListener("click", analyze);
  $("demo-btn").addEventListener("click", loadDemo);
  fetch("/api/disclaimer")
    .then((r) => r.json())
    .then((d) => ($("disclaimer-text").textContent = d.disclaimer))
    .catch(() => {});
});
