"use strict";

/* SmartSim front end. Plain JavaScript, no frameworks.

   - The floor plan is an SVG drawn once; render() only changes classes and
     numbers on it, so lights, the door and the AC follow the house state.
   - Every button sends a real rule-language command (turn_on(...)) or a
     simulated reading, and the Interpreter panel shows what the server did:
     tokens, AST and each visit_ call.
   - Text from the server goes in with textContent, never as HTML. */

const SVG_NS = "http://www.w3.org/2000/svg";

/* ---------- the house drawing (viewBox 0 0 1000 640) ---------- */

const ROOMS = [
  { id: "livingroom", label: "Living room", x: 40, y: 40, w: 540, h: 360, labelAt: [60, 64] },
  { id: "kitchen", label: "Kitchen", x: 580, y: 40, w: 380, h: 250, labelAt: [600, 250] },
  { id: "bedroom", label: "Bedroom", x: 580, y: 290, w: 380, h: 290, labelAt: [600, 362] },
  { id: "hallway", label: "Hallway", x: 40, y: 400, w: 540, h: 180, labelAt: [96, 428] },
];

const FURNITURE = {
  livingroom: [
    ["rect", { x: 170, y: 130, width: 270, height: 190, rx: 6, class: "soft" }], // rug
    ["rect", { x: 225, y: 50, width: 170, height: 18, rx: 3 }],                  // TV unit
    ["rect", { x: 250, y: 200, width: 120, height: 56, rx: 8 }],                 // coffee table
    ["rect", { x: 200, y: 296, width: 220, height: 64, rx: 10 }],                // sofa
    ["rect", { x: 200, y: 340, width: 220, height: 20, rx: 8 }],                 // sofa back
    ["rect", { x: 460, y: 180, width: 62, height: 62, rx: 10 }],                 // armchair
  ],
  kitchen: [
    ["rect", { x: 590, y: 48, width: 362, height: 44, rx: 3 }],                  // counter
    ["rect", { x: 908, y: 92, width: 44, height: 120, rx: 3 }],                  // counter
    ["circle", { cx: 660, cy: 70, r: 9 }], ["circle", { cx: 690, cy: 70, r: 9 }], // hob
    ["rect", { x: 670, y: 150, width: 150, height: 80, rx: 10 }],                // table
  ],
  bedroom: [
    ["rect", { x: 760, y: 360, width: 190, height: 170, rx: 6 }],                // bed
    ["rect", { x: 915, y: 375, width: 28, height: 62, rx: 6 }],                  // pillows
    ["rect", { x: 915, y: 453, width: 28, height: 62, rx: 6 }],
    ["rect", { x: 600, y: 300, width: 130, height: 34, rx: 3 }],                 // wardrobe
  ],
  hallway: [
    ["rect", { x: 110, y: 455, width: 400, height: 50, rx: 6, class: "soft" }],  // runner
    ["rect", { x: 52, y: 420, width: 26, height: 110, rx: 3 }],                  // console table
  ],
};

/* Where each device of the default house sits on the plan. */
const PLACES = {
  light_livingroom: [310, 160],
  hallway_light: [400, 440],
  AC_livingroom: [57, 160],
  front_door: [272, 552],
  hallway_sensor: [562, 418],
};

/* Environment variables that belong with a device or a room, and how to show them. */
const RELATED = {
  AC_livingroom: ["temperature_livingroom"],
  front_door: ["door_open"],
  hallway_sensor: ["motion_detected"],
};
const ROOM_VARIABLES = {
  livingroom: ["temperature_livingroom"],
  hallway: ["door_open", "motion_detected"],
};
const VARIABLES = {
  temperature_livingroom: { icon: "thermometer", label: "Room", step: 1, unit: "°" },
  door_open: { icon: "door", label: "Door open" },
  motion_detected: { icon: "person", label: "Someone here" },
};

const NIGHT_START = 19 * 60;
const NIGHT_END = 6 * 60;

/* ---------- dispatch tables, one entry per device type ---------- */

/* A device in a few words: its icon, a state and a tone ("on", "alert", "idle"). */
const DEVICE_VIEWS = {
  Light(device) {
    return { icon: "bulb", tone: device.is_on ? "on" : "idle", state: device.is_on ? `${device.brightness}%` : "Off" };
  },
  Thermostat(device) {
    return { icon: "wind", tone: device.is_on ? "on" : "idle", state: device.is_on ? `${show(device.target_temp)}°` : "Off" };
  },
  Lock(device) {
    return { icon: "lock", tone: device.is_locked ? "idle" : "alert", state: device.is_locked ? "Locked" : "Open" };
  },
  MotionSensor(device) {
    if (!device.active) return { icon: "sensor", tone: "idle", state: "Off" };
    return { icon: "sensor", tone: device.motion_detected ? "on" : "idle", state: device.motion_detected ? "Motion" : "Clear" };
  },
};

/* The settings for each device type. Every control sends a command. */
const DEVICE_CONTROLS = {
  Light(device) {
    return [
      switchRow("power", "Power", device.is_on, `turn_on(${device.id})`, `turn_off(${device.id})`),
      sliderRow("sun", "Brightness", device.brightness, (value) => `set_brightness(${device.id}, ${value})`),
    ];
  },
  Thermostat(device) {
    return [
      switchRow("power", "Power", device.is_on, `turn_on(${device.id})`, `turn_off(${device.id})`),
      row("target", "Target", stepper(device.target_temp, "°",
        { "data-command": `set_target_temp(${device.id}, ${show(device.target_temp - 0.5)})` },
        { "data-command": `set_target_temp(${device.id}, ${show(device.target_temp + 0.5)})` })),
    ];
  },
  Lock(device) {
    return [switchRow("lock", "Locked", device.is_locked, `turn_on(${device.id})`, `turn_off(${device.id})`)];
  },
  MotionSensor(device) {
    return [switchRow("sensor", "Armed", device.active, `turn_on(${device.id})`, `turn_off(${device.id})`)];
  },
};

/* How each device type is drawn on the plan: build() once, update() on every render. */
const MARKERS = {
  Light: {
    build(g) {
      g.append(svg("circle", { r: 24, class: "ring" }), svg("circle", { r: 13, class: "body" }),
        svg("circle", { r: 4, class: "glyph" }));
      const tag = svg("text", { x: 22, y: 4, class: "tag" });
      g.append(tag);
      return { tag };
    },
    update(parts, device, marker) {
      marker.classList.toggle("is-on", device.is_on);
      parts.tag.textContent = device.is_on ? `${device.brightness}%` : "";
    },
  },
  Thermostat: {
    build(g) {
      g.append(svg("rect", { x: -15, y: -54, width: 30, height: 108, rx: 12, class: "ring" }),
        svg("rect", { x: -8, y: -45, width: 16, height: 90, rx: 4, class: "body" }),
        svg("path", { d: "M-2 -30 V30 M3 -30 V30", class: "glyph" }));
      return {};
    },
    update(parts, device, marker) {
      marker.classList.toggle("is-on", device.is_on);
      plan.airflow.classList.toggle("is-on", device.is_on);
    },
  },
  Lock: {
    build(g) {
      g.append(svg("circle", { r: 24, class: "ring" }), svg("circle", { r: 15, class: "body" }),
        svg("rect", { x: -6, y: -1, width: 12, height: 9, rx: 2, class: "glyph" }));
      const shackle = svg("path", { class: "glyph" });
      g.append(shackle);
      return { shackle };
    },
    update(parts, device, marker) {
      marker.classList.toggle("is-alert", !device.is_locked);
      parts.shackle.setAttribute("d", device.is_locked ? "M-4 -1 V-5 A4 4 0 0 1 4 -5 V-1" : "M-4 -1 V-8 A4 4 0 0 1 4 -8");
    },
  },
  MotionSensor: {
    build(g) {
      g.append(svg("circle", { r: 22, class: "ring" }), svg("circle", { r: 11, class: "body" }),
        svg("path", { d: "M-5 1 A6 6 0 0 1 5 1 M-2 4 A2.5 2.5 0 0 1 2 4", class: "glyph" }));
      return {};
    },
    update(parts, device, marker) {
      marker.classList.toggle("is-on", device.active && device.motion_detected);
      marker.classList.toggle("is-disabled", !device.active);
      plan.cone.classList.toggle("is-on", device.active && device.motion_detected);
      plan.cone.classList.toggle("is-disabled", !device.active);
    },
  },
};

const GENERIC_MARKER = {
  build(g) {
    g.append(svg("circle", { r: 22, class: "ring" }), svg("circle", { r: 12, class: "body" }));
    return {};
  },
  update(parts, device, marker) {
    marker.classList.toggle("is-on", Boolean(device.is_on));
  },
};

/* ---------- small helpers ---------- */

function byId(id) {
  return document.getElementById(id);
}

/* el("p", { className: "x", text: "hi", attrs: { id: "y" } }, child, child) */
function el(tag, options, ...children) {
  const node = document.createElement(tag);
  const { className, text, attrs } = options || {};
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  if (attrs) {
    for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  }
  for (const child of children) {
    if (child) node.append(child);
  }
  return node;
}

function svg(tag, attrs, ...children) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attrs || {})) node.setAttribute(name, value);
  for (const child of children) {
    if (child) node.append(child);
  }
  return node;
}

/* Line icons, 24x24, drawn with the current text colour. */
const ring = (cx, cy, r) => `M${cx - r} ${cy}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;
const ICONS = {
  clock: [ring(12, 12, 9), "M12 7v5l3 2"],
  thermometer: ["M14 14.8V5a2 2 0 0 0-4 0v9.8a4 4 0 1 0 4 0z"],
  target: [ring(12, 12, 8), ring(12, 12, 3)],
  sun: [ring(12, 12, 4), "M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"],
  power: ["M12 3v9", "M17.7 6.3a8 8 0 1 1-11.4 0"],
  bulb: ["M9 18h6M10 21h4", "M12 3a6 6 0 0 0-3.5 10.9V16h7v-2.1A6 6 0 0 0 12 3z"],
  "bulb-off": ["M9 18h6M10 21h4", "M12 3a6 6 0 0 0-3.5 10.9V16h7v-2.1A6 6 0 0 0 12 3z", "M4 4l16 16"],
  wind: ["M3 8h10a3 3 0 1 0-3-3", "M3 12h15a3 3 0 1 1-3 3", "M3 16h7"],
  lock: ["M6 11h12v10H6z", "M8.5 11V7.5a3.5 3.5 0 0 1 7 0V11"],
  sensor: ["M5 13a7 7 0 0 1 14 0", "M8.5 13a3.5 3.5 0 0 1 7 0", ring(12, 16, 1)],
  person: [ring(12, 7, 3.5), "M5 21v-1a7 7 0 0 1 14 0v1"],
  door: ["M4 21h16", "M6 21V3h12v18", ring(14.5, 12, 0.6)],
  rules: ["M13 2L4 14h7l-1 8 9-12h-7z"],
  home: ["M3 11l9-8 9 8", "M5 10v11h14V10"],
  terminal: ["M4 17l5-5-5-5", "M12 19h8"],
  reset: ["M3 12a9 9 0 1 0 3-6.7L3 8", "M3 3v5h5"],
  plus: ["M12 5v14M5 12h14"],
  back: ["M15 18l-6-6 6-6"],
  next: ["M9 18l6-6-6-6"],
  up: ["M6 15l6-6 6 6"],
  down: ["M6 9l6 6 6-6"],
};

function icon(name) {
  return svg("svg", { class: "icon", viewBox: "0 0 24 24", "aria-hidden": "true" },
    ...(ICONS[name] || []).map((d) => svg("path", { d })));
}

function roomLabel(roomId) {
  const room = ROOMS.find((r) => r.id === roomId);
  if (room) return room.label;
  const words = String(roomId).replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/* 60.0 -> "60", true -> "true", "08:00" -> "08:00" */
function show(value) {
  if (typeof value === "number") return String(Number(value.toFixed(2)));
  return String(value);
}

function minutesOf(time) {
  const [hour, minute] = time.split(":").map(Number);
  return hour * 60 + minute;
}

/* ---------- talking to the server ---------- */

/* Resolves with the parsed JSON, or throws an Error whose message is the
   "error" text sent by the API (see docs/api.md). */
async function api(method, path, body) {
  const init = { method, headers: {} };
  if (body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(path, init);
  } catch (error) {
    throw new Error("Cannot reach the SmartSim server. Check that it is still running.");
  }

  let data = null;
  try {
    data = await response.json();
  } catch (error) {
    data = null; // the body was not JSON
  }

  if (!response.ok) {
    throw new Error(data && data.error ? data.error : `Request failed (${response.status})`);
  }
  return data;
}

function showError(message) {
  const bar = byId("app-error");
  bar.textContent = message;
  bar.hidden = false;
}

function clearError() {
  byId("app-error").hidden = true;
}

let latest = null;      // the last house state from the server

/* One API call: redraw with the new state and log what ran in the console. */
async function call(method, path, body, label) {
  try {
    const data = await api(method, path, body);
    render(data.state);
    if (data.explain) addEntry(data.explain, data.fired || [], data.state.time);
    clearError();
    return data;
  } catch (error) {
    showError(error.message);
    addEntry({ kind: "error", source: label, message: error.message }, [], latest ? latest.time : "");
    return null;
  }
}

function runCommand(command) {
  return call("POST", "/run", { command }, command);
}

function simulate(variable, value) {
  return call("POST", "/simulate", { variable, value }, `${variable} = ${value}`);
}

/* ---------- floor plan ---------- */

const plan = { root: null, rooms: {}, markers: {}, glows: {}, door: null, cone: null, airflow: null, person: null };

function buildPlan() {
  const root = svg("svg", { viewBox: "25 25 950 600", class: "plan", role: "group", "aria-label": "Floor plan" });

  const defs = svg("defs", {},
    svg("radialGradient", { id: "glow" },
      svg("stop", { offset: "0", "stop-color": "#e89b00", "stop-opacity": "0.9" }),
      svg("stop", { offset: "0.45", "stop-color": "#e89b00", "stop-opacity": "0.35" }),
      svg("stop", { offset: "1", "stop-color": "#e89b00", "stop-opacity": "0" })));
  root.append(defs);

  for (const room of ROOMS) {
    defs.append(svg("clipPath", { id: `clip-${room.id}` },
      svg("rect", { x: room.x, y: room.y, width: room.w, height: room.h })));

    const furniture = svg("g", { class: "furniture" });
    for (const [tag, attrs] of FURNITURE[room.id] || []) furniture.append(svg(tag, attrs));

    const [lx, ly] = room.labelAt;
    const label = svg("text", { x: lx, y: ly, class: "room-label" });
    label.textContent = room.label;
    const reading = svg("text", { x: lx, y: ly + 20, class: "room-reading" });
    const glows = svg("g", { "clip-path": `url(#clip-${room.id})` });
    const dark = svg("rect", { x: room.x, y: room.y, width: room.w, height: room.h, class: "dark" });

    const group = svg("g", { class: "room", "data-room": room.id, tabindex: "0", role: "button", "aria-label": room.label },
      svg("rect", { x: room.x, y: room.y, width: room.w, height: room.h, class: "floor" }),
      furniture, dark, glows, label, reading,
      svg("rect", { x: room.x + 6, y: room.y + 6, width: room.w - 12, height: room.h - 12, rx: 4, class: "room-outline" }));
    root.append(group);
    plan.rooms[room.id] = { group, dark, glows, reading };
  }

  // Walls, windows and doors sit on top of the rooms.
  root.append(svg("path", { class: "wall", d: "M150 580 H40 V40 H960 V580 H240" }));
  root.append(svg("path", { class: "wall wall-inner", d: "M40 400 H230 M330 400 H580 M580 40 V130 M580 230 V430 M580 510 V580 M580 290 H960" }));
  for (const [x, y, w, h] of [[120, 35, 90, 10], [420, 35, 90, 10], [740, 35, 110, 10], [955, 380, 10, 120], [35, 250, 10, 90]]) {
    const across = w > h;
    root.append(svg("g", { class: "window" },
      svg("rect", { x, y, width: w, height: h }),
      svg("line", across ? { x1: x, y1: y + h / 2, x2: x + w, y2: y + h / 2 } : { x1: x + w / 2, y1: y, x2: x + w / 2, y2: y + h })));
  }
  root.append(svg("path", { class: "swing", d: "M660 430 A80 80 0 0 1 580 510" }));
  root.append(svg("path", { class: "wall wall-inner", d: "M580 430 H660", style: "stroke-width:3" }));
  root.append(svg("path", { class: "swing", d: "M240 580 A90 90 0 0 0 150 490" }));
  plan.door = svg("g", { class: "door-leaf", "data-device-id": "front_door" },
    svg("rect", { x: 150, y: 576, width: 90, height: 8, rx: 2 }));
  root.append(plan.door);
  const entrance = svg("text", { x: 250, y: 612, class: "outside" });
  entrance.textContent = "Entrance";
  root.append(svg("rect", { x: 150, y: 594, width: 90, height: 18, rx: 3, fill: "#f2f2ef" }), entrance);

  // Things the environment does: air from the AC, the sensor's view, a person.
  plan.airflow = svg("g", { class: "airflow" },
    svg("path", { d: "M78 130 q25 -12 50 0 t50 0 t50 0" }),
    svg("path", { d: "M78 160 q25 -12 50 0 t50 0 t50 0" }),
    svg("path", { d: "M78 190 q25 -12 50 0 t50 0 t50 0" }));
  plan.cone = svg("path", { class: "cone", d: "M562 418 L300 580 L562 580 Z", "clip-path": "url(#clip-hallway)" });
  plan.person = svg("g", { class: "person" },
    svg("ellipse", { cx: 460, cy: 500, rx: 17, ry: 10 }),
    svg("circle", { cx: 460, cy: 500, r: 8, class: "head" }));
  root.append(plan.airflow, plan.cone, plan.person);

  plan.markerLayer = svg("g", {});
  root.append(plan.markerLayer);

  plan.root = root;
  byId("floor-plan").replaceChildren(root);
}

function placeFor(device, index) {
  if (PLACES[device.id]) return PLACES[device.id];
  // A device the plan does not know yet: line it up along its room's bottom edge.
  const room = ROOMS.find((r) => r.id === device.room);
  if (room) return [room.x + 40 + index * 50, room.y + room.h - 30];
  return [60 + index * 50, 625];
}

function updatePlan(state) {
  const night = minutesOf(state.time) >= NIGHT_START || minutesOf(state.time) < NIGHT_END;
  plan.root.classList.toggle("is-night", night);

  // Markers: create new ones, update all, drop the ones that are gone.
  const seen = new Set();
  state.devices.forEach((device, index) => {
    seen.add(device.id);
    let entry = plan.markers[device.id];
    if (!entry) {
      const [x, y] = placeFor(device, index);
      const drawer = MARKERS[device.type] || GENERIC_MARKER;
      const group = svg("g", {
        class: "marker", transform: `translate(${x} ${y})`, tabindex: "0", role: "button",
        "data-device-id": device.id, "aria-label": device.name,
      });
      entry = { group, drawer, parts: drawer.build(group) };
      plan.markerLayer.append(group);
      plan.markers[device.id] = entry;
    }
    entry.drawer.update(entry.parts, device, entry.group);
    entry.group.classList.toggle("is-selected", isSelected("device", device.id));
  });
  for (const id of Object.keys(plan.markers)) {
    if (!seen.has(id)) {
      plan.markers[id].group.remove();
      delete plan.markers[id];
    }
  }

  // Light: a glow per light, sized by brightness, and darkness at night.
  const litRooms = new Set();
  for (const device of state.devices.filter((d) => d.type === "Light")) {
    const room = plan.rooms[device.room];
    if (!room) continue;
    const [x, y] = placeFor(device, 0);
    let glow = plan.glows[device.id];
    if (!glow) {
      glow = svg("circle", { cx: x, cy: y, fill: "url(#glow)", class: "glow" });
      room.glows.append(glow);
      plan.glows[device.id] = glow;
    }
    glow.setAttribute("r", 60 + device.brightness * 1.4);
    glow.style.opacity = device.is_on ? 0.3 + device.brightness / 160 : 0;
    if (device.is_on && device.brightness > 0) litRooms.add(device.room);
  }
  for (const [id, room] of Object.entries(plan.rooms)) {
    const lit = litRooms.has(id);
    room.dark.style.opacity = night ? (lit ? 0.12 : 0.6) : 0;
    room.group.classList.toggle("is-dark", night && !lit);
    room.group.classList.toggle("is-selected", isSelected("room", id));
    room.reading.textContent = roomReading(id, state);
  }

  plan.door.classList.toggle("is-open", Boolean(state.variables.door_open));
  plan.person.classList.toggle("is-on", Boolean(state.variables.motion_detected));
}

function roomReading(roomId, state) {
  const parts = [];
  const vars = state.variables;
  if ((ROOM_VARIABLES[roomId] || []).includes("temperature_livingroom")) {
    parts.push(`${Number(vars.temperature_livingroom).toFixed(1)}°C`);
  }
  if ((ROOM_VARIABLES[roomId] || []).includes("door_open")) {
    parts.push(vars.door_open ? "door open" : "door closed");
  }
  const lights = state.devices.filter((d) => d.room === roomId && d.type === "Light");
  if (lights.length) parts.push(lights.some((d) => d.is_on) ? "light on" : "light off");
  return parts.join(" · ");
}

/* ---------- sidebar: home, a room, a device, or the rules ---------- */

let view = { kind: "home" };
let firedRuleIds = new Set();

function isSelected(kind, id) {
  return view.kind === kind && view.id === id;
}

function open(kind, id) {
  view = { kind, id };
  if (latest) render(latest);
}

/* icon + label on the left, a control on the right */
function row(iconName, label, control) {
  return el("div", { className: "row" }, icon(iconName), el("span", { className: "label", text: label }), control);
}

function switchRow(iconName, label, isOn, onCommand, offCommand) {
  const next = isOn ? offCommand : onCommand;
  return row(iconName, label, el("button", {
    className: "switch",
    attrs: { type: "button", role: "switch", "aria-checked": String(isOn), "aria-label": label, title: next, "data-command": next },
  }));
}

function sliderRow(iconName, label, value, makeCommand) {
  const shown = el("span", { className: "value", text: `${value}%` });
  const input = el("input", { attrs: { type: "range", min: 0, max: 100, step: 5, value, "aria-label": label } });
  input.addEventListener("input", () => { shown.textContent = `${input.value}%`; });
  input.addEventListener("change", () => runCommand(makeCommand(input.value)));
  return el("div", { className: "row-group" }, row(iconName, label, shown), input);
}

/* [down] value [up] - each arrow carries what it sends in data-* attributes */
function stepper(value, unit, downAttrs, upAttrs) {
  return el("div", { className: "stepper" },
    el("button", { attrs: { type: "button", "aria-label": "Lower", ...downAttrs } }, icon("down")),
    el("span", { className: "value", text: `${show(value)}${unit}` }),
    el("button", { attrs: { type: "button", "aria-label": "Raise", ...upAttrs } }, icon("up")));
}

/* A simulated reading (not a device command): a switch or up/down arrows. */
function variableRow(name) {
  const value = latest.variables[name];
  const meta = VARIABLES[name] || { icon: "target", label: name, step: 1, unit: "" };
  if (typeof value === "boolean") {
    return row(meta.icon, meta.label, el("button", {
      className: "switch",
      attrs: { type: "button", role: "switch", "aria-checked": String(value), "aria-label": meta.label, "data-variable": name, "data-value": String(!value) },
    }));
  }
  return row(meta.icon, meta.label, stepper(value, meta.unit,
    { "data-variable": name, "data-value": String(value - meta.step) },
    { "data-variable": name, "data-value": String(value + meta.step) }));
}

function viewOf(device) {
  const describe = DEVICE_VIEWS[device.type];
  return describe ? describe(device) : { icon: "target", tone: device.is_on ? "on" : "idle", state: device.is_on ? "On" : "Off" };
}

function itemButton(iconName, label, state, tone, attrs) {
  return el("button", { className: "item", attrs: { type: "button", ...attrs } },
    icon(iconName), el("span", { className: "label", text: label }),
    el("span", { className: "state", text: state, attrs: { "data-tone": tone } }));
}

function deviceItem(device) {
  const v = viewOf(device);
  return itemButton(v.icon, device.name, v.state, v.tone, { "data-open": "device", "data-id": device.id });
}

function heading(iconName, text, pill) {
  return el("div", { className: "heading" }, icon(iconName), el("h3", { text }), pill || null);
}

function backButton() {
  return el("button", { className: "back", attrs: { type: "button", "data-open": "home" } }, icon("back"), el("span", { text: "Home" }));
}

function homeView() {
  const rules = latest.rules.length;
  return [
    el("div", { className: "quick" },
      el("button", { attrs: { type: "button", "data-command": "turn_on(all_lights)" } }, icon("bulb"), el("span", { text: "All on" })),
      el("button", { attrs: { type: "button", "data-command": "turn_off(all_lights)" } }, icon("bulb-off"), el("span", { text: "All off" }))),
    el("div", { className: "list" }, ...latest.devices.map(deviceItem)),
    el("div", { className: "list" },
      itemButton("rules", "Rules", rules ? String(rules) : "", "idle", { "data-open": "rules" })),
  ];
}

function deviceView(device) {
  const v = viewOf(device);
  const controls = DEVICE_CONTROLS[device.type];
  const inspect = el("details", { className: "inspect" }, el("summary", { text: "Python object" }));
  inspect.addEventListener("toggle", () => {
    if (inspect.open) fillInspector(inspect, device.id);
  });
  return [
    backButton(),
    heading(v.icon, device.name, el("span", { className: "state", text: v.state, attrs: { "data-tone": v.tone } })),
    el("div", { className: "list" },
      ...(controls ? controls(device) : []),
      ...(RELATED[device.id] || []).map(variableRow)),
    inspect,
  ];
}

function roomView(roomId) {
  const devices = latest.devices.filter((d) => d.room === roomId);
  return [
    backButton(),
    heading("home", roomLabel(roomId)),
    (ROOM_VARIABLES[roomId] || []).length
      ? el("div", { className: "list" }, ...ROOM_VARIABLES[roomId].map(variableRow)) : null,
    devices.length
      ? el("div", { className: "list" }, ...devices.map(deviceItem))
      : el("p", { className: "empty", text: "No devices" }),
  ];
}

const EXAMPLE_RULES = [
  ["Door opens", "IF door_open THEN turn_on(hallway_light)"],
  ["Too warm", "IF temperature_livingroom > 26 THEN turn_on(AC_livingroom)"],
  ["At 22:00", "IF time == 22:00 THEN turn_off(all_lights)"],
];

/* "IF a > 1 THEN b(c)" -> two lines, keywords in bold */
function ruleText(text) {
  const match = /^\s*IF\s+(.*?)\s+THEN\s+(.*)$/i.exec(text);
  if (!match) return el("code", { text });
  return el("code", {},
    el("div", {}, el("b", { text: "IF " }), match[1]),
    el("div", {}, el("b", { text: "THEN " }), match[2]));
}

function rulesView() {
  const input = el("textarea", {
    attrs: { rows: "3", autocomplete: "off", spellcheck: "false", required: "", placeholder: "IF door_open THEN turn_on(hallway_light)", "aria-label": "New rule" },
  });
  const form = el("form", { className: "rule-form" }, input,
    el("button", { className: "primary", attrs: { type: "submit" } }, icon("plus"), el("span", { text: "Add rule" })));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    call("POST", "/add_rule", { rule: input.value.trim() }, input.value);
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });

  const examples = el("div", { className: "examples" }, ...EXAMPLE_RULES.map(([name, text]) => {
    const button = el("button", { text: name, attrs: { type: "button", title: text } });
    button.addEventListener("click", () => { input.value = text; input.focus(); });
    return button;
  }));

  const rules = latest.rules.map((rule) =>
    el("li", { className: firedRuleIds.has(rule.id) ? "fired" : "" },
      el("span", { className: "rule-id", text: `#${rule.id}` }), ruleText(rule.text),
      el("button", {
        className: "remove", text: "\u00D7",
        attrs: { type: "button", "aria-label": `Remove rule ${rule.id}`, title: "Remove", "data-remove-rule": rule.id },
      })));

  return [
    backButton(),
    heading("rules", "Rules"),
    form,
    el("div", { className: "section" },
      el("h4", { text: rules.length ? `Saved (${rules.length})` : "Saved" }),
      rules.length ? el("ul", { className: "rules-list" }, ...rules) : el("p", { className: "empty", text: "None yet" })),
    el("div", { className: "section" }, el("h4", { text: "Examples" }), examples),
  ];
}

function renderSidebar() {
  let nodes;
  const device = view.kind === "device" && latest.devices.find((d) => d.id === view.id);
  if (device) nodes = deviceView(device);
  else if (view.kind === "room") nodes = roomView(view.id);
  else if (view.kind === "rules") nodes = rulesView();
  else nodes = homeView();
  byId("details").replaceChildren(...nodes.filter(Boolean));
}

async function fillInspector(box, deviceId) {
  try {
    const { devices } = await api("GET", "/devices");
    const device = devices.find((d) => d.id === deviceId);
    if (!device) return;
    const info = device.inspect;
    const list = el("dl", { className: "kv" });
    for (const [name, value] of [
      ["type()", info.type],
      ["id()", String(info.id)],
      ["__mro__", info.mro.join(" → ")],
      ["dir()", info.public_attributes.join(", ")],
    ]) list.append(el("dt", { text: name }), el("dd", { text: value }));
    box.querySelector("dl")?.remove();
    box.append(list);
  } catch (error) {
    showError(error.message);
  }
}

function render(state) {
  latest = state;
  byId("clock").textContent = state.time;
  updatePlan(state);
  renderSidebar();
}

/* ---------- interpreter console ---------- */

function stage(title, what, open, ...content) {
  const node = el("details", { className: "stage" },
    el("summary", {}, el("span", { text: title }), el("span", { className: "what", text: what })),
    el("div", { className: "stage-body" }, ...content));
  node.open = open;
  return node;
}

function tokensView(tokens) {
  return el("div", { className: "tokens" }, ...tokens.map((token) =>
    el("span", { className: "token" }, el("small", { text: token.type }), el("span", { text: token.type === "EOF" ? "∅" : show(token.value) }))));
}

const TREE_ORDER = ["condition", "left", "right", "action", "call", "args"];

function treeItem(node, field) {
  const item = el("li", {});
  if (field) item.append(el("span", { className: "field", text: `${field}: ` }));
  item.append(el("span", { className: "node-name", text: node.node }));
  const children = [];
  for (const [key, value] of Object.entries(node)) {
    if (key === "node") continue;
    if (Array.isArray(value)) value.forEach((child, i) => children.push([`${key}[${i}]`, child, key]));
    else if (value && typeof value === "object") children.push([key, value, key]);
    else item.append(` ${key}=${show(value)}`);
  }
  children.sort((a, b) => TREE_ORDER.indexOf(a[2]) - TREE_ORDER.indexOf(b[2]));
  if (children.length) item.append(el("ul", {}, ...children.map(([name, child]) => treeItem(child, name))));
  return item;
}

function traceLine(depth, method, arg, result, helper) {
  const line = el("div", { className: helper ? "trace-line helper" : "trace-line" },
    el("span", { className: "method", text: method }),
    el("span", { className: "arg", text: arg }));
  line.style.paddingLeft = `${depth * 14}px`;
  if (result !== undefined) {
    let text = show(result);
    if (text.startsWith("ExecutionResult(")) text = "ExecutionResult";
    line.append(el("span", { className: "result", text: `→ ${text}`, attrs: { title: show(result) } }));
  }
  return line;
}

function traceView(trace, call, targets) {
  const lines = [];
  for (const step of trace) {
    lines.push(traceLine(step.depth, step.method, step.source, step.result));
    if (call && step.method === "visit_FunctionCall") {
      // What visit_FunctionCall does between its visits (see interpreter.py).
      lines.push(traceLine(step.depth + 1, "get_action", `("${call.name}")`, undefined, true));
      lines.push(traceLine(step.depth + 1, "resolve_targets", `("${call.args[0].name}")`, `[${targets.join(", ")}]`, true));
    }
  }
  if (call) {
    const values = call.args.slice(1).map((arg) => show(arg.value ?? arg.name));
    lines.push(traceLine(2, `${call.name}`, `([${targets.join(", ")}]${values.map((v) => `, ${v}`).join("")})`, undefined, true));
  }
  return el("div", { className: "trace" }, ...lines);
}

function checksView(checks, fired) {
  if (checks.length === 0) return null;
  const firedIds = new Set(fired.map((f) => f.rule_id));
  return el("ul", { className: "checks" }, ...checks.map((check) => {
    let badge;
    if (check.error) badge = el("span", { className: "badge error", text: "error", attrs: { title: check.error } });
    else badge = el("span", { className: check.value ? "badge true" : "badge", text: String(check.value) });
    const note = firedIds.has(check.id) ? el("span", { className: "badge fired", text: "fired" }) : null;
    return el("li", {},
      el("div", { className: "check-head" }, el("span", { className: "rule-id", text: `#${check.id}` }), el("code", { text: check.source }), badge, note),
      stage("steps", "", false, traceView(check.trace)));
  }));
}

function firedView(fired) {
  if (fired.length === 0) return null;
  return el("ul", { className: "fired-list" }, ...fired.map((f) =>
    el("li", { text: `#${f.rule_id} ${f.action} → ${f.targets.join(", ")}` })));
}

/* How each kind of console entry is written. */
const CONSOLE_VIEWS = {
  command(x) {
    return {
      label: "Run", source: x.source, body: [
        stage("Lexer", `${x.tokens.length} tokens`, false, tokensView(x.tokens)),
        stage("Parser", "AST", false, el("ul", { className: "tree" }, treeItem(x.tree))),
        stage("Interpreter", `${x.trace.length} visits`, true, traceView(x.trace, x.tree.call, x.targets)),
      ],
    };
  },
  rule(x) {
    return {
      label: "Rule", source: x.source, body: [
        stage("Lexer", `${x.tokens.length} tokens`, false, tokensView(x.tokens)),
        stage("Parser", "AST", true, el("ul", { className: "tree" }, treeItem(x.tree))),
      ],
    };
  },
  simulate(x, fired) {
    return {
      label: "Set", source: `${x.variable} = ${show(x.after)}`, body: [
        el("p", { className: "change", text: `${show(x.before)} → ${show(x.after)}` }),
        firedView(fired),
        checksView(x.checks, fired),
      ],
    };
  },
  tick(x, fired) {
    return {
      label: "Tick", source: `tick(${x.minutes})`, body: [
        el("p", { className: "change", text: `${x.before} → ${x.after}` }),
        firedView(fired),
        checksView(x.checks, fired),
      ],
    };
  },
  reset(x) {
    return {
      label: "Reset", source: "reset()", body: [
        el("p", { className: "change", text: "__del__ ran for:" }),
        el("ul", { className: "fired-list" }, ...x.destroyed.map((id) => el("li", { text: `Device ${id} destroyed` }))),
      ],
    };
  },
  error(x) {
    return { label: "Error", source: x.source || "", body: [el("p", { text: x.message })] };
  },
};

function addEntry(explain, fired, time) {
  const shown = CONSOLE_VIEWS[explain.kind](explain, fired);
  const entry = el("details", { className: "entry", attrs: { "data-kind": explain.kind } },
    el("summary", {},
      el("span", { className: "kind", text: shown.label }),
      el("span", { className: "src", text: shown.source, attrs: { title: shown.source } }),
      el("span", { className: "at", text: time })),
    el("div", { className: "entry-body" }, ...shown.body.filter(Boolean)));
  const list = byId("console");
  list.querySelector(".empty")?.remove();
  list.prepend(el("li", {}, entry));
  while (list.children.length > 30) list.lastElementChild.remove();

  firedRuleIds = new Set(fired.map((f) => f.rule_id));
  if (latest && view.kind === "rules") renderSidebar();
}

function clearConsole() {
  byId("console").replaceChildren(el("li", { className: "empty", text: "Nothing run yet" }));
}

/* ---------- start ---------- */

document.addEventListener("DOMContentLoaded", async () => {
  for (const slot of document.querySelectorAll("[data-icon]")) slot.replaceWith(icon(slot.dataset.icon));
  buildPlan();
  clearConsole();

  // One click handler for every button that carries a command, a value or a view.
  document.addEventListener("click", (event) => {
    const target = event.target.closest("[data-command], [data-variable], [data-open], [data-tick], [data-remove-rule]");
    if (!target) return;
    const data = target.dataset;
    if (data.command) runCommand(data.command);
    else if (data.variable) simulate(data.variable, JSON.parse(data.value));
    else if (data.open) open(data.open, data.id);
    else if (data.tick) call("POST", "/tick", { minutes: Number(data.tick) }, `tick(${data.tick})`);
    else if (data.removeRule) call("DELETE", `/rules/${data.removeRule}`, undefined, `remove rule #${data.removeRule}`);
  });

  // The plan: a device marker (or the door) opens that device, a floor opens the room.
  const pick = (event) => {
    const marker = event.target.closest("[data-device-id]");
    const room = event.target.closest("[data-room]");
    if (marker) open("device", marker.dataset.deviceId);
    else if (room) open("room", room.dataset.room);
  };
  byId("floor-plan").addEventListener("click", pick);
  byId("floor-plan").addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      pick(event);
    }
  });

  byId("command-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const input = byId("command-input");
    if (await runCommand(input.value)) input.value = "";
  });

  byId("time-form").addEventListener("submit", (event) => {
    event.preventDefault();
    simulate("time", byId("time-input").value);
  });

  byId("reset").addEventListener("click", () => call("POST", "/reset", undefined, "reset()"));
  byId("console-clear").addEventListener("click", clearConsole);

  // Open or close the whole Interpreter panel; remember the choice.
  const toggle = byId("console-toggle");
  const setConsoleOpen = (isOpen) => {
    toggle.setAttribute("aria-expanded", String(isOpen));
    byId("side").classList.toggle("console-closed", !isOpen);
    localStorage.setItem("smartsim-console", isOpen ? "open" : "closed");
  };
  toggle.addEventListener("click", () => setConsoleOpen(toggle.getAttribute("aria-expanded") !== "true"));
  setConsoleOpen(localStorage.getItem("smartsim-console") !== "closed");

  try {
    render(await api("GET", "/state"));
  } catch (error) {
    showError(error.message);
  }
});
