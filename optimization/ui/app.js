const SECTIONS = [
  {
    id: "config",
    title: "Parameters",
    hint: "Slot length cuts each open window into the time grid. Unconstrained demand ignores the demand sheet and computes the resource-only upper bound.",
  },
  {
    id: "calendar",
    title: "Operating hours",
    hint: "One row per day. Use 24-hour times, for example 08:00.",
    columns: [
      { key: "day_id", label: "Day id" },
      { key: "day_name", label: "Name" },
      { key: "open_start", label: "Open", placeholder: "08:00" },
      { key: "open_end", label: "Close", placeholder: "16:00" },
    ],
  },
  {
    id: "aircraft",
    title: "Aircraft",
    hint: "mu is the fraction still available after unplanned downtime. 1 means no unplanned downtime. Aircraft that are out of service are left out of the model.",
    columns: [
      { key: "aircraft_id", label: "Aircraft id" },
      { key: "aircraft_type", label: "Type" },
      { key: "mu", label: "Availability", type: "number", step: "0.05" },
      { key: "in_service", label: "In service", type: "check" },
    ],
  },
  {
    id: "instructors",
    title: "Instructors",
    hint: "Daily and weekly caps count occupied slots, not the number of operations.",
    columns: [
      { key: "instructor_id", label: "Instructor id" },
      { key: "name", label: "Name" },
      { key: "daily_slot_limit", label: "Daily slot cap", type: "number" },
      { key: "weekly_slot_limit", label: "Weekly slot cap", type: "number" },
    ],
  },
  {
    id: "simulators",
    title: "Simulators",
    hint: "Simulators that are out of service are left out of the model.",
    columns: [
      { key: "simulator_id", label: "Simulator id" },
      { key: "name", label: "Name" },
      { key: "in_service", label: "In service", type: "check" },
    ],
  },
  {
    id: "users",
    title: "Users",
    hint: "People who book resources. Training progress is not required. Daily and weekly caps count occupied slots.",
    columns: [
      { key: "user_id", label: "User id" },
      { key: "name", label: "Name" },
      { key: "daily_slot_limit", label: "Daily slot cap", type: "number" },
      { key: "weekly_slot_limit", label: "Weekly slot cap", type: "number" },
    ],
  },
  {
    id: "operation_types",
    title: "Operation types",
    hint: "Duration is in slots. Dual usually needs an instructor and an aircraft, solo needs an aircraft, and sim needs an instructor and a simulator.",
    columns: [
      { key: "operation_id", label: "Operation id" },
      { key: "name", label: "Name" },
      { key: "kind", label: "Kind", type: "select", options: ["air_dual", "air_solo", "sim"] },
      { key: "duration_slots", label: "Slots", type: "number" },
      { key: "weight", label: "Weight", type: "number", step: "0.1" },
      { key: "requires_instructor", label: "Instructor", type: "check" },
      { key: "requires_aircraft", label: "Aircraft", type: "check" },
      { key: "requires_simulator", label: "Simulator", type: "check" },
    ],
  },
  {
    id: "aircraft_capability",
    title: "Aircraft capability",
    hint: "Leave this empty if every in-service aircraft can fly every operation type.",
    columns: [
      { key: "aircraft_id", label: "Aircraft id" },
      { key: "operation_id", label: "Operation id" },
    ],
  },
  {
    id: "instructor_capability",
    title: "Instructor capability",
    hint: "Leave this empty if every instructor can teach every operation type.",
    columns: [
      { key: "instructor_id", label: "Instructor id" },
      { key: "operation_id", label: "Operation id" },
    ],
  },
  {
    id: "simulator_capability",
    title: "Simulator capability",
    hint: "Leave this empty if every simulator can run every operation type.",
    columns: [
      { key: "simulator_id", label: "Simulator id" },
      { key: "operation_id", label: "Operation id" },
    ],
  },
  {
    id: "demand",
    title: "Demand",
    hint: "Maximum number of times each user may complete each operation in this horizon.",
    columns: [
      { key: "user_id", label: "User id" },
      { key: "operation_id", label: "Operation id" },
      { key: "max_count", label: "Max count", type: "number" },
    ],
  },
  {
    id: "weather",
    title: "Weather",
    hint: "Omega is from 0 to 1. Zero means an air operation cannot start in that slot. Leave start blank to apply the value to the whole day.",
    columns: [
      { key: "day_id", label: "Day id" },
      { key: "start", label: "Start", placeholder: "12:00" },
      { key: "omega", label: "Flyable fraction", type: "number", step: "0.1" },
    ],
  },
  {
    id: "planned_maintenance",
    title: "Planned maintenance",
    hint: "The aircraft cannot fly during this window. Simulator sessions are not affected.",
    columns: [
      { key: "aircraft_id", label: "Aircraft id" },
      { key: "day_id", label: "Day id" },
      { key: "start", label: "Start", placeholder: "08:00" },
      { key: "end", label: "End", placeholder: "10:00" },
    ],
  },
  {
    id: "availability_user",
    title: "User availability",
    hint: "Leave this empty if everyone is available during open hours. After any row is entered, people not listed are unavailable in the remaining slots.",
    columns: [
      { key: "user_id", label: "User id" },
      { key: "day_id", label: "Day id" },
      { key: "start", label: "Start", placeholder: "08:00" },
      { key: "end", label: "End", placeholder: "16:00" },
      { key: "available", label: "Available", type: "check" },
    ],
  },
  {
    id: "availability_instructor",
    title: "Instructor availability",
    hint: "Leave this empty if every instructor is available during open hours. After any row is entered, instructors not listed are unavailable in the remaining slots.",
    columns: [
      { key: "instructor_id", label: "Instructor id" },
      { key: "day_id", label: "Day id" },
      { key: "start", label: "Start", placeholder: "08:00" },
      { key: "end", label: "End", placeholder: "16:00" },
      { key: "available", label: "Available", type: "check" },
    ],
  },
  {
    id: "availability_aircraft",
    title: "Aircraft availability",
    hint: "Use this for downtime other than planned maintenance. Leave it empty if aircraft are available except during maintenance.",
    columns: [
      { key: "aircraft_id", label: "Aircraft id" },
      { key: "day_id", label: "Day id" },
      { key: "start", label: "Start", placeholder: "08:00" },
      { key: "end", label: "End", placeholder: "16:00" },
      { key: "available", label: "Available", type: "check" },
    ],
  },
  {
    id: "availability_simulator",
    title: "Simulator availability",
    hint: "Use this when simulator hours differ from the flight line. Leave it empty if simulators are available during open hours.",
    columns: [
      { key: "simulator_id", label: "Simulator id" },
      { key: "day_id", label: "Day id" },
      { key: "start", label: "Start", placeholder: "08:00" },
      { key: "end", label: "End", placeholder: "16:00" },
      { key: "available", label: "Available", type: "check" },
    ],
  },
];

const state = {
  active: "calendar",
  result: null,
  config: {
    slot_minutes: 60,
    default_omega: 1,
    default_mu: 1,
    demand_mode: "sheet",
    time_limit_seconds: 60,
    solver_name: "PULP_CBC_CMD",
  },
};

for (const section of SECTIONS) {
  if (section.id !== "config") state[section.id] = [];
}

function isOn(value) {
  return value === true || value === 1 || value === "1" || value === "true" || value === "yes";
}

function blankRow(section) {
  const row = {};
  for (const column of section.columns) {
    if (column.type === "check") row[column.key] = column.key === "available" || column.key === "in_service" ? 1 : 0;
    else row[column.key] = "";
  }
  return row;
}

function field(sectionId, rowIndex, column, value) {
  const common = `data-section="${sectionId}" data-key="${column.key}" ${rowIndex === null ? "" : `data-row="${rowIndex}"`}`;
  if (column.type === "check") {
    return `<input type="checkbox" ${common} ${isOn(value) ? "checked" : ""}>`;
  }
  if (column.type === "select") {
    const options = column.options.map((option) => `<option ${option === value ? "selected" : ""}>${option}</option>`).join("");
    return `<select ${common}>${options}</select>`;
  }
  const type = column.type === "number" ? "number" : "text";
  const step = column.step ? `step="${column.step}"` : "";
  const placeholder = column.placeholder ? `placeholder="${column.placeholder}"` : "";
  return `<input type="${type}" ${step} ${placeholder} ${common} value="${escapeAttr(value)}">`;
}

function escapeAttr(value) {
  return String(value ?? "").replace(/&/g, "&amp;").replace(/"/g, "&quot;");
}

function escapeHtml(value) {
  return String(value ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;");
}

function renderNav() {
  const nav = document.querySelector("#nav");
  const items = SECTIONS.map((section) => {
    const active = section.id === state.active ? "active" : "";
    return `<button type="button" class="${active}" data-nav="${section.id}">${section.title}</button>`;
  });
  if (state.result) {
    items.push(`<button type="button" class="${state.active === "result" ? "active" : ""}" data-nav="result">Result</button>`);
  }
  nav.innerHTML = items.join("");
}

function renderTable(section) {
  const rows = state[section.id];
  const head = section.columns.map((column) => `<th>${column.label}</th>`).join("") + "<th></th>";
  const body = rows.map((row, index) => {
    const cells = section.columns.map((column) => `<td>${field(section.id, index, column, row[column.key])}</td>`).join("");
    return `<tr>${cells}<td><button type="button" class="text" data-remove="${section.id}" data-row="${index}">Delete</button></td></tr>`;
  }).join("");
  const empty = rows.length ? "" : `<p class="empty">No rows yet.</p>`;
  return `${empty}<table><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`;
}

function renderConfig() {
  const fields = [
    { key: "slot_minutes", label: "Slot length (minutes)", type: "number" },
    { key: "default_omega", label: "Default flyable fraction", type: "number", step: "0.1" },
    { key: "default_mu", label: "Default unplanned availability", type: "number", step: "0.1" },
    { key: "demand_mode", label: "Demand mode", type: "select", options: ["sheet", "unconstrained"] },
    { key: "time_limit_seconds", label: "Time limit (seconds)", type: "number" },
    { key: "solver_name", label: "Solver" },
  ];
  return `<div class="panel"><h2>Parameters</h2><p class="hint">${SECTIONS[0].hint}</p><table><tbody>${
    fields.map((column) => `<tr><th>${column.label}</th><td>${field("config", null, column, state.config[column.key])}</td></tr>`).join("")
  }</tbody></table></div>`;
}

function renderSection() {
  if (state.active === "result") {
    renderResult();
    return;
  }
  if (state.active === "config") {
    document.querySelector("#main").innerHTML = renderConfig();
    return;
  }
  const section = SECTIONS.find((item) => item.id === state.active);
  document.querySelector("#main").innerHTML = `
    <div class="panel">
      <h2>${section.title}</h2>
      <p class="hint">${section.hint}</p>
      <div class="toolbar"><button type="button" id="add-row">Add row</button></div>
      ${renderTable(section)}
    </div>`;
}

function occupiedIndexes(slots, assignment) {
  return slots
    .map((slot, index) => ({ slot, index }))
    .filter(({ slot }) => slot.day_id === assignment.day_id && assignment.start <= slot.start && slot.end <= assignment.end)
    .map(({ index }) => index);
}

function paintRow(slots, assignments, labelFor) {
  const cells = slots.map(() => null);
  for (const assignment of assignments) {
    const indexes = occupiedIndexes(slots, assignment);
    if (!indexes.length) continue;
    cells[indexes[0]] = {
      colspan: indexes.length,
      label: labelFor(assignment),
      kind: assignment.kind,
    };
    for (const index of indexes.slice(1)) cells[index] = "skip";
  }
  return cells.map((cell) => {
    if (cell === "skip") return "";
    if (!cell) return "<td></td>";
    return `<td class="bar-${cell.kind}" colspan="${cell.colspan}">${escapeHtml(cell.label)}</td>`;
  }).join("");
}

function renderGantt(result) {
  const slots = result.slots;
  if (!slots.length) return `<p class="empty">This solve has no time slots.</p>`;
  const dayHead = slots.map((slot, index) => {
    const label = index === 0 || slots[index - 1].day_id !== slot.day_id ? slot.day_id : "";
    return `<th class="day">${escapeHtml(label)}</th>`;
  }).join("");
  const timeHead = slots.map((slot) => `<th>${escapeHtml(slot.start)}</th>`).join("");
  const blocks = [
    ["Aircraft", result.resources.aircraft, "aircraft_id"],
    ["Instructors", result.resources.instructors, "instructor_id"],
    ["Simulators", result.resources.simulators, "simulator_id"],
    ["Users", result.resources.users, "user_id"],
  ];
  const body = blocks.map(([title, resources, fieldName]) => {
    const header = `<tr class="group"><td class="resource">${title}</td><td colspan="${slots.length}"></td></tr>`;
    const rows = resources.map((resource) => {
      const mine = result.schedule.filter((row) => row[fieldName] === resource.id);
      const labelFor = fieldName === "user_id"
        ? (row) => [row.operation_id, row.aircraft_id, row.instructor_id, row.simulator_id].filter(Boolean).join(" ")
        : (row) => `${row.user_id} ${row.operation_id}`;
      const name = resource.name && resource.name !== resource.id ? ` ${resource.name}` : "";
      return `<tr><td class="resource">${escapeHtml(resource.id)}${escapeHtml(name)}</td>${paintRow(slots, mine, labelFor)}</tr>`;
    }).join("");
    return header + rows;
  }).join("");
  return `
    <div class="gantt-wrap">
      <table class="gantt">
        <thead>
          <tr><th class="resource">Resource</th>${dayHead}</tr>
          <tr><th class="resource"></th>${timeHead}</tr>
        </thead>
        <tbody>${body}</tbody>
      </table>
    </div>
    <div class="legend">
      <span><i class="swatch-dual"></i>Dual</span>
      <span><i class="swatch-solo"></i>Solo</span>
      <span><i class="swatch-sim"></i>Simulator</span>
    </div>`;
}

function renderResult() {
  const result = state.result;
  if (!result) return;
  const schedule = result.schedule.map((row) => `
    <tr>
      <td>${escapeHtml(row.day_id)}</td>
      <td>${escapeHtml(row.start)}–${escapeHtml(row.end)}</td>
      <td>${escapeHtml(row.user_id)}</td>
      <td>${escapeHtml(row.operation_id)}</td>
      <td>${escapeHtml(row.kind)}</td>
      <td>${escapeHtml(row.instructor_id)}</td>
      <td>${escapeHtml(row.aircraft_id)}</td>
      <td>${escapeHtml(row.simulator_id)}</td>
    </tr>`).join("");
  const notes = (result.notes || []).map((note) => `<p class="notes">${escapeHtml(note)}</p>`).join("");
  document.querySelector("#main").innerHTML = `
    <div class="cards">
      <div class="card"><span>Status</span><strong>${escapeHtml(result.status)}</strong></div>
      <div class="card"><span>Q</span><strong>${escapeHtml(result.objective)}</strong></div>
      <div class="card"><span>Operations</span><strong>${escapeHtml(result.n_assignments)}</strong></div>
      <div class="card"><span>Variables</span><strong>${escapeHtml(result.n_variables)}</strong></div>
      <div class="card"><span>Constraints</span><strong>${escapeHtml(result.n_constraints)}</strong></div>
    </div>
    ${notes}
    <div class="panel" style="margin-bottom:16px">
      <h2>Gantt chart</h2>
      ${renderGantt(result)}
    </div>
    <div class="panel">
      <h2>Schedule</h2>
      <table>
        <thead><tr><th>Day</th><th>Time</th><th>User</th><th>Operation</th><th>Kind</th><th>Instructor</th><th>Aircraft</th><th>Simulator</th></tr></thead>
        <tbody>${schedule || `<tr><td colspan="8" class="empty">No operations were scheduled.</td></tr>`}</tbody>
      </table>
    </div>`;
}

function showBanner(message) {
  const banner = document.querySelector("#banner");
  if (!message) {
    banner.hidden = true;
    banner.textContent = "";
    return;
  }
  banner.hidden = false;
  banner.textContent = message;
}

function render() {
  renderNav();
  if (state.active === "result") renderResult();
  else renderSection();
}

function applyPayload(payload) {
  state.config = { ...state.config, ...(payload.config || {}) };
  for (const section of SECTIONS) {
    if (section.id !== "config") state[section.id] = payload[section.id] || [];
  }
}

function collectPayload() {
  const payload = { config: state.config };
  for (const section of SECTIONS) {
    if (section.id !== "config") payload[section.id] = state[section.id];
  }
  return payload;
}

document.querySelector("#nav").addEventListener("click", (event) => {
  const button = event.target.closest("[data-nav]");
  if (!button) return;
  state.active = button.dataset.nav;
  render();
});

document.querySelector("#main").addEventListener("input", (event) => {
  const input = event.target;
  const sectionId = input.dataset.section;
  const key = input.dataset.key;
  if (!sectionId || !key) return;
  const value = input.type === "checkbox" ? (input.checked ? 1 : 0) : input.value;
  if (sectionId === "config") state.config[key] = value;
  else state[sectionId][Number(input.dataset.row)][key] = value;
});

document.querySelector("#main").addEventListener("click", (event) => {
  if (event.target.id === "add-row") {
    const section = SECTIONS.find((item) => item.id === state.active);
    state[section.id].push(blankRow(section));
    render();
    return;
  }
  const remove = event.target.closest("[data-remove]");
  if (!remove) return;
  state[remove.dataset.remove].splice(Number(remove.dataset.row), 1);
  render();
});

const EXAMPLES = {
  small: "Three days, two aircraft, two instructors, one simulator, and six users. Solve it, then read the blue, green, and orange bars.",
  "add-user": "Same as the small example. U7 has demand and availability, so U7 is scheduled. U8 is only a name, so that row stays empty.",
  "clear-weather": "Same as the small example, except D2 12:00 is flyable. Solve both and compare the Gantt. Q stays 21 because other limits are already full.",
  "full-week": "Five weekdays, four aircraft, four instructors, two simulators, and twelve users. The solver maximizes the total number of operations.",
  airport: "OSU Airport fleet and dispatch hours. Eight aircraft are down this week, and two are day-only. Instructors, users, and demand are blank for staff to fill.",
};

document.querySelector(".examples").addEventListener("click", async (event) => {
  const button = event.target.closest("[data-example]");
  if (!button) return;
  const name = button.dataset.example;
  showBanner("");
  const response = await fetch(`/api/example?name=${name}`);
  const payload = await response.json();
  if (!response.ok) {
    showBanner(payload.error || "The example could not be loaded.");
    return;
  }
  applyPayload(payload);
  state.active = "calendar";
  state.result = null;
  document.querySelectorAll(".examples button").forEach((item) => item.classList.remove("active"));
  button.classList.add("active");
  document.querySelector("#example-note").textContent = EXAMPLES[name];
  render();
});

document.querySelector("#solve").addEventListener("click", async () => {
  const button = document.querySelector("#solve");
  button.disabled = true;
  button.textContent = "Solving…";
  showBanner("");
  try {
    const response = await fetch("/api/solve", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(collectPayload()),
    });
    const payload = await response.json();
    if (!response.ok) {
      showBanner(payload.error || "The solve failed.");
      return;
    }
    state.result = payload;
    state.active = "result";
    render();
  } catch (error) {
    showBanner(String(error));
  } finally {
    button.disabled = false;
    button.textContent = "Solve";
  }
});

render();
