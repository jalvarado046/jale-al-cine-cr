/* Jale al cine CR — frontend estático. Solo lee data/cartelera.json. */
(() => {
  "use strict";

  const TZ = "America/Costa_Rica";
  const ZONAS = ["San José", "Heredia", "Alajuela", "Cartago", "Zona norte", "Guanacaste", "Limón"];
  const CADENAS = { cinepolis: "Cinépolis", cinemark: "Cinemark", nova: "Nova", ccm: "CCM", magaly: "Magaly" };
  const IDIOMAS = [["", "Todos"], ["es", "En español"], ["sub", "Subtitulada"]];
  const PRONTO_MIN = 90;
  const GUARDADO = "jale-filtros-v1";

  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const sinTildes = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

  const base = { dia: null, vista: "peliculas", zona: "", cadenas: [], idioma: "", solo3d: false, vip: false, premium: false, ocultar: true, q: "" };
  let st = { ...base, ...leer() };
  let D = null; // datos
  let cines = {}, pelis = {}, premium = new Set(), nombresCine = new Set();

  function leer() { try { return JSON.parse(localStorage.getItem(GUARDADO)) || {}; } catch { return {}; } }
  function guardar() { const { q, dia, ...resto } = st; localStorage.setItem(GUARDADO, JSON.stringify(resto)); }

  // ---------------------------------------------------------------- tiempo (hora de Costa Rica)
  function ahora() {
    const p = new Intl.DateTimeFormat("en-CA", { timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(new Date());
    const g = (t) => p.find((x) => x.type === t).value;
    return { fecha: `${g("year")}-${g("month")}-${g("day")}`, min: +g("hour") * 60 + +g("minute") };
  }
  const minutos = (h) => { const [a, b] = h.split(":").map(Number); return a * 60 + b; };
  const sumarDia = (iso, n) => { const d = new Date(iso + "T12:00:00Z"); d.setUTCDate(d.getUTCDate() + n); return d.toISOString().slice(0, 10); };
  function hora12(h) {
    let [a, b] = h.split(":").map(Number);
    const suf = a >= 12 ? "pm" : "am";
    a = a % 12 || 12;
    return `${a}:${String(b).padStart(2, "0")}<small>${suf}</small>`;
  }
  function etiquetaDia(iso, hoy) {
    const d = new Date(iso + "T12:00:00Z");
    const corto = new Intl.DateTimeFormat("es-CR", { timeZone: "UTC", day: "numeric", month: "short" }).format(d).replace(".", "");
    if (iso === hoy) return ["Hoy", corto];
    if (iso === sumarDia(hoy, 1)) return ["Mañana", corto];
    const sem = new Intl.DateTimeFormat("es-CR", { timeZone: "UTC", weekday: "short" }).format(d).replace(".", "");
    return [sem, corto];
  }
  function haceCuanto(iso) {
    if (!iso) return "nunca";
    const t = new Date(iso);
    const fmt = new Intl.DateTimeFormat("es-CR", { timeZone: TZ, weekday: "short", hour: "numeric", minute: "2-digit" }).format(t);
    const horas = (Date.now() - t) / 36e5;
    return horas < 1 ? `hace ${Math.max(1, Math.round(horas * 60))} min` : horas < 24 ? `hace ${Math.round(horas)} h (${fmt})` : fmt;
  }
  const duracion = (m) => (m ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")} min` : "");
  // Etiquetas de la película que detecta el scraper ("reestreno", "version extendida")
  const NOMBRE_MARCA = { "reestreno": "Reestreno", "version extendida": "Versión extendida" };
  const marcasHtml = (p) => (p.marcas || []).map((m) => `<span class="marca">${esc(NOMBRE_MARCA[m] || m)}</span>`).join("");

  // ---------------------------------------------------------------- carga
  async function cargar(forzar = false) {
    const btn = $("#refrescar");
    btn.classList.add("girando");
    try {
      const r = await fetch("data/cartelera.json" + (forzar ? `?t=${Date.now()}` : ""), { cache: forzar ? "no-store" : "no-cache" });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      D = await r.json();
      cines = Object.fromEntries(D.cines.map((c) => [c.id, c]));
      nombresCine = new Set(D.cines.map((c) => sinTildes(c.nombre)));
      // k = texto en el que se busca: título + marcas (así "reestreno" encuentra los reestrenos)
      pelis = Object.fromEntries(D.peliculas.map((p) => [p.id, { ...p, k: sinTildes([p.titulo, ...(p.marcas || [])].join(" ")) }]));
      premium = new Set(D.salas_premium || []);
      D.funciones.forEach((f) => { f.m = minutos(f.hora); f.esp = f.especial ? f.especial.split(" ") : []; });
      pintarTodo();
    } catch (e) {
      $("#estado").innerHTML = `<span class="alerta">No se pudo cargar la cartelera</span> (${esc(e.message)}). ¿Sin conexión?`;
    } finally {
      btn.classList.remove("girando");
    }
  }

  // ---------------------------------------------------------------- filtros
  function pasa(f, hoy, ya, ignorarDia = false) {
    const c = cines[f.cine];
    if (!c) return false;
    if (!ignorarDia && f.fecha !== st.dia) return false;
    if (st.zona && c.zona !== st.zona) return false;
    if (st.cadenas.length && !st.cadenas.includes(c.cadena)) return false;
    if (st.idioma === "es" && !(f.idioma === "dob" || f.idioma === "esp")) return false;
    if (st.idioma === "sub" && f.idioma !== "sub") return false;
    if (st.solo3d && f.formato !== "3D") return false;
    if (st.vip && !f.esp.includes("VIP")) return false;
    if (st.premium && !f.esp.some((e) => premium.has(e))) return false;
    if (st.ocultar && f.fecha === hoy && f.m <= ya) return false;
    if (st.q) {
      const q = sinTildes(st.q);
      const nombre = sinTildes(c.nombre);
      if (nombresCine.has(q)) { if (nombre !== q) return false; }   // eligió un cine exacto
      else if (!pelis[f.pelicula]?.k.includes(q) && !nombre.includes(q)) return false;
    }
    return true;
  }
  function filtrosActivos() {
    return [st.zona, st.cadenas.length, st.idioma, st.solo3d, st.vip, st.premium].filter(Boolean).length;
  }

  // ---------------------------------------------------------------- pintar
  function pintarTodo() {
    const { fecha: hoy } = ahora();
    const dias = [...new Set(D.funciones.map((f) => f.fecha))].filter((d) => d >= hoy).sort();
    if (!st.dia || !dias.includes(st.dia)) st.dia = dias[0] || hoy;
    pintarEstado();
    pintarDias(dias, hoy);
    pintarFiltros();
    pintarLista();
    pintarCadenas();
  }

  function pintarEstado() {
    const malas = Object.values(D.cadenas).filter((c) => !c.ok);
    const gen = haceCuanto(D.generado);
    $("#estado").innerHTML = `Cartelera actualizada <b>${esc(gen)}</b>` +
      (malas.length ? ` · <span class="alerta">${malas.map((m) => esc(m.nombre)).join(", ")}: datos anteriores</span>` : "");
  }

  function pintarDias(dias, hoy) {
    const porDia = {};
    for (const [k, c] of Object.entries(D.cadenas)) for (const d of c.fechas || []) (porDia[d] ||= []).push(k);
    const total = Object.keys(D.cadenas).length;
    $("#dias").innerHTML = dias.map((d) => {
      const [a, b] = etiquetaDia(d, hoy);
      const n = (porDia[d] || []).length;
      return `<button type="button" class="dia" data-dia="${d}" aria-pressed="${d === st.dia}" title="${n} de ${total} cines/cadenas publican este día">
        <b>${esc(a)}</b><small>${esc(b)}</small><span class="puntos">${"●".repeat(n)}${"○".repeat(Math.max(0, total - n))}</span></button>`;
    }).join("");
    const faltan = Object.entries(D.cadenas).filter(([, c]) => !(c.fechas || []).includes(st.dia)).map(([, c]) => c.nombre);
    $("#nota-dia").textContent = faltan.length ? `Sin horarios publicados este día: ${faltan.join(", ")}.` : "";
  }

  function chip(texto, activo, attrs = "", deshab = false) {
    return `<button type="button" class="chip" aria-pressed="${!!activo}" ${attrs} ${deshab ? "disabled" : ""}>${esc(texto)}</button>`;
  }
  function pintarFiltros() {
    const zonasCon = new Set(D.cines.map((c) => c.zona));
    $("#f-zona").innerHTML = chip("Todas", !st.zona, 'data-zona=""') +
      ZONAS.map((z) => chip(z, st.zona === z, `data-zona="${esc(z)}"`, !zonasCon.has(z))).join("");
    $("#f-cadena").innerHTML = Object.entries(CADENAS).map(([k, n]) => chip(n, st.cadenas.includes(k), `data-cadena="${k}"`)).join("");
    $("#f-idioma").innerHTML = IDIOMAS.map(([k, n]) => chip(n, st.idioma === k, `data-idioma="${k}"`)).join("");
    $("#f-sala").innerHTML = chip("3D", st.solo3d, 'data-tog="solo3d"') + chip("VIP", st.vip, 'data-tog="vip"') +
      chip("Premium (IMAX, 4DX, D-BOX, Macro XE…)", st.premium, 'data-tog="premium"');
    $("#f-ocultar").checked = st.ocultar;
    $("#filtros-activos").textContent = filtrosActivos() || "";
    document.querySelectorAll(".vista button").forEach((b) => b.setAttribute("aria-selected", b.dataset.vista === st.vista));
    if ($("#q").value !== st.q) $("#q").value = st.q;
  }

  function tags(f) {
    const t = [];
    if (f.idioma === "dob") t.push("DOB"); else if (f.idioma === "sub") t.push("SUB"); else if (f.idioma === "esp") t.push("ESP");
    if (f.formato === "3D") t.push("<span class=inv>3D</span>");
    for (const e of f.esp) t.push(`<span class=inv>${esc(e === "Macro XE" ? "MACRO" : e.toUpperCase())}</span>`);
    return t.map((x) => (x.startsWith("<") ? x : `<span>${x}</span>`)).join("");
  }
  function botonHora(f, hoy, ya) {
    const c = cines[f.cine];
    const pasada = f.fecha === hoy && f.m <= ya;
    const titulo = [f.sala, f.idioma === "dob" ? "Doblada" : f.idioma === "sub" ? "Subtitulada" : f.idioma === "esp" ? "En español" : "", f.formato, f.especial].filter(Boolean).join(" · ");
    return `<a class="hora${pasada ? " pasada" : ""}" href="${esc(c.url)}" target="_blank" rel="noopener" title="${esc(titulo)}"><span class="h">${hora12(f.hora)}</span><span class="tags">${tags(f)}</span></a>`;
  }
  const ordenCine = (a, b) => ZONAS.indexOf(cines[a].zona) - ZONAS.indexOf(cines[b].zona) || cines[a].nombre.localeCompare(cines[b].nombre, "es");

  function agrupar(arr, clave) {
    const m = new Map();
    for (const x of arr) { const k = clave(x); if (!m.has(k)) m.set(k, []); m.get(k).push(x); }
    return m;
  }

  function pintarLista() {
    const { fecha: hoy, min: ya } = ahora();
    const fs = D.funciones.filter((f) => pasa(f, hoy, ya));
    const cont = $("#lista");
    cont.className = `lista ${st.vista}`;
    pintarPronto(hoy, ya);

    if (!fs.length) { cont.innerHTML = $("#t-vacio").innerHTML; return; }

    if (st.vista === "peliculas") {
      const porPeli = [...agrupar(fs, (f) => f.pelicula)].sort((a, b) => pelis[a[0]].titulo.localeCompare(pelis[b[0]].titulo, "es"));
      cont.innerHTML = porPeli.map(([pid, lista]) => {
        const p = pelis[pid];
        const sedes = [...agrupar(lista, (f) => f.cine)].sort((a, b) => ordenCine(a[0], b[0]));
        const sede = ([cid, l]) => `<div class="sede"><p class="sede-nombre"><a href="${esc(cines[cid].url)}" target="_blank" rel="noopener">${esc(cines[cid].nombre)}</a><span class="z">${esc(cines[cid].zona)}</span></p>
            <div class="horas">${l.map((f) => botonHora(f, hoy, ya)).join("")}</div></div>`;
        const VISIBLES = 4;
        const resto = sedes.length - VISIBLES;
        return `<article class="cartel"><div class="cartel-interior">
          <div class="cartel-cabeza"><div>${p.marcas?.length ? `<p class="marcas">${marcasHtml(p)}</p>` : ""}<h2>${esc(p.titulo)}</h2>
            <p class="sub">${esc(duracion(p.duracion))}${p.duracion ? " · " : ""}${sedes.length} cine${sedes.length > 1 ? "s" : ""}</p></div>
            <div class="sello"><span><b>${lista.length}</b>func.</span></div></div>
          ${sedes.slice(0, resto > 1 ? VISIBLES : sedes.length).map(sede).join("")}
          ${resto > 1 ? `<details class="mas"><summary>Ver ${resto} cines más</summary>${sedes.slice(VISIBLES).map(sede).join("")}</details>` : ""}
        </div></article>`;
      }).join("");
    } else {
      const porCine = [...agrupar(fs, (f) => f.cine)].sort((a, b) => ordenCine(a[0], b[0]));
      let zonaActual = "";
      cont.innerHTML = porCine.map(([cid, lista]) => {
        const c = cines[cid];
        const encabezado = c.zona !== zonaActual ? `<h2 class="zona-titulo">${esc((zonaActual = c.zona))}</h2>` : "";
        const porPeli = [...agrupar(lista, (f) => f.pelicula)].sort((a, b) => pelis[a[0]].titulo.localeCompare(pelis[b[0]].titulo, "es"));
        return `${encabezado}<article class="cartel"><div class="cartel-interior">
          <div class="cartel-cabeza"><div><h2>${esc(c.nombre)}</h2>
            <p class="sub">${esc(CADENAS[c.cadena] || c.cadena)} · ${esc(c.zona)} · <a href="${esc(c.url)}" target="_blank" rel="noopener">sitio del cine</a></p></div>
            <div class="sello"><span><b>${porPeli.length}</b>pelis</span></div></div>
          ${porPeli.map(([pid, l]) => `<div class="sede"><p class="sede-nombre">${esc(pelis[pid].titulo)} ${marcasHtml(pelis[pid])}<span class="dur">${esc(duracion(pelis[pid].duracion))}</span></p>
            <div class="horas">${l.map((f) => botonHora(f, hoy, ya)).join("")}</div></div>`).join("")}
        </div></article>`;
      }).join("");
    }
  }

  function pintarPronto(hoy, ya) {
    const sec = $("#pronto");
    if (st.dia !== hoy) { sec.hidden = true; return; }
    const prox = D.funciones
      .filter((f) => f.fecha === hoy && f.m > ya && f.m - ya <= PRONTO_MIN && pasa({ ...f }, hoy, ya, true))
      .sort((a, b) => a.m - b.m).slice(0, 14);
    sec.hidden = !prox.length;
    $("#pronto-lista").innerHTML = prox.map((f) => {
      const c = cines[f.cine];
      return `<a class="tarjeta-pronto" href="${esc(c.url)}" target="_blank" rel="noopener">
        <span class="en">en <b>${f.m - ya} min</b> · ${hora12(f.hora)}</span>
        <span class="t">${esc(pelis[f.pelicula].titulo)}</span>
        <span class="c">${esc(c.nombre)}</span><span class="mini-tags">${tags(f)}</span></a>`;
    }).join("");
  }

  function pintarCadenas() {
    $("#cadenas").innerHTML = Object.values(D.cadenas).map((c) => `<tr>
      <td>${esc(c.nombre)}</td>
      <td>${c.ok ? "✔ al día" : `<span class="mal" title="${esc(c.error || "")}">✘ falló el último intento</span>`}<br>
        <small>Datos de ${esc(haceCuanto(c.actualizado))}</small></td>
      <td><small>${(c.fechas || []).length} día${(c.fechas || []).length === 1 ? "" : "s"} publicados</small></td></tr>`).join("");
  }

  // ---------------------------------------------------------------- sugerencias del buscador
  // Mientras se escribe (como Amazon): películas y cines que coinciden en el día elegido
  // (respetando zona, cadena, etc.) y, si una película no tiene funciones ese día, cuándo sí.
  let sugs = [], activa = -1, abierta = false;

  function sugerir(texto) {
    const { fecha: hoy, min: ya } = ahora();
    const t = sinTildes(texto).trim();
    if (!t) return [];
    const palabras = t.split(/\s+/).filter(Boolean);
    const coincide = (k) => palabras.every((p) => k.includes(p));
    const rango = (k) => (k.startsWith(t) ? 0 : k.split(/\s+/).some((w) => w.startsWith(palabras[0])) ? 1 : 2);

    const q = st.q; st.q = "";                       // las sugerencias ignoran la búsqueda actual
    const fs = D.funciones.filter((f) => pasa(f, hoy, ya));
    const futuras = D.funciones.filter((f) => f.fecha >= hoy && !(f.fecha === hoy && f.m <= ya) && pasa(f, hoy, ya, true));
    st.q = q;

    const delDia = [...agrupar(fs, (f) => f.pelicula)].map(([pid, l]) => ({
      tipo: "peli", pid, titulo: pelis[pid].titulo, k: pelis[pid].k, n: l.length,
      ncines: new Set(l.map((f) => f.cine)).size,
      prox: st.dia === hoy ? l.reduce((a, f) => (!a || f.m < a.m ? f : a), null) : null,
    })).filter((s) => coincide(s.k))
      .sort((a, b) => rango(a.k) - rango(b.k) || b.n - a.n);

    const yaEstan = new Set(delDia.map((s) => s.titulo));
    const otroDia = [...agrupar(futuras, (f) => f.pelicula)]
      .filter(([pid]) => !yaEstan.has(pelis[pid].titulo) && coincide(pelis[pid].k))
      .map(([pid, l]) => ({ tipo: "otro", pid, titulo: pelis[pid].titulo, k: pelis[pid].k, dia: l.map((f) => f.fecha).sort()[0] }))
      .slice(0, 3);

    const delCine = [...agrupar(fs, (f) => f.cine)]
      .filter(([cid]) => coincide(sinTildes(cines[cid].nombre)))
      .map(([cid, l]) => ({ tipo: "cine", titulo: cines[cid].nombre, k: sinTildes(cines[cid].nombre), n: l.length, zona: cines[cid].zona }))
      .sort((a, b) => rango(a.k) - rango(b.k))
      .slice(0, 4);

    // Si lo escrito se parece más a un cine ("cinep", "nova"), los cines van primero.
    const cinesPrimero = delCine.length && (!delDia.length || rango(delCine[0].k) < rango(delDia[0].k));
    const pelisSug = [...delDia.slice(0, 7), ...otroDia];
    return cinesPrimero ? [...delCine, ...pelisSug] : [...pelisSug, ...delCine];
  }

  function resaltar(titulo, texto) {
    const t = sinTildes(texto).trim();
    const i = t ? sinTildes(titulo).indexOf(t) : -1;
    if (i < 0) return esc(titulo);
    return esc(titulo.slice(0, i)) + `<mark>${esc(titulo.slice(i, i + t.length))}</mark>` + esc(titulo.slice(i + t.length));
  }

  function pintarSugerencias() {
    const ul = $("#sugerencias"), input = $("#q");
    const mostrar = abierta && D && input.value.trim() !== "";
    ul.hidden = !mostrar;
    input.setAttribute("aria-expanded", String(!!mostrar));
    input.removeAttribute("aria-activedescendant");
    if (!mostrar) return;
    const { fecha: hoy } = ahora();
    const texto = input.value;
    const dia = etiquetaDia(st.dia, hoy);
    const cuando = dia[0] === "Hoy" || dia[0] === "Mañana" ? dia[0].toLowerCase() : `el ${dia[0]} ${dia[1]}`;
    if (!sugs.length) {
      ul.innerHTML = `<li class="sug-vacia" role="presentation">Nada con “${esc(texto.trim())}” en la cartelera ${esc(cuando)}.</li>`;
      return;
    }
    ul.innerHTML = sugs.map((s, i) => {
      let det;
      if (s.tipo === "cine") det = `${esc(s.zona)} · <b>${s.n}</b> funciones ${esc(cuando)}`;
      else if (s.tipo === "otro") { const [a, b] = etiquetaDia(s.dia, hoy); det = `Sin funciones ${esc(cuando)} · <b>hay ${esc(a === "Hoy" || a === "Mañana" ? a.toLowerCase() : `el ${a} ${b}`)}</b>`; }
      else det = `<b>${s.n}</b> funciones · ${s.ncines} cine${s.ncines > 1 ? "s" : ""}${s.prox ? ` · próxima ${hora12(s.prox.hora).replace(/<\/?small>/g, "")}` : ""}`;
      const etiqueta = s.tipo === "cine" ? "CINE" : "PELÍCULA";
      return `<li id="sug-${i}" class="sug ${s.tipo}" role="option" aria-selected="${i === activa}" data-i="${i}">
        <span class="sug-etiquetas"><span class="sug-tipo">${etiqueta}</span>${s.pid ? marcasHtml(pelis[s.pid]) : ""}</span><span class="sug-t">${resaltar(s.titulo, texto)}</span><span class="sug-d">${det}</span></li>`;
    }).join("");
    if (activa >= 0) {
      input.setAttribute("aria-activedescendant", `sug-${activa}`);
      $(`#sug-${activa}`)?.scrollIntoView({ block: "nearest" });
    }
  }

  function abrirSugerencias() {
    if (!D) return;
    abierta = true; activa = -1;
    sugs = sugerir($("#q").value);
    pintarSugerencias();
  }
  function cerrarSugerencias() { abierta = false; activa = -1; pintarSugerencias(); }

  function elegir(s) {
    const input = $("#q");
    input.value = s.titulo;
    cerrarSugerencias();
    input.blur(); // en el celular baja el teclado para ver los resultados
    clearTimeout(tq);
    // película -> vista por película; cine -> vista por cine. Así llega directo a lo que tocó.
    const vista = s.tipo === "cine" ? "cines" : "peliculas";
    if (s.tipo === "otro") { Object.assign(st, { q: s.titulo, dia: s.dia, vista }); guardar(); pintarTodo(); }
    else cambiar({ q: s.titulo, vista });
    $("#lista").scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ---------------------------------------------------------------- eventos
  function cambiar(cambios) { Object.assign(st, cambios); guardar(); pintarFiltros(); pintarLista(); }

  document.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || b.disabled) return;
    if (b.dataset.dia) { st.dia = b.dataset.dia; pintarTodo(); return; }
    if (b.dataset.vista) return cambiar({ vista: b.dataset.vista });
    if ("zona" in b.dataset) return cambiar({ zona: b.dataset.zona });
    if (b.dataset.cadena) {
      const k = b.dataset.cadena;
      return cambiar({ cadenas: st.cadenas.includes(k) ? st.cadenas.filter((x) => x !== k) : [...st.cadenas, k] });
    }
    if ("idioma" in b.dataset) return cambiar({ idioma: b.dataset.idioma });
    if (b.dataset.tog) return cambiar({ [b.dataset.tog]: !st[b.dataset.tog] });
    if (b.id === "limpiar") return cambiar({ ...base, vista: st.vista, dia: st.dia, q: "" });
    if (b.id === "refrescar") return cargar(true);
  });
  $("#f-ocultar").addEventListener("change", (e) => cambiar({ ocultar: e.target.checked }));
  let tq;
  const q = $("#q"), ulSug = $("#sugerencias");
  q.addEventListener("input", (e) => {
    abrirSugerencias();
    clearTimeout(tq);
    tq = setTimeout(() => cambiar({ q: e.target.value.trim() }), 150);
  });
  q.addEventListener("focus", abrirSugerencias);
  q.addEventListener("blur", () => setTimeout(() => { if (document.activeElement !== q) cerrarSugerencias(); }, 300));
  q.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      if (!abierta) abrirSugerencias();
      if (!sugs.length) return;
      e.preventDefault();
      activa = (activa + (e.key === "ArrowDown" ? 1 : -1) + sugs.length + 1) % (sugs.length + 1);
      if (activa === sugs.length) activa = -1;
      pintarSugerencias();
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (activa >= 0 && sugs[activa]) elegir(sugs[activa]);
      else { cerrarSugerencias(); q.blur(); }
    } else if (e.key === "Escape") {
      cerrarSugerencias();
    }
  });
  // Tocar una sugerencia: se elige al levantar el dedo (pointerup), no en "click". En celulares el
  // navegador quita el foco del buscador ANTES del click y la lista se cerraba sin elegir nada.
  // Si el dedo se desliza para hacer scroll, el navegador manda pointercancel y no se elige.
  let tocada = null;
  ulSug.addEventListener("pointerdown", (e) => { e.preventDefault(); tocada = e.target.closest(".sug"); });
  ulSug.addEventListener("pointercancel", () => { tocada = null; });
  ulSug.addEventListener("pointerup", (e) => {
    const li = e.target.closest(".sug");
    if (li && li === tocada) elegir(sugs[+li.dataset.i]);
    tocada = null;
  });

  // refresca "empiezan pronto" y oculta funciones pasadas cada minuto
  setInterval(() => { if (D && !document.hidden) { pintarEstado(); pintarLista(); } }, 60_000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden && D) pintarTodo(); });

  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
  cargar();
})();
