"use strict";

// ---------- Utilidades ----------
const $ = (sel, raiz = document) => raiz.querySelector(sel);
const $$ = (sel, raiz = document) => [...raiz.querySelectorAll(sel)];

// Todo texto que viene de la base de datos pasa por esc() antes de mostrarse (evita inyección de HTML)
const esc = (t) => String(t ?? "").replace(/[&<>"']/g,
  (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const soles = (n) => "S/ " + Number(n).toLocaleString("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const fechaHora = (iso) => new Date(iso).toLocaleString("es-PE",
  { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false });

const estado = { token: null, usuario: null, carrito: [], productos: [] };
const esAdmin = () => estado.usuario?.rol === "admin";

function recordarToken(token) {
  try { token ? sessionStorage.setItem("token", token) : sessionStorage.removeItem("token"); } catch { /* sin almacenamiento */ }
}
function tokenGuardado() {
  try { return sessionStorage.getItem("token"); } catch { return null; }
}

let temporizadorAviso;
function aviso(texto, tipo = "ok") {
  const el = $("#aviso");
  el.textContent = texto;
  el.className = "visible" + (tipo === "error" ? " error" : "");
  clearTimeout(temporizadorAviso);
  temporizadorAviso = setTimeout(() => { el.className = ""; }, 3800);
}

function mensajeError(datos) {
  if (typeof datos?.detail === "string") return datos.detail;
  if (Array.isArray(datos?.detail)) return datos.detail.map((e) => String(e.msg).replace("Value error, ", "")).join(". ");
  return "Ocurrió un error inesperado";
}

async function api(ruta, { metodo = "GET", cuerpo, formulario } = {}) {
  const cabeceras = {};
  if (estado.token) cabeceras.Authorization = "Bearer " + estado.token;
  let body;
  if (formulario) body = new URLSearchParams(formulario);
  else if (cuerpo) { cabeceras["Content-Type"] = "application/json"; body = JSON.stringify(cuerpo); }

  const r = await fetch("/api" + ruta, { method: metodo, headers: cabeceras, body });
  if (r.status === 204) return null;
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) {
    if (r.status === 401 && estado.token) {
      cerrarSesion();
      throw new Error("Tu sesión venció. Vuelve a entrar.");
    }
    throw new Error(mensajeError(datos));
  }
  return datos;
}

// ---------- Ventana de diálogo ----------
function abrirDialogo(html) {
  const d = $("#dialogo");
  d.innerHTML = html;
  if (!d.open) d.showModal();
  return d;
}
const cerrarDialogo = () => $("#dialogo").close();

/** Muestra un formulario; `alEnviar` recibe los datos y puede lanzar un error para mostrarlo. */
function dialogoFormulario(titulo, camposHtml, alEnviar, textoBoton = "Guardar") {
  const d = abrirDialogo(`
    <form id="dlg-form">
      <h2>${esc(titulo)}</h2>
      ${camposHtml}
      <p class="error" id="dlg-error" hidden></p>
      <div class="acciones">
        <button type="button" class="secundario" id="dlg-cancelar">Cancelar</button>
        <button class="primario">${esc(textoBoton)}</button>
      </div>
    </form>`);
  $("#dlg-cancelar", d).onclick = cerrarDialogo;
  $("#dlg-form", d).onsubmit = async (e) => {
    e.preventDefault();
    const boton = $(".primario", d);
    boton.disabled = true;
    try {
      await alEnviar(Object.fromEntries(new FormData(e.target)));
      cerrarDialogo();
    } catch (err) {
      const caja = $("#dlg-error", d);
      caja.textContent = err.message;
      caja.hidden = false;
    } finally {
      boton.disabled = false;
    }
  };
}

// ---------- Sesión y navegación ----------
const SECCIONES = [
  { id: "panel", texto: "Panel", solo_admin: true, vista: vistaPanel },
  { id: "vender", texto: "Vender", vista: vistaVender },
  { id: "productos", texto: "Productos", vista: vistaProductos },
  { id: "ventas", texto: "Ventas", vista: vistaVentas },
  { id: "inventario", texto: "Inventario", vista: vistaInventario },
];

function mostrarApp() {
  $("#vista-login").hidden = true;
  $("#vista-app").hidden = false;
  $("#usuario-nombre").textContent = `${estado.usuario.nombre} · ${estado.usuario.rol}`;
  const visibles = SECCIONES.filter((s) => !s.solo_admin || esAdmin());
  $("#menu").innerHTML = visibles.map((s) => `<button data-ir="${s.id}">${s.texto}</button>`).join("");
  $$("#menu button").forEach((b) => { b.onclick = () => ir(b.dataset.ir); });
  ir(visibles[0].id);
}

function cerrarSesion() {
  estado.token = null; estado.usuario = null; estado.carrito = [];
  recordarToken(null);
  $("#vista-app").hidden = true;
  $("#vista-login").hidden = false;
  $("#form-login").reset();
}

async function ir(id) {
  const seccion = SECCIONES.find((s) => s.id === id);
  $$("#menu button").forEach((b) => b.toggleAttribute("aria-current", b.dataset.ir === id));
  $$("#menu button").forEach((b) => { if (b.dataset.ir === id) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current"); });
  const cont = $("#contenido");
  cont.innerHTML = '<p class="cargando">Cargando…</p>';
  try {
    await seccion.vista(cont);
  } catch (err) {
    cont.innerHTML = `<p class="error">${esc(err.message)}</p>`;
  }
}

$("#form-login").onsubmit = async (e) => {
  e.preventDefault();
  const error = $("#login-error");
  error.hidden = true;
  try {
    const datos = await api("/auth/login", { metodo: "POST", formulario: Object.fromEntries(new FormData(e.target)) });
    estado.token = datos.access_token;
    estado.usuario = datos.usuario;
    recordarToken(datos.access_token);
    mostrarApp();
  } catch (err) {
    error.textContent = err.message;
    error.hidden = false;
  }
};
$("#btn-salir").onclick = cerrarSesion;

// ---------- Panel (solo administrador) ----------
const tarjeta = (titulo, valor, detalle, clase = "") =>
  `<div class="tarjeta ${clase}"><div class="titulo">${esc(titulo)}</div><div class="valor">${valor}</div><small>${esc(detalle)}</small></div>`;

async function vistaPanel(el) {
  const [r, bajos] = await Promise.all([api("/reportes/resumen"), api("/productos?bajo_stock=true")]);
  const maximo = Math.max(...r.ultimos_dias.map((d) => d.total), 1);
  el.innerHTML = `
    <h1>Panel</h1>
    <div class="tarjetas">
      ${tarjeta("Ventas de hoy", soles(r.ventas_hoy), `${r.cantidad_hoy} ventas`)}
      ${tarjeta("Ventas del mes", soles(r.ventas_mes), `${r.cantidad_mes} ventas`)}
      ${tarjeta("Utilidad del mes", soles(r.utilidad_mes), "ganancia bruta")}
      ${tarjeta("Stock bajo", r.productos_bajo_stock, "productos por reponer", r.productos_bajo_stock ? "alerta" : "")}
      ${tarjeta("Valor del inventario", soles(r.valor_inventario), "a precio de compra")}
    </div>
    <div class="dos-columnas">
      <section class="caja">
        <h2>Ventas de los últimos 14 días</h2>
        <div class="barras">
          ${r.ultimos_dias.map((d) => `
            <div class="barra-col" title="${esc(d.fecha)}: ${soles(d.total)}">
              <div class="pista"><div class="barra-valor" style="height:${(d.total / maximo * 100).toFixed(1)}%"></div></div>
              <span>${esc(d.fecha.slice(8))}</span>
            </div>`).join("")}
        </div>
      </section>
      <section class="caja tabla-caja">
        <h2>Más vendidos del mes</h2>
        ${r.top_productos.length ? `<table>
          <tr><th>Producto</th><th class="num">Unid.</th><th class="num">Total</th></tr>
          ${r.top_productos.map((t) => `<tr><td>${esc(t.producto)}</td><td class="num">${t.unidades}</td><td class="num">${soles(t.total)}</td></tr>`).join("")}
        </table>` : '<p class="vacio">Aún no hay ventas este mes</p>'}
      </section>
    </div>
    <section class="caja tabla-caja">
      <h2>Productos por reponer</h2>
      ${bajos.length ? `<table>
        <tr><th>Producto</th><th>Categoría</th><th class="num">Stock</th><th class="num">Mínimo</th></tr>
        ${bajos.map((p) => `<tr><td>${esc(p.nombre)}</td><td>${esc(p.categoria)}</td>
          <td class="num"><span class="etiqueta mal">${p.stock}</span></td><td class="num">${p.stock_minimo}</td></tr>`).join("")}
      </table>` : '<p class="vacio">Todo el inventario está en orden ✅</p>'}
    </section>`;
}

// ---------- Vender (punto de venta) ----------
async function vistaVender(el) {
  estado.productos = await api("/productos");
  el.innerHTML = `
    <h1>Nueva venta</h1>
    <div class="pos">
      <section class="caja">
        <input id="buscar" type="search" placeholder="Buscar producto…" autocomplete="off" aria-label="Buscar producto">
        <div id="catalogo" class="catalogo"></div>
      </section>
      <aside class="caja carrito">
        <h2>Carrito</h2>
        <div id="lineas"></div>
        <div class="total"><span>Total</span><strong id="total">S/ 0.00</strong></div>
        <label>Método de pago
          <select id="metodo">
            <option value="efectivo">Efectivo</option><option value="yape">Yape</option>
            <option value="plin">Plin</option><option value="tarjeta">Tarjeta</option>
          </select>
        </label>
        <button id="cobrar" class="primario grande">Cobrar</button>
      </aside>
    </div>`;
  $("#buscar").oninput = pintarCatalogo;
  $("#cobrar").onclick = cobrar;
  pintarCatalogo();
  pintarCarrito();
}

function pintarCatalogo() {
  const texto = $("#buscar").value.trim().toLowerCase();
  const lista = estado.productos.filter((p) => p.nombre.toLowerCase().includes(texto));
  $("#catalogo").innerHTML = lista.length ? lista.map((p) => `
    <button class="producto" data-id="${p.id}" ${p.stock <= 0 ? "disabled" : ""}>
      <strong>${esc(p.nombre)}</strong>
      <small class="${p.bajo_stock ? "mal" : ""}">${p.stock <= 0 ? "Agotado" : `Stock: ${p.stock}`}</small>
      <span class="precio">${soles(p.precio_venta)}</span>
    </button>`).join("") : '<p class="vacio">No se encontraron productos</p>';
  $$("#catalogo .producto").forEach((b) => { b.onclick = () => agregarAlCarrito(Number(b.dataset.id)); });
}

function agregarAlCarrito(id, cambio = 1) {
  const producto = estado.productos.find((p) => p.id === id);
  let linea = estado.carrito.find((l) => l.id === id);
  if (!linea) { linea = { id, cantidad: 0 }; estado.carrito.push(linea); }
  if (linea.cantidad + cambio > producto.stock) {
    aviso(`Solo hay ${producto.stock} de «${producto.nombre}»`, "error");
  } else {
    linea.cantidad += cambio;
  }
  estado.carrito = estado.carrito.filter((l) => l.cantidad > 0);
  pintarCarrito();
}

function pintarCarrito() {
  const lineas = estado.carrito.map((l) => ({ ...l, p: estado.productos.find((p) => p.id === l.id) }));
  const total = lineas.reduce((suma, l) => suma + l.p.precio_venta * l.cantidad, 0);
  $("#lineas").innerHTML = lineas.length ? lineas.map((l) => `
    <div class="linea">
      <span>${esc(l.p.nombre)}</span><strong class="num">${soles(l.p.precio_venta * l.cantidad)}</strong>
      <span class="cantidad">
        <button data-id="${l.id}" data-cambio="-1" aria-label="Quitar uno">−</button>
        <span>${l.cantidad}</span>
        <button data-id="${l.id}" data-cambio="1" aria-label="Agregar uno">+</button>
      </span>
      <small class="num">${soles(l.p.precio_venta)} c/u</small>
    </div>`).join("") : '<p class="vacio">Toca un producto para agregarlo</p>';
  $$("#lineas .cantidad button").forEach((b) => {
    b.onclick = () => agregarAlCarrito(Number(b.dataset.id), Number(b.dataset.cambio));
  });
  $("#total").textContent = soles(total);
  $("#cobrar").disabled = lineas.length === 0;
}

async function cobrar() {
  const boton = $("#cobrar");
  boton.disabled = true;
  try {
    const venta = await api("/ventas", { metodo: "POST", cuerpo: {
      metodo_pago: $("#metodo").value,
      items: estado.carrito.map((l) => ({ producto_id: l.id, cantidad: l.cantidad })),
    } });
    estado.carrito = [];
    aviso(`Venta #${venta.id} registrada: ${soles(venta.total)}`);
  } catch (err) {
    aviso(err.message, "error");
  }
  estado.productos = await api("/productos");      // el stock pudo cambiar
  estado.carrito = estado.carrito.filter((l) => estado.productos.some((p) => p.id === l.id && p.stock >= l.cantidad));
  pintarCatalogo();
  pintarCarrito();
}

// ---------- Productos ----------
async function vistaProductos(el) {
  el.innerHTML = `
    <h1>Productos</h1>
    <div class="herramientas">
      <input id="filtro" type="search" placeholder="Buscar por nombre…" aria-label="Buscar producto">
      ${esAdmin() ? '<label><input type="checkbox" id="ver-inactivos"> Mostrar desactivados</label>' : ""}
      <span class="espacio"></span>
      ${esAdmin() ? '<button id="nuevo" class="primario">+ Nuevo producto</button>' : ""}
    </div>
    <div class="caja tabla-caja" id="tabla-productos"></div>`;
  const recargar = () => cargarTablaProductos();
  $("#filtro").oninput = recargar;
  if (esAdmin()) {
    $("#ver-inactivos").onchange = recargar;
    $("#nuevo").onclick = () => formularioProducto();
  }
  await recargar();
}

async function cargarTablaProductos() {
  const q = encodeURIComponent($("#filtro").value.trim());
  const inactivos = esAdmin() && $("#ver-inactivos").checked;
  const lista = await api(`/productos?q=${q}&incluir_inactivos=${inactivos}`);
  estado.productos = lista;
  $("#tabla-productos").innerHTML = lista.length ? `<table>
    <tr><th>Producto</th><th>Categoría</th>${esAdmin() ? '<th class="num">Compra</th>' : ""}
        <th class="num">Venta</th><th class="num">Stock</th>${esAdmin() ? "<th></th>" : ""}</tr>
    ${lista.map((p) => `<tr>
      <td>${esc(p.nombre)} ${p.activo ? "" : '<span class="etiqueta">Desactivado</span>'}</td>
      <td>${esc(p.categoria)}</td>
      ${esAdmin() ? `<td class="num">${soles(p.precio_compra)}</td>` : ""}
      <td class="num">${soles(p.precio_venta)}</td>
      <td class="num"><span class="etiqueta ${p.bajo_stock ? "mal" : "ok"}">${p.stock}</span></td>
      ${esAdmin() ? `<td><div class="acciones-fila">
        <button class="secundario pequeno" data-accion="editar" data-id="${p.id}">Editar</button>
        <button class="secundario pequeno" data-accion="reponer" data-id="${p.id}">Reponer</button>
        <button class="secundario pequeno" data-accion="ajustar" data-id="${p.id}">Ajustar</button>
        <button class="${p.activo ? "peligro" : "secundario"} pequeno" data-accion="${p.activo ? "desactivar" : "activar"}" data-id="${p.id}">${p.activo ? "Desactivar" : "Activar"}</button>
      </div></td>` : ""}
    </tr>`).join("")}
  </table>` : '<p class="vacio">No hay productos que coincidan</p>';

  $$("#tabla-productos [data-accion]").forEach((b) => {
    b.onclick = () => accionProducto(b.dataset.accion, lista.find((p) => p.id === Number(b.dataset.id)));
  });
}

async function accionProducto(accion, p) {
  try {
    if (accion === "editar") return formularioProducto(p);
    if (accion === "reponer") return formularioReposicion(p);
    if (accion === "ajustar") return formularioAjuste(p);
    if (accion === "desactivar") {
      if (!confirm(`¿Desactivar «${p.nombre}»? Ya no aparecerá para vender, pero sus ventas se conservan.`)) return;
      await api(`/productos/${p.id}`, { metodo: "DELETE" });
      aviso("Producto desactivado");
    } else {
      await api(`/productos/${p.id}/activar`, { metodo: "POST" });
      aviso("Producto activado");
    }
    await cargarTablaProductos();
  } catch (err) {
    aviso(err.message, "error");
  }
}

function formularioProducto(p = null) {
  const categorias = [...new Set(estado.productos.map((x) => x.categoria))];
  dialogoFormulario(p ? "Editar producto" : "Nuevo producto", `
    <label>Nombre <input name="nombre" required minlength="2" maxlength="100" value="${esc(p?.nombre)}"></label>
    <label>Categoría <input name="categoria" required minlength="2" maxlength="50" list="lista-categorias" value="${esc(p?.categoria)}">
      <datalist id="lista-categorias">${categorias.map((c) => `<option value="${esc(c)}">`).join("")}</datalist></label>
    <div class="fila-doble">
      <label>Precio de compra (S/) <input name="precio_compra" type="number" step="0.01" min="0" required value="${esc(p?.precio_compra)}"></label>
      <label>Precio de venta (S/) <input name="precio_venta" type="number" step="0.01" min="0.01" required value="${esc(p?.precio_venta)}"></label>
    </div>
    <div class="fila-doble">
      ${p ? "" : '<label>Stock inicial <input name="stock" type="number" min="0" step="1" value="0" required></label>'}
      <label>Stock mínimo (alerta) <input name="stock_minimo" type="number" min="0" step="1" required value="${p ? p.stock_minimo : 5}"></label>
    </div>`,
  async (f) => {
    const cuerpo = { nombre: f.nombre, categoria: f.categoria, precio_compra: Number(f.precio_compra),
                     precio_venta: Number(f.precio_venta), stock_minimo: Number(f.stock_minimo) };
    if (!p) cuerpo.stock = Number(f.stock);
    await api(p ? `/productos/${p.id}` : "/productos", { metodo: p ? "PUT" : "POST", cuerpo });
    aviso(p ? "Producto actualizado" : "Producto creado");
    await cargarTablaProductos();
  });
}

function formularioReposicion(p) {
  dialogoFormulario(`Reponer: ${p.nombre}`, `
    <p class="suave">Stock actual: <strong>${p.stock}</strong></p>
    <label>Cantidad que ingresa <input name="cantidad" type="number" min="1" step="1" required autofocus></label>
    <label>Motivo <input name="motivo" maxlength="200" value="Reposición"></label>`,
  async (f) => {
    await api("/inventario/reposicion", { metodo: "POST", cuerpo: { producto_id: p.id, cantidad: Number(f.cantidad), motivo: f.motivo } });
    aviso("Stock actualizado");
    await cargarTablaProductos();
  }, "Reponer");
}

function formularioAjuste(p) {
  dialogoFormulario(`Ajustar stock: ${p.nombre}`, `
    <p class="suave">El sistema dice <strong>${p.stock}</strong>. Escribe lo que contaste físicamente.</p>
    <label>Stock real <input name="stock_real" type="number" min="0" step="1" required autofocus></label>
    <label>Motivo <input name="motivo" minlength="3" maxlength="200" required placeholder="Ej: conteo físico, producto vencido"></label>`,
  async (f) => {
    await api("/inventario/ajuste", { metodo: "POST", cuerpo: { producto_id: p.id, stock_real: Number(f.stock_real), motivo: f.motivo } });
    aviso("Stock ajustado");
    await cargarTablaProductos();
  }, "Ajustar");
}

// ---------- Ventas ----------
async function vistaVentas(el) {
  const ventas = await api("/ventas?limite=100");
  el.innerHTML = `
    <h1>Ventas ${esAdmin() ? "" : '<small>(las tuyas)</small>'}</h1>
    <div class="caja tabla-caja">${ventas.length ? `<table>
      <tr><th>N°</th><th>Fecha</th>${esAdmin() ? "<th>Vendedor</th>" : ""}<th>Pago</th><th class="num">Total</th><th>Estado</th><th></th></tr>
      ${ventas.map((v) => `<tr>
        <td>#${v.id}</td><td>${fechaHora(v.fecha)}</td>${esAdmin() ? `<td>${esc(v.vendedor)}</td>` : ""}
        <td>${esc(v.metodo_pago)}</td><td class="num">${soles(v.total)}</td>
        <td><span class="etiqueta ${v.estado === "anulada" ? "mal" : "ok"}">${esc(v.estado)}</span></td>
        <td class="num"><button class="secundario pequeno" data-ver="${v.id}">Ver</button></td>
      </tr>`).join("")}</table>` : '<p class="vacio">Todavía no hay ventas</p>'}</div>`;
  $$("[data-ver]").forEach((b) => { b.onclick = () => detalleVenta(Number(b.dataset.ver)); });
}

async function detalleVenta(id) {
  try {
    const v = await api(`/ventas/${id}`);
    const d = abrirDialogo(`
      <h2>Venta #${v.id} <span class="etiqueta ${v.estado === "anulada" ? "mal" : "ok"}">${esc(v.estado)}</span></h2>
      <p class="suave">${fechaHora(v.fecha)} · ${esc(v.vendedor)} · ${esc(v.metodo_pago)}</p>
      <table>
        <tr><th>Producto</th><th class="num">Cant.</th><th class="num">Precio</th><th class="num">Subtotal</th></tr>
        ${v.detalles.map((x) => `<tr><td>${esc(x.producto)}</td><td class="num">${x.cantidad}</td>
          <td class="num">${soles(x.precio_unitario)}</td><td class="num">${soles(x.subtotal)}</td></tr>`).join("")}
        <tr><td colspan="3"><strong>Total</strong></td><td class="num"><strong>${soles(v.total)}</strong></td></tr>
      </table>
      <div class="acciones">
        ${esAdmin() && v.estado === "completada" ? '<button class="peligro" id="anular">Anular venta</button>' : ""}
        <button class="secundario" id="cerrar">Cerrar</button>
      </div>`);
    $("#cerrar", d).onclick = cerrarDialogo;
    const anular = $("#anular", d);
    if (anular) anular.onclick = async () => {
      if (!confirm(`¿Anular la venta #${v.id}? Los productos volverán al stock.`)) return;
      try {
        await api(`/ventas/${v.id}/anular`, { metodo: "POST" });
        cerrarDialogo();
        aviso(`Venta #${v.id} anulada`);
        ir("ventas");
      } catch (err) { aviso(err.message, "error"); }
    };
  } catch (err) { aviso(err.message, "error"); }
}

// ---------- Inventario (kárdex) ----------
const TIPOS = { entrada: ["Entrada", "ok"], venta: ["Venta", ""], anulacion: ["Anulación", "aviso"], ajuste: ["Ajuste", "aviso"] };

async function vistaInventario(el) {
  const productos = await api("/productos");
  el.innerHTML = `
    <h1>Inventario <small>(historial de movimientos)</small></h1>
    <div class="herramientas">
      <label>Producto
        <select id="filtro-producto" style="min-width:240px">
          <option value="">Todos los productos</option>
          ${productos.map((p) => `<option value="${p.id}">${esc(p.nombre)}</option>`).join("")}
        </select></label>
    </div>
    <div class="caja tabla-caja" id="tabla-mov"></div>`;
  const cargar = async () => {
    const id = $("#filtro-producto").value;
    const mov = await api(`/inventario/movimientos?limite=200${id ? "&producto_id=" + id : ""}`);
    $("#tabla-mov").innerHTML = mov.length ? `<table>
      <tr><th>Fecha</th><th>Producto</th><th>Tipo</th><th class="num">Cantidad</th><th class="num">Stock</th><th>Motivo</th><th>Usuario</th></tr>
      ${mov.map((m) => `<tr><td>${fechaHora(m.fecha)}</td><td>${esc(m.producto)}</td>
        <td><span class="etiqueta ${TIPOS[m.tipo]?.[1] ?? ""}">${esc(TIPOS[m.tipo]?.[0] ?? m.tipo)}</span></td>
        <td class="num ${m.cantidad < 0 ? "mal" : ""}">${m.cantidad > 0 ? "+" : ""}${m.cantidad}</td>
        <td class="num">${m.stock_resultante}</td><td>${esc(m.motivo)}</td><td>${esc(m.usuario)}</td></tr>`).join("")}
    </table>` : '<p class="vacio">No hay movimientos</p>';
  };
  $("#filtro-producto").onchange = cargar;
  await cargar();
}

// ---------- Inicio ----------
(async function iniciar() {
  const token = tokenGuardado();
  if (!token) return;
  estado.token = token;
  try {
    estado.usuario = await api("/auth/yo");
    mostrarApp();
  } catch {
    cerrarSesion();
  }
})();