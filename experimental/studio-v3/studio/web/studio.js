"use strict";

const $ = (selector) => document.querySelector(selector);
const all = (selector) => [...document.querySelectorAll(selector)];
const fragment = location.hash.slice(1);
if (fragment) {
  sessionStorage.setItem("studio-session", fragment);
  history.replaceState(null, "", "/");
}

let project = null;
let activeScene = null;
let library = {};
let sequence = [];
let previewUrl = null;
let dirty = false;

async function api(path, data, binary = false, file = false) {
  const headers = { Authorization: `Bearer ${sessionStorage.getItem("studio-session") || ""}` };
  const request = { headers };
  if (data !== undefined) {
    request.method = "POST";
    headers["Content-Type"] = binary ? "application/octet-stream" : "application/json";
    request.body = binary ? data : JSON.stringify(data);
  }
  const response = await fetch(`/api${path}`, request);
  if (!response.ok) throw new Error((await response.json()).error);
  return file ? response.blob() : response.json();
}

function notice(message, error = false) {
  const box = $("#notice");
  box.hidden = !message;
  box.textContent = message;
  box.classList.toggle("error", error);
}

function event(selector, kind, callback) {
  $(selector).addEventListener(kind, async (ev) => {
    try {
      await callback(ev);
    } catch (error) {
      notice(error.message, true);
    }
  });
}

function button(text, callback) {
  const node = document.createElement("button");
  node.type = "button";
  node.textContent = text;
  node.addEventListener("click", async () => {
    try { await callback(); }
    catch (error) { notice(error.message, true); }
  });
  return node;
}

function option(value, text) {
  return new Option(text, value);
}

function show(tab) {
  for (const section of all("main > section")) section.hidden = section.id !== tab;
  for (const node of all("nav button")) {
    if (node.dataset.tab === tab) node.setAttribute("aria-current", "page");
    else node.removeAttribute("aria-current");
  }
  if (tab === "motion") loadSequence(activeScene);
}

function scene() {
  return project?.scenes.find((value) => value.id === activeScene);
}

function changed() {
  dirty = true;
  $("#save").textContent = "Guardar cambios";
}

function unchanged() {
  dirty = false;
  $("#save").textContent = "Guardar";
}

function discardOk() {
  return !dirty || confirm("Hay cambios sin guardar. ¿Quieres descartarlos?");
}

function hidePreview() {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  $("#preview-box").hidden = true;
  $("#preview-box").replaceChildren();
}

function drawScene() {
  const edited = scene();
  $("#scene-editor").disabled = !edited;
  $("#scene-render").disabled = !edited?.visual;
  $("#scene-id").textContent = edited?.id || "";
  $("#narration").value = edited?.narration || "";
  $("#prompt").value = edited?.visual_prompt || "";
  $("#duration").value = edited?.duration_ms ?? "";
  $("#resolved").textContent = "";
  $("#visual").value = "";
  $("#audio").value = "";
  $("#media").textContent = edited?.visual
    ? `${edited.visual.files.length} recurso(s) · ${edited.visual.kind}${edited.audio ? " · audio" : ""}` : "Sin recurso visual";
  $("#preview").disabled = !edited?.visual;
  hidePreview();
  const nodes = (project?.scenes || []).map((value, index) => {
    const item = document.createElement("li");
    const row = button(`Escena ${index + 1} · ${value.duration_ms} ms`, () => {
      if (!$("#duration").reportValidity()) return;
      activeScene = value.id;
      drawScene();
    });
    row.setAttribute("aria-pressed", String(activeScene === value.id));
    item.append(row);
    return item;
  });
  $("#scenes").replaceChildren(...nodes);
}

function drawProject() {
  $("#project-editor").disabled = !project;
  for (const target of ["#save", "#add"]) $(target).disabled = !project;
  $("#title").value = project?.title || "";
  $("#synopsis").value = project?.synopsis || "";
  drawScene();
}

async function refreshProjects() {
  const list = await api("/projects");
  $("#projects").replaceChildren(option("", "Selecciona un proyecto"), ...list.map((item) => option(item.id, item.title)));
  $("#projects").value = project?.id || "";
}

async function save() {
  if (!project) return;
  if (!$("#duration").reportValidity()) throw new Error("Corrige la duración de la escena");
  if (dirty) {
    project = await api(`/projects/${project.id}`, project);
    unchanged();
    await refreshProjects();
  }
}

function modifyOrder(direction) {
  if (!$("#duration").reportValidity()) return;
  const index = project.scenes.findIndex((item) => item.id === activeScene);
  if (index === -1 || !project.scenes[index + direction]) return;
  [project.scenes[index], project.scenes[index + direction]] = [project.scenes[index + direction], project.scenes[index]];
  changed();
  drawScene();
}

async function upload(file, projectId) {
  const extension = file.name.split(".").pop().toLowerCase();
  return (await api(`/projects/${projectId}/media/${encodeURIComponent(extension)}`, file, true)).name;
}

async function queue(single = false, start = false) {
  const sceneId = single ? activeScene : null;
  await save();
  const result = await api(`/projects/${project.id}/render`, { scene_id: sceneId });
  if (start) await api("/jobs/run", {});
  await refreshJobs();
  notice(`Trabajo ${result.id} agregado a la cola`);
}

async function refreshJobs() {
  const jobs = await api("/jobs");
  const states = { queued: "En espera", running: "En proceso", done: "Terminado", failed: "Falló", cancelled: "Cancelado" };
  const items = jobs.slice().reverse().map((job) => {
    const item = document.createElement("li");
    item.textContent = `Trabajo ${job.id} · ${states[job.status] || job.status}`;
    if (job.error) item.append(` · ${job.error}`);
    if (job.status === "queued") item.append(button("Cancelar", async () => {
      await api(`/jobs/cancel/${job.id}`, {});
      await refreshJobs();
    }));
    const output = job.output;
    if (job.status === "done" && output) item.append(button("Descargar WebM", async () => {
      const blob = await api(`/projects/${output.project}/file/${output.file}`, undefined, false, true);
      const anchor = document.createElement("a");
      anchor.download = `studio-${job.id}.webm`;
      anchor.href = URL.createObjectURL(blob);
      anchor.click();
      setTimeout(() => URL.revokeObjectURL(anchor.href), 5000);
    }));
    return item;
  });
  if (!items.length) {
    const item = document.createElement("li");
    item.textContent = "Sin trabajos";
    items.push(item);
  }
  const focused = $("#jobs").contains(document.activeElement);
  if (!focused) $("#jobs").replaceChildren(...items);
}

function drawLibrary() {
  const values = Object.values(library);
  $("#references").replaceChildren(option("", "Insertar @"), ...values.map((entry) => option(entry.id, entry.id)));
  for (const kind of ["character", "environment"]) {
    const form = $(`form[data-kind="${kind}"]`);
    const list = $(`#${kind}-list`);
    list.replaceChildren(...values.filter((entry) => entry.kind === kind).map((entry) => {
      const item = document.createElement("li");
      item.append(button(`${entry.id} · ${entry.name}`, () => {
        for (const field of ["id", "name", "description"]) form.elements[field].value = entry[field];
      }));
      return item;
    }));
  }
}

function loadSequence(id) {
  const scenes = project?.scenes || [];
  $("#motion-scene").replaceChildren(option("", "Selecciona una escena"), ...scenes.map((value, index) => option(value.id, `Escena ${index + 1}`)));
  $("#motion-scene").value = id || "";
  const current = scenes.find((value) => value.id === id);
  sequence = current?.visual?.kind === "sequence" ? [...current.visual.files] : [];
  drawSequence();
}

function drawSequence() {
  const id = $("#motion-scene").value;
  $("#frames").disabled = !id;
  $("#return-motion").disabled = !id || !sequence.length;
  $("#frame-list").replaceChildren(...sequence.map((name, index) => {
    const item = document.createElement("li");
    item.textContent = `Fotograma ${index + 1} · ${name.split("/").pop().slice(-12)}`;
    if (index > 0) item.append(button("Subir", () => {
      [sequence[index - 1], sequence[index]] = [sequence[index], sequence[index - 1]];
      drawSequence();
    }));
    item.append(button("Quitar", () => {
      sequence.splice(index, 1);
      drawSequence();
    }));
    return item;
  }));
}

for (const element of all("nav button")) element.addEventListener("click", () => show(element.dataset.tab));
event("#create", "click", async () => {
  if (!discardOk()) return;
  project = await api("/projects", {});
  activeScene = null;
  unchanged();
  drawProject();
  await refreshProjects();
  $("#title").focus();
});
event("#projects", "change", async (ev) => {
  if (!discardOk()) { ev.target.value = project?.id || ""; return; }
  project = ev.target.value ? await api(`/projects/${ev.target.value}`) : null;
  activeScene = project?.scenes[0]?.id || null;
  unchanged();
  drawProject();
});
event("#save", "click", async () => { await save(); notice("Proyecto guardado"); });
event("#add", "click", () => {
  if (!$("#duration").reportValidity()) return;
  activeScene = crypto.randomUUID();
  project.scenes.push({ id: activeScene, duration_ms: 4000, status: "draft" });
  changed();
  drawScene();
});
event("#duplicate", "click", () => {
  if (!$("#duration").reportValidity()) return;
  const copy = structuredClone(scene());
  copy.id = crypto.randomUUID();
  project.scenes.splice(project.scenes.findIndex((item) => item.id === activeScene) + 1, 0, copy);
  activeScene = copy.id;
  changed();
  drawScene();
});
event("#remove", "click", () => {
  if (!confirm("¿Quitar esta escena del proyecto?")) return;
  const index = project.scenes.findIndex((item) => item.id === activeScene);
  project.scenes.splice(index, 1);
  activeScene = project.scenes[Math.min(index, project.scenes.length - 1)]?.id || null;
  changed();
  drawScene();
});
event("#up", "click", () => modifyOrder(-1));
event("#down", "click", () => modifyOrder(1));
for (const key of ["title", "synopsis"]) event(`#${key}`, "input", (ev) => {
  project[key] = ev.target.value;
  changed();
});
for (const [id, key] of [["narration", "narration"], ["prompt", "visual_prompt"], ["duration", "duration_ms"]]) {
  event(`#${id}`, "input", (ev) => {
    scene()[key] = id === "duration" ? ev.target.valueAsNumber : ev.target.value;
    changed();
  });
}
for (const kind of ["visual", "audio"]) event(`#${kind}`, "change", async (ev) => {
  const file = ev.target.files[0];
  if (!file) return;
  const target = scene();
  const name = await upload(file, project.id);
  if (kind === "visual") {
    const clip = /\.(webm|mkv|mp4|mov)$/i.test(file.name);
    target.visual = { kind: clip ? "clip" : "image", files: [name] };
  } else {
    target.audio = name;
  }
  changed();
  drawScene();
});
event("#bundled", "change", async (ev) => {
  const name = ev.target.value;
  if (!name) return;
  const target = scene();
  const saved = await api(`/projects/${project.id}/bundled`, { name });
  if (name.toLowerCase().endsWith(".mp3")) target.audio = saved.name;
  else target.visual = { kind: "image", files: [saved.name] };
  ev.target.value = "";
  changed();
  drawScene();
});
event("#preview", "click", async () => {
  const visual = scene().visual;
  const blob = await api(`/projects/${project.id}/file/${visual.files[0]}`, undefined, false, true);
  hidePreview();
  previewUrl = URL.createObjectURL(blob);
  const preview = document.createElement(visual.kind === "clip" ? "video" : "img");
  if (visual.kind === "clip") preview.controls = true;
  else preview.alt = "Vista previa de la escena";
  preview.src = previewUrl;
  $("#preview-box").append(preview);
  $("#preview-box").hidden = false;
});
event("#references", "change", (ev) => {
  if (!ev.target.value) return;
  $("#prompt").value = `${$("#prompt").value.trimEnd()} ${ev.target.value}`.trimStart();
  scene().visual_prompt = $("#prompt").value;
  $("#prompt").focus();
  ev.target.value = "";
  changed();
});
event("#resolve", "click", async () => {
  const target = scene();
  const result = await api("/resolve", { prompt: target.visual_prompt || "" });
  target.characters = result.known.filter((item) => item.kind === "character").map((item) => item.id);
  target.environments = result.known.filter((item) => item.kind === "environment").map((item) => item.id);
  $("#resolved").textContent = [
    ...result.known.map((item) => `${item.id}: ${item.description || item.name}`),
    ...result.unknown.map((item) => `${item} sin resolver`),
  ].join(" · ") || "Sin referencias";
  changed();
});
event("#scene-render", "click", () => queue(true, true));
event("#enqueue", "click", () => queue());
event("#render", "click", () => queue(false, true));
event("#run", "click", () => api("/jobs/run", {}));
event("#motion-open", "click", () => show("motion"));
event("#motion-scene", "change", (ev) => loadSequence(ev.target.value));
event("#frames", "change", async (ev) => {
  const files = [...ev.target.files];
  const target = $("#motion-scene").value;
  const names = [];
  for (const file of files) names.push(await upload(file, project.id));
  if (target === $("#motion-scene").value) {
    sequence.push(...names);
    ev.target.value = "";
    drawSequence();
  }
});
event("#return-motion", "click", async () => {
  const id = $("#motion-scene").value;
  const target = project.scenes.find((value) => value.id === id);
  target.visual = { kind: "sequence", files: [...sequence] };
  activeScene = id;
  changed();
  await save();
  show("studio");
  drawScene();
  notice("Secuencia guardada en la escena original");
});
for (const form of all("form.library")) form.addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try {
    library = await api("/library", { ...Object.fromEntries(new FormData(form)), kind: form.dataset.kind });
    drawLibrary();
    notice("Biblioteca guardada");
  } catch (error) {
    notice(error.message, true);
  }
});
event("#profile", "submit", async (ev) => {
  ev.preventDefault();
  const data = Object.fromEntries(new FormData(ev.target));
  for (const key of ["width", "height", "fps"]) data[key] = Number(data[key]);
  await api("/profile", data);
  notice("Perfil guardado");
});
window.addEventListener("beforeunload", (ev) => {
  if (dirty) ev.preventDefault();
});

async function initialize() {
  try {
    await refreshProjects();
    library = await api("/library");
    drawLibrary();
    const bundled = await api("/bundled");
    for (const name of bundled) $("#bundled").add(new Option(name, name));
    $("#bundled-label").hidden = bundled.length === 0;
    const profile = await api("/profile");
    for (const [key, value] of Object.entries(profile)) $("#profile").elements[key].value = value;
    await refreshJobs();
    setInterval(() => refreshJobs().catch(() => {}), 1500);
  } catch (error) {
    notice(error.message, true);
  }
}
initialize();
