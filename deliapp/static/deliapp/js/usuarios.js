/**
 * ============================================================================
 * MÓDULO DE GESTIÓN DE USUARIOS - DELI AREPAS JD
 * ============================================================================
 * Administra la interfaz de control de cuentas y roles (ADMIN, EMPLEADO, CLIENTE):
 * - Alternancia y persistencia del tema visual Día / Noche en `localStorage`.
 * - Consulta asíncrona de usuarios mediante API REST (GET).
 * - Cálculo en tiempo real de métricas de resumen y filtrado por texto o rol.
 * - Edición mediante modal interactivo con vista previa en vivo y petición PUT.
 * - Eliminación confirmada de usuarios mediante petición DELETE con protección CSRF.
 */

// ============================================================================
// 1. ESTADO GLOBAL E ICONOGRAFÍA SVG
// ============================================================================

/** @type {Array<Object>} Arreglo principal con los usuarios cargados en memoria */
let usuarios = [];

/** @type {boolean} Bandera de bloqueo para evitar cierres o envíos simultáneos al guardar */
let guardando = false;

/** @type {string} Icono SVG de sol (modo día) */
const SVG_SOL = `
    <svg viewBox="0 0 24 24" aria-hidden="true">
        <circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="1.8" />
        <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
    </svg>`;

/** @type {string} Icono SVG de luna (modo noche) */
const SVG_LUNA = `
    <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M21 15.5A9 9 0 0 1 8.5 3a9 9 0 1 0 12.5 12.5z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
    </svg>`;

/** @type {string} Icono SVG de lápiz para el botón editar */
const SVG_EDIT = `
    <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M12 20h9" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
        <path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L8 18l-4 1 1-4L16.5 3.5z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" />
    </svg>`;

/** @type {string} Icono SVG de papelera para el botón eliminar */
const SVG_TRASH = `
    <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M4 7h16M10 11v6M14 11v6M6 7l1 14h10l1-14M9 7V4h6v3" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" />
    </svg>`;

/** @type {string} Icono SVG de grupo de usuarios para el estado vacío de la tabla */
const SVG_USERS = `
    <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
        <circle cx="9" cy="7" r="4" fill="none" stroke="currentColor" stroke-width="1.8" />
        <path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" />
    </svg>`;

// ============================================================================
// 2. CONFIGURACIÓN, UTILIDADES DE SEGURIDAD Y FORMATO
// ============================================================================

/**
 * Obtiene la ruta del endpoint REST de usuarios desde el atributo `data-api-url`
 * del contenedor `#usuarios-page`, o usa `/api/usuarios/` como respaldo.
 * @returns {string} URL relativa de la API.
 */
function obtenerUrlApiUsuarios() {
    const page = document.getElementById("usuarios-page");
    return page?.dataset.apiUrl || "/api/usuarios/";
}

// Inicializa el tema guardado y dispara la carga inicial de usuarios al cargar el DOM
document.addEventListener("DOMContentLoaded", () => {
    if (localStorage.getItem("admin-theme") === "dark") {
        aplicarTema(true);
    }
    cargarUsuarios();
});

// Permite cerrar el modal de edición con la tecla Escape si no hay un guardado en curso
document.addEventListener("keydown", (event) => {
    const overlay = document.getElementById("modal-editar-overlay");
    if (event.key === "Escape" && overlay && overlay.style.display === "flex" && !guardando) {
        cerrarModal();
    }
});

/**
 * Extrae el token CSRF inyectado por Django en el formulario de la página.
 * @returns {string} Token CSRF activo o cadena vacía si no se encuentra.
 */
function obtenerCSRFToken() {
    const input = document.querySelector("[name=csrfmiddlewaretoken]");
    return input ? input.value : "";
}

/**
 * Escapa caracteres HTML especiales utilizando un nodo DOM temporal para evitar
 * inyección de código (XSS) al renderizar nombres o correos en `innerHTML`.
 * @param {*} texto - Cadena a sanear.
 * @returns {string} Cadena segura con entidades HTML escapadas.
 */
function escaparHTML(texto) {
    const div = document.createElement("div");
    div.textContent = texto ?? "";
    return div.innerHTML;
}

/**
 * Genera las iniciales (1 o 2 letras en mayúscula) a partir del nombre del usuario
 * para mostrarlas dentro del avatar circular.
 * @param {string} nombre - Nombre completo del usuario.
 * @returns {string} Iniciales (ej. "KP" para "Kristian Pinzon", "U" si está vacío).
 */
function obtenerIniciales(nombre) {
    const partes = String(nombre || "")
        .trim()
        .split(/\s+/)
        .filter(Boolean);

    if (partes.length === 0) return "U";
    if (partes.length === 1) return partes[0].slice(0, 2).toUpperCase();
    return (partes[0][0] + partes[partes.length - 1][0]).toUpperCase();
}

// ============================================================================
// 3. CONTROL DE TEMA VISUAL (MODO DÍA / MODO NOCHE)
// ============================================================================

/**
 * Aplica las clases CSS correspondientes al tema claro u oscuro, actualiza el
 * icono, la etiqueta y el `aria-label` del botón, y guarda la preferencia en `localStorage`.
 * @param {boolean} esOscuro - `true` para activar modo noche, `false` para modo día.
 */
function aplicarTema(esOscuro) {
    const page = document.getElementById("usuarios-page");
    const btn = document.getElementById("btn-theme-toggle");
    const icon = document.getElementById("theme-toggle-icon");
    const label = document.getElementById("theme-toggle-label");
    const dot = document.getElementById("theme-switch-dot");

    page.classList.toggle("tema-oscuro", esOscuro);
    document.body.classList.toggle("usuarios-dark-body", esOscuro);
    dot.classList.toggle("active", esOscuro);

    icon.innerHTML = esOscuro ? SVG_SOL : SVG_LUNA;
    label.textContent = esOscuro ? "Modo día" : "Modo noche";
    btn.setAttribute("aria-label", esOscuro ? "Activar modo día" : "Activar modo noche");

    localStorage.setItem("admin-theme", esOscuro ? "dark" : "light");
}

/**
 * Invierte el estado actual del tema visual leyendo si `#usuarios-page`
 * posee la clase `.tema-oscuro`.
 */
function alternarTema() {
    const page = document.getElementById("usuarios-page");
    aplicarTema(!page.classList.contains("tema-oscuro"));
}

// ============================================================================
// 4. CARGA DE DATOS, ESTADÍSTICAS Y RENDERIZADO DE TABLA
// ============================================================================

/**
 * Consulta la API de usuarios (`GET`), gestiona los estados visuales de carga y
 * error, valida que la respuesta sea JSON y actualiza las métricas y la tabla.
 * @async
 */
async function cargarUsuarios() {
    const btnRecargar = document.getElementById("btn-recargar");
    const iconRecargar = document.getElementById("recargar-icon");
    const errorBox = document.getElementById("usuarios-error");
    const errorTexto = document.getElementById("usuarios-error-texto");
    const loadingBox = document.getElementById("usuarios-loading");
    const contenidoBox = document.getElementById("usuarios-contenido");

    btnRecargar.disabled = true;
    iconRecargar.classList.add("spin");
    errorBox.style.display = "none";

    // Muestra el indicador de carga inicial solo si aún no hay registros en pantalla
    if (usuarios.length === 0) {
        loadingBox.style.display = "flex";
        contenidoBox.style.display = "none";
    }

    try {
        const res = await fetch(obtenerUrlApiUsuarios(), {
            cache: "no-store",
            credentials: "same-origin",
            headers: {
                "Accept": "application/json",
                "X-Requested-With": "XMLHttpRequest",
            },
        });

        const texto = await res.text();
        let data;
        try {
            data = JSON.parse(texto);
        } catch {
            throw new Error(`El servidor respondió HTML en lugar de JSON (HTTP ${res.status}).`);
        }

        if (!res.ok) {
            throw new Error(data.error || "Error al obtener usuarios");
        }

        usuarios = Array.isArray(data) ? data : [];
        actualizarEstadisticas();
        renderizarTabla();
    } catch (err) {
        errorTexto.textContent = err.message || "Error al cargar los usuarios";
        errorBox.style.display = "flex";
    } finally {
        loadingBox.style.display = "none";
        contenidoBox.style.display = "block";
        btnRecargar.disabled = false;
        iconRecargar.classList.remove("spin");
    }
}

/**
 * Recalcula los contadores superiores de usuarios totales y desglosados por rol
 * (`ADMIN`, `EMPLEADO` y `CLIENTE`).
 */
function actualizarEstadisticas() {
    document.getElementById("stat-total").textContent = usuarios.length;
    document.getElementById("stat-admins").textContent = usuarios.filter(u => u.rol === "ADMIN").length;
    document.getElementById("stat-empleados").textContent = usuarios.filter(u => u.rol === "EMPLEADO").length;
    document.getElementById("stat-clientes").textContent = usuarios.filter(u => u.rol === "CLIENTE").length;
}

/**
 * Filtra el arreglo `usuarios` según el término de búsqueda (nombre o email) y el
 * selector de rol, actualiza los contadores de resultados y renderiza las filas
 * en `#usuarios-tbody` (o un estado vacío si no hay coincidencias).
 */
function renderizarTabla() {
    const termino = document.getElementById("input-busqueda").value.trim().toLowerCase();
    const filtroRol = document.getElementById("filtro-rol").value;

    const filtrados = usuarios.filter((usuario) => {
        const coincideBusqueda =
            !termino ||
            usuario.nombre.toLowerCase().includes(termino) ||
            usuario.email.toLowerCase().includes(termino);

        const coincideRol = filtroRol === "TODOS" || usuario.rol === filtroRol;
        return coincideBusqueda && coincideRol;
    });

    document.getElementById("count-filtrados").textContent = filtrados.length;
    document.getElementById("count-total").textContent = usuarios.length;

    const btnLimpiar = document.getElementById("btn-limpiar-filtros");
    btnLimpiar.style.display = (termino || filtroRol !== "TODOS") ? "inline-block" : "none";

    const tbody = document.getElementById("usuarios-tbody");

    // Estado vacío cuando no hay registros o ningún usuario cumple el filtro
    if (filtrados.length === 0) {
        const tituloVacio = usuarios.length === 0
            ? "No hay usuarios registrados"
            : "No encontramos resultados";
        const descVacio = usuarios.length === 0
            ? "Cuando existan cuentas registradas aparecerán aquí."
            : "Prueba con otro nombre, correo o filtro de rol.";

        tbody.innerHTML = `
            <tr>
                <td colspan="4">
                    <div class="empty-state">
                        <div class="empty-icon">${SVG_USERS}</div>
                        <h3>${tituloVacio}</h3>
                        <p>${descVacio}</p>
                    </div>
                </td>
            </tr>
        `;
        return;
    }

    // Construcción de filas con animación escalonada (--row-delay)
    tbody.innerHTML = filtrados.map((usr, index) => {
        const nombreSeguro = escaparHTML(usr.nombre);
        const emailSeguro = escaparHTML(usr.email);
        const rolSeguro = escaparHTML(usr.rol);
        const rolClase = usr.rol.toLowerCase();
        const iniciales = escaparHTML(obtenerIniciales(usr.nombre));

        return `
            <tr class="usuario-row" style="--row-delay: ${index * 60}ms;">
                <td>
                    <div class="usuario-info">
                        <div class="usuario-avatar">${iniciales}</div>
                        <div class="usuario-name">
                            <strong>${nombreSeguro}</strong>
                            <span>ID #${usr.id}</span>
                        </div>
                    </div>
                </td>
                <td>
                    <span class="usuario-email">${emailSeguro}</span>
                </td>
                <td>
                    <span class="badge-rol badge-${rolClase}">
                        <span class="badge-dot"></span>
                        ${rolSeguro}
                    </span>
                </td>
                <td>
                    <div class="acciones-td">
                        <button
                            type="button"
                            class="btn-accion btn-editar"
                            onclick="abrirModalEditar(${usr.id})"
                        >
                            ${SVG_EDIT}
                            <span>Editar</span>
                        </button>

                        <button
                            type="button"
                            id="btn-eliminar-${usr.id}"
                            class="btn-accion btn-eliminar"
                            onclick="eliminarUsuario(${usr.id})"
                        >
                            ${SVG_TRASH}
                            <span>Eliminar</span>
                        </button>
                    </div>
                </td>
            </tr>
        `;
    }).join("");
}

/**
 * Restablece el campo de búsqueda y el filtro de rol a sus valores por defecto
 * y vuelve a renderizar la tabla completa.
 */
function limpiarFiltros() {
    document.getElementById("input-busqueda").value = "";
    document.getElementById("filtro-rol").value = "TODOS";
    renderizarTabla();
}

// ============================================================================
// 5. MODAL DE EDICIÓN DE USUARIO
// ============================================================================

/**
 * Busca un usuario por su ID, precarga sus datos en el formulario del modal,
 * actualiza la tarjeta de vista previa y muestra el overlay.
 * @param {number} id - Identificador único del usuario a editar.
 */
function abrirModalEditar(id) {
    const usr = usuarios.find(u => u.id === id);
    if (!usr) return;

    document.getElementById("edit-user-id").value = usr.id;
    document.getElementById("nombre-usuario").value = usr.nombre;
    document.getElementById("email-usuario").value = usr.email;
    document.getElementById("rol-usuario").value = usr.rol;

    actualizarPreviewModal();
    document.getElementById("modal-editar-overlay").style.display = "flex";
}

/**
 * Sincroniza en tiempo real el avatar, el nombre y el correo mostrados en la
 * tarjeta de vista previa superior del modal mientras el administrador escribe.
 */
function actualizarPreviewModal() {
    const nombre = document.getElementById("nombre-usuario").value || "Usuario";
    const email = document.getElementById("email-usuario").value || "";

    document.getElementById("modal-preview-avatar").textContent = obtenerIniciales(nombre);
    document.getElementById("modal-preview-nombre").textContent = nombre;
    document.getElementById("modal-preview-email").textContent = email;
}

/**
 * Oculta el modal de edición siempre que no exista una operación de guardado activa.
 */
function cerrarModal() {
    if (guardando) return;
    document.getElementById("modal-editar-overlay").style.display = "none";
}

/**
 * Cierra el modal únicamente cuando el usuario hace clic directamente sobre el
 * fondo oscuro exterior (`event.target === event.currentTarget`).
 * @param {MouseEvent} event - Evento de clic en el overlay.
 */
function cerrarModalAfuera(event) {
    if (event.target === event.currentTarget && !guardando) {
        cerrarModal();
    }
}

/**
 * Envía los datos editados del usuario al backend mediante una petición `PUT`,
 * bloquea los botones durante la operación, actualiza el arreglo local `usuarios`
 * y refresca las estadísticas y la tabla sin recargar la página.
 * @async
 * @param {SubmitEvent} event - Evento de envío del formulario del modal.
 */
async function guardarEdicion(event) {
    event.preventDefault();
    if (guardando) return;

    const id = Number(document.getElementById("edit-user-id").value);
    const nombre = document.getElementById("nombre-usuario").value.trim();
    const email = document.getElementById("email-usuario").value.trim();
    const rol = document.getElementById("rol-usuario").value;

    const btnGuardar = document.getElementById("btn-modal-guardar");
    const btnCancelar = document.getElementById("btn-modal-cancelar");
    const btnCerrar = document.getElementById("btn-modal-close");

    try {
        guardando = true;
        btnGuardar.disabled = true;
        btnCancelar.disabled = true;
        btnCerrar.disabled = true;
        btnGuardar.innerHTML = `<span class="button-spinner"></span> Guardando...`;

        const res = await fetch(obtenerUrlApiUsuarios(), {
            method: "PUT",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-CSRFToken": obtenerCSRFToken(),
                "X-Requested-With": "XMLHttpRequest",
            },
            body: JSON.stringify({ id, nombre, email, rol }),
        });

        const data = await res.json().catch(() => null);

        if (!res.ok) {
            throw new Error(data?.error || "Error al actualizar la información");
        }

        // Actualiza el registro en memoria y sincroniza la UI
        usuarios = usuarios.map(usr =>
            usr.id === id ? { ...usr, nombre, email, rol } : usr
        );

        actualizarEstadisticas();
        renderizarTabla();
        guardando = false;
        cerrarModal();
    } catch (err) {
        alert(err.message || "Error al guardar los cambios");
    } finally {
        guardando = false;
        btnGuardar.disabled = false;
        btnCancelar.disabled = false;
        btnCerrar.disabled = false;
        btnGuardar.textContent = "Guardar cambios";
    }
}

// ============================================================================
// 6. ELIMINACIÓN DE USUARIO
// ============================================================================

/**
 * Solicita confirmación al administrador y envía una petición `DELETE` al backend
 * enviando el `id` tanto por parámetro de consulta (`?id=`) como en el cuerpo JSON.
 * Si tiene éxito, remueve el usuario de la lista en memoria y actualiza la vista.
 * @async
 * @param {number} id - Identificador único del usuario a eliminar.
 */
async function eliminarUsuario(id) {
    if (!confirm("¿Estás seguro de que deseas eliminar este usuario?")) {
        return;
    }

    const btnEliminar = document.getElementById(`btn-eliminar-${id}`);
    if (btnEliminar) {
        btnEliminar.disabled = true;
        btnEliminar.innerHTML = `${SVG_TRASH}<span>Eliminando...</span>`;
    }

    try {
        const res = await fetch(`${obtenerUrlApiUsuarios()}?id=${encodeURIComponent(id)}`, {
            method: "DELETE",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-CSRFToken": obtenerCSRFToken(),
                "X-Requested-With": "XMLHttpRequest",
            },
            body: JSON.stringify({ id: Number(id) }),
        });

        const texto = await res.text();
        let data = null;
        try {
            data = texto ? JSON.parse(texto) : null;
        } catch {
            throw new Error(`El servidor respondió HTML en lugar de JSON (HTTP ${res.status}).`);
        }

        if (!res.ok) {
            throw new Error(data?.error || "No se pudo eliminar el usuario");
        }

        // Elimina el usuario del arreglo local y refresca contadores y tabla
        usuarios = usuarios.filter(usr => usr.id !== id);
        actualizarEstadisticas();
        renderizarTabla();
    } catch (err) {
        alert(err.message || "Error al eliminar");
        if (btnEliminar) {
            btnEliminar.disabled = false;
            btnEliminar.innerHTML = `${SVG_TRASH}<span>Eliminar</span>`;
        }
    }
}