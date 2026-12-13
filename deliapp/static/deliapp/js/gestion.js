
// ============================================================================
// 1. ESTADO GLOBAL Y CARGA INICIAL DESDE DJANGO
// ============================================================================

/**
 * Busca el elemento HTML que contiene los pedidos enviados por Django.
 *
 * En la plantilla se utiliza un elemento similar a:
 * <script id="pedidos-data" type="application/json">...</script>
 *
 * JSON es un formato de texto utilizado para intercambiar información
 * entre Django y JavaScript.
 */
const pedidosElement = document.getElementById("pedidos-data");

/** Almacena todos los pedidos que se muestran en el panel. */
let pedidos = [];

try {
    // Obtiene el contenido JSON y lo convierte en un arreglo de JavaScript.
    const contenido = pedidosElement ? pedidosElement.textContent.trim() : "";
    pedidos = contenido ? JSON.parse(contenido) : [];
} catch (e) {
    // Si los datos no tienen un formato JSON válido, inicia sin pedidos.
    pedidos = [];
}

/** Estado seleccionado actualmente en los botones de filtro. */
let filtroActual = "TODOS";

/** Texto escrito por el administrador en el buscador. */
let busquedaActual = "";

/**
 * Relaciona los estados internos de Django con los nombres
 * que se muestran al usuario.
 */
const estadoTexto = {
    PENDIENTE: "Pendiente",
    EN_PREPARACION: "En preparación",
    ENTREGADO: "Listo",
    CANCELADO: "Cancelado",
};

// ============================================================================
// 2. FORMATO DE PRECIOS, HORAS Y NOTIFICACIONES
// ============================================================================

/**
 * Convierte un número en moneda colombiana.
 *
 * Intl.NumberFormat permite mostrar números según el formato de un país.
 * COP representa el peso colombiano.
 */
const formatoPrecio = (valor) =>
    new Intl.NumberFormat("es-CO", {
        style: "currency",
        currency: "COP",
        maximumFractionDigits: 0,
    }).format(valor);

/**
 * Convierte la fecha de un pedido en una hora legible.
 *
 * Date transforma el texto recibido en una fecha.
 * Si la fecha no es válida, muestra "--:--".
 */
const formatoHora = (fecha) => {
    const fechaPedido = new Date(fecha);

    if (Number.isNaN(fechaPedido.getTime())) return "--:--";

    return fechaPedido.toLocaleTimeString("es-CO", {
        hour: "2-digit",
        minute: "2-digit",
    });
};

/**
 * Muestra una notificación temporal en pantalla.
 *
 * setTimeout oculta la notificación después de 2.8 segundos.
 * clearTimeout cancela el temporizador anterior para evitar conflictos.
 */
function mostrarToast(mensaje) {
    const toastEl = document.getElementById("toast");

    if (!toastEl) return;

    toastEl.textContent = mensaje;
    toastEl.style.display = "block";

    clearTimeout(window._toastTimer);

    window._toastTimer = setTimeout(() => {
        toastEl.style.display = "none";
    }, 2800);
}

// ============================================================================
// 3. EVENTOS DE INTERFAZ: SCROLL, BÚSQUEDA Y FILTROS
// ============================================================================

// Muestra el botón "Volver arriba" cuando se desplaza la página más de 300px.
const btnArriba = document.getElementById("boton-arriba");

if (btnArriba) {
    window.addEventListener("scroll", () => {
        btnArriba.style.display = window.scrollY > 300 ? "grid" : "none";
    });
}

// Actualiza la búsqueda cada vez que el administrador escribe.
const inputBusqueda = document.getElementById("input-busqueda");

if (inputBusqueda) {
    inputBusqueda.addEventListener("input", (e) => {
        busquedaActual = e.target.value;
        renderizarTabla();
    });
}

// Asigna el evento de clic a cada botón de filtro.
document.querySelectorAll("#filtros-container .filtro").forEach((btn) => {
    btn.addEventListener("click", () => {

        // Quita la selección visual de los demás botones.
        document.querySelectorAll("#filtros-container .filtro").forEach((b) => {
            b.classList.remove("activo");
        });

        // Marca el filtro seleccionado y guarda su estado.
        btn.classList.add("activo");
        filtroActual = btn.dataset.filtro;

        // Actualiza la tabla con el filtro elegido.
        renderizarTabla();
    });
});

// ============================================================================
// 4. MÉTRICAS, GRÁFICAS Y TABLA DE PEDIDOS
// ============================================================================

/**
 * Actualiza las estadísticas generales, las gráficas y los contadores.
 *
 * filter() crea un arreglo con los elementos que cumplen una condición.
 * reduce() recorre los elementos y acumula sus valores en un resultado.
 */
function renderizarDashboard() {

    // Cuenta los pedidos según su estado.
    const pendientes = pedidos.filter((p) => p.estado === "PENDIENTE").length;
    const preparacion = pedidos.filter((p) => p.estado === "EN_PREPARACION").length;
    const entregados = pedidos.filter((p) => p.estado === "ENTREGADO").length;
    const cancelados = pedidos.filter((p) => p.estado === "CANCELADO").length;

    // Suma los ingresos, excluyendo los pedidos cancelados.
    const ingresos = pedidos
        .filter((p) => p.estado !== "CANCELADO")
        .reduce((total, p) => total + Number(p.total || 0), 0);

    // Actualiza los indicadores principales (KPIs).
    document.getElementById("hero-activos").textContent = pendientes + preparacion;
    document.getElementById("stat-total").textContent = pedidos.length;
    document.getElementById("stat-pendientes").textContent = pendientes;
    document.getElementById("stat-preparacion").textContent = preparacion;
    document.getElementById("stat-ingresos").textContent = formatoPrecio(ingresos);

    // Actualiza las barras de progreso sin permitir que superen el 100%.
    document.getElementById("linea-pendientes").style.width =
        `${Math.min(pendientes * 12 + 8, 100)}%`;

    document.getElementById("linea-preparacion").style.width =
        `${Math.min(preparacion * 15 + 10, 100)}%`;

    // Actualiza los números de los botones de filtro.
    document.getElementById("count-TODOS").textContent = pedidos.length;
    document.getElementById("count-PENDIENTE").textContent = pendientes;
    document.getElementById("count-EN_PREPARACION").textContent = preparacion;
    document.getElementById("count-LISTOS").textContent = entregados;
    document.getElementById("count-ENTREGADO").textContent = entregados;

    // ------------------------------------------------------------------------
    // GRÁFICA DE PEDIDOS POR ESTADO
    // ------------------------------------------------------------------------

    // Obtiene el valor más alto para calcular las proporciones de las barras.
    const maxEstado = Math.max(pendientes, preparacion, entregados, cancelados, 1);

    const barrasData = [
        { nombre: "Pendientes", valor: pendientes, clase: "barra-roja" },
        { nombre: "Preparación", valor: preparacion, clase: "barra-naranja" },
        { nombre: "Listos", valor: entregados, clase: "barra-verde" },
        { nombre: "Cancelados", valor: cancelados, clase: "barra-gris" },
    ];

    /**
     * map() transforma cada elemento del arreglo en una barra HTML.
     * join("") une todas las barras para insertarlas en la página.
     */
    document.getElementById("barras-estado").innerHTML = barrasData
        .map((item) => `
            <div class="barra-columna">
                <div class="barra-valor">${item.valor}</div>
                <div class="barra-fondo">
                    <div
                        class="barra ${item.clase}"
                        style="height: ${(item.valor / maxEstado) * 100}%"
                    ></div>
                </div>
                <span>${item.nombre}</span>
            </div>
        `)
        .join("");

    // ------------------------------------------------------------------------
    // GRÁFICA DE LOS CINCO PRODUCTOS MÁS VENDIDOS
    // ------------------------------------------------------------------------

    /**
     * Acumula las unidades vendidas de cada producto.
     * El nombre del producto funciona como identificador dentro del objeto.
     */
    const cantidades = {};

    pedidos.forEach((p) => {
        (p.items || []).forEach((item) => {
            cantidades[item.nombre] =
                (cantidades[item.nombre] || 0) + Number(item.cantidad || 0);
        });
    });

    /**
     * Object.entries() convierte el objeto en pares [nombre, cantidad].
     * sort() ordena de mayor a menor.
     * slice(0, 5) conserva únicamente los cinco primeros resultados.
     */
    const populares = Object.entries(cantidades)
        .sort((a, b) => b[1] - a[1])
        .slice(0, 5);

    const maxProducto = populares.length > 0
        ? Math.max(...populares.map(([, c]) => c))
        : 1;

    const prodContainer = document.getElementById("productos-grafica");

    if (populares.length === 0) {
        prodContainer.innerHTML =
            `<div class="sin-datos">Todavía no hay productos registrados.</div>`;
    } else {
        prodContainer.innerHTML = populares
            .map(([nombre, cantidad], idx) => `
                <div class="producto-barra">
                    <div class="producto-barra-info">
                        <span><b>0${idx + 1}</b> ${nombre}</span>
                        <strong>${cantidad}</strong>
                    </div>
                    <div class="linea-producto">
                        <span style="width: ${(cantidad / maxProducto) * 100}%"></span>
                    </div>
                </div>
            `)
            .join("");
    }

    // Actualiza también la tabla de pedidos.
    renderizarTabla();
}

/**
 * Filtra los pedidos por estado y por texto de búsqueda.
 *
 * La búsqueda permite encontrar pedidos mediante el nombre del cliente,
 * el identificador del pedido o el nombre de sus productos.
 */
function renderizarTabla() {

    const texto = busquedaActual.toLowerCase().trim();

    const filtrados = pedidos.filter((pedido) => {

        // Comprueba si el pedido coincide con el filtro seleccionado.
        const coincideFiltro =
            filtroActual === "TODOS"
                ? true
                : filtroActual === "LISTOS"
                ? pedido.estado === "ENTREGADO"
                : pedido.estado === filtroActual;

        // Reúne los nombres de los productos para permitir buscarlos.
        const productosTexto = (pedido.items || [])
            .map((i) => i.nombre)
            .join(" ")
            .toLowerCase();

        // Comprueba si coincide con el cliente, el identificador o un producto.
        const coincideBusqueda =
            !texto ||
            (pedido.cliente || "").toLowerCase().includes(texto) ||
            String(pedido.id).includes(texto) ||
            productosTexto.includes(texto);

        return coincideFiltro && coincideBusqueda;
    });

    const contenedor = document.getElementById("tabla-contenedor");

    // Informa cuando no existen pedidos que coincidan con la búsqueda.
    if (filtrados.length === 0) {
        contenedor.innerHTML = `
            <div class="sin-pedidos">
                <div class="sin-pedidos-numero">00</div>
                <h3>No encontramos pedidos</h3>
                <p>Prueba con otro filtro o cambia la búsqueda.</p>
            </div>
        `;
        return;
    }

    // Construye cada fila con la información del pedido.
    const filasHTML = filtrados
        .map((pedido, index) => {

            const inicial = (pedido.cliente || "?").charAt(0).toUpperCase();

            // Genera la lista de productos y sus cantidades.
            const itemsHTML = (pedido.items || [])
                .map((item) => `
                    <div class="producto-linea">
                        <span>${item.cantidad}x</span>
                        <strong>${item.nombre}</strong>
                    </div>
                `)
                .join("");

            return `
                <article
                    class="pedido-fila"
                    style="animation-delay: ${index * 0.05}s"
                >
                    <div class="pedido-numero">
                        <strong>#${pedido.id}</strong>
                        <small>Pedido</small>
                    </div>

                    <div class="cliente-info">
                        <div class="cliente-avatar">${inicial}</div>
                        <div>
                            <strong>${pedido.cliente}</strong>
                            <small>${pedido.direccion || "Sin dirección"}</small>
                        </div>
                    </div>

                    <div class="productos-info">
                        ${itemsHTML}
                    </div>

                    <div class="total-info">
                        ${formatoPrecio(Number(pedido.total || 0))}
                    </div>

                    <div class="estado-columna">
                        <span class="estado estado-${pedido.estado.toLowerCase()}">
                            <i></i>
                            ${estadoTexto[pedido.estado] || pedido.estado}
                        </span>

                        <!-- Permite cambiar el estado del pedido desde la tabla. -->
                        <select onchange="cambiarEstado(${pedido.id}, this)">
                            <option value="PENDIENTE" ${pedido.estado === "PENDIENTE" ? "selected" : ""}>Pendiente</option>
                            <option value="EN_PREPARACION" ${pedido.estado === "EN_PREPARACION" ? "selected" : ""}>En preparación</option>
                            <option value="ENTREGADO" ${pedido.estado === "ENTREGADO" ? "selected" : ""}>Listo / Entregado</option>
                            <option value="CANCELADO" ${pedido.estado === "CANCELADO" ? "selected" : ""}>Cancelado</option>
                        </select>
                    </div>

                    <div class="hora-info">
                        ${formatoHora(pedido.fecha)}
                    </div>
                </article>
            `;
        })
        .join("");

    // Inserta los encabezados y las filas dentro del contenedor de la tabla.
    contenedor.innerHTML = `
        <div class="tabla-head">
            <span>Pedido</span>
            <span>Cliente</span>
            <span>Productos</span>
            <span>Total</span>
            <span>Estado</span>
            <span>Hora</span>
        </div>
        <div class="tabla-body">
            ${filasHTML}
        </div>
    `;
}

// ============================================================================
// 5. COMUNICACIÓN CON LA API DE DJANGO
// ============================================================================

/**
 * Consulta los pedidos directamente desde Django.
 *
 * async/await permite esperar la respuesta del servidor sin bloquear
 * el funcionamiento general del navegador.
 *
 * fetch() realiza la solicitud HTTP y res.json() convierte la respuesta
 * JSON en información que JavaScript puede utilizar.
 */
async function cargarPedidos() {

    const contenedor = document.getElementById("tabla-contenedor");
    const errorBox = document.getElementById("mensaje-error");

    if (errorBox) errorBox.style.display = "none";

    // Muestra un indicador mientras se consultan los pedidos.
    contenedor.innerHTML = `
        <div class="cargando">
            <div class="loader"></div>
            <strong>Cargando pedidos...</strong>
            <span>Estamos consultando la información.</span>
        </div>
    `;

    try {
        // GET solicita información sin modificar los datos del servidor.
        const res = await fetch("/api/gestion/pedidos/", {
            cache: "no-store"
        });

        if (!res.ok) {
            throw new Error("No se pudieron cargar los pedidos.");
        }

        // Guarda los pedidos más recientes recibidos desde Django.
        pedidos = await res.json();

        renderizarDashboard();

    } catch (err) {

        // Muestra el error únicamente si los elementos HTML existen.
        if (errorBox) errorBox.style.display = "block";

        const textoError = document.getElementById("texto-error");
        if (textoError) textoError.textContent = err.message;

        contenedor.innerHTML = "";
    }
}

/**
 * Actualiza el estado de un pedido en Django.
 *
 * PATCH permite modificar una parte de un registro existente.
 *
 * El token CSRF es una medida de seguridad de Django que se envía
 * para validar que la solicitud procede de una sesión autorizada.
 *
 * @param {number} id Identificador del pedido.
 * @param {HTMLSelectElement} selectEl Selector que contiene el nuevo estado.
 */
async function cambiarEstado(id, selectEl) {

    const nuevoEstado = selectEl.value;

    // Obtiene el token CSRF generado por Django.
    const csrfInput = document.querySelector("[name=csrfmiddlewaretoken]");
    const csrfToken = csrfInput ? csrfInput.value : "";

    if (!csrfToken) {
        mostrarToast("No se encontró el token de seguridad.");
        return;
    }

    // Evita que el usuario realice varios cambios al mismo tiempo.
    selectEl.disabled = true;

    // Conserva el estado anterior por si Django rechaza la actualización.
    const pedidoAnterior = pedidos.find((p) => p.id === id);
    const estadoAnterior = pedidoAnterior ? pedidoAnterior.estado : "";

    try {
        const res = await fetch(`/api/empleado/pedidos/${id}/`, {
            method: "PATCH",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken,
            },
            body: JSON.stringify({
                estado: nuevoEstado
            }),
        });

        // Si Django devuelve un error, intenta obtener su mensaje.
        if (!res.ok) {
            const errData = await res.json().catch(() => ({}));

            throw new Error(
                errData.error || "No se pudo actualizar el pedido."
            );
        }

        /**
         * Actualiza el arreglo local sin volver a consultar todos los pedidos.
         *
         * map() crea un nuevo arreglo.
         * ...p conserva los demás datos del pedido.
         * Únicamente se modifica el estado del pedido seleccionado.
         */
        pedidos = pedidos.map((p) =>
            p.id === id
                ? { ...p, estado: nuevoEstado }
                : p
        );

        // Refresca estadísticas, gráficas y tabla.
        renderizarDashboard();

        mostrarToast("Estado del pedido actualizado");

    } catch (err) {

        mostrarToast(err.message);

        // Recupera el estado anterior si la actualización no fue exitosa.
        pedidos = pedidos.map((p) =>
            p.id === id
                ? { ...p, estado: estadoAnterior }
                : p
        );

        renderizarDashboard();

    } finally {
        // Reactiva el selector tanto si la operación funcionó como si falló.
        selectEl.disabled = false;
    }
}

// ============================================================================
// 6. INICIALIZACIÓN DEL MÓDULO
// ============================================================================

/**
 * Si Django ya incluyó pedidos en el HTML, los muestra inmediatamente.
 * Si no hay información inicial, consulta la API para obtenerla.
 */
if (pedidos.length > 0) {
    renderizarDashboard();
} else {
    cargarPedidos();
}

// ============================================================================
// FIN DEL MÓDULO DE GESTIÓN DE PEDIDOS
// ============================================================================
