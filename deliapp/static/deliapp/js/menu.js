/**
- ============================================================================
- MÓDULO DE MENÚ, CARRITO DE COMPRAS Y CHECKOUT (WOMPI / EFECTIVO)
- ============================================================================
- Gestiona la experiencia completa de compra del cliente en el catálogo:
- - Filtrado en tiempo real por categoría y búsqueda sin distinción de tildes.
- - Cálculo dinámico de precios con descuento y formato en pesos colombianos.
- - Persistencia segura del carrito en `localStorage` con control de stock.
- - Drawer lateral interactivo (abrir, cerrar, modificar cantidades, vaciar).
- - Validación de límites mínimos y máximos en los campos del cliente.
- - Envío de pedidos a la API de Django con protección CSRF y pasarela Wompi.
 */
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    // =========================================================
    // 1. CONFIGURACIÓN GENERAL Y ENDPOINTS
    // =========================================================

    /** Atributos `data-*` inyectados en el <body> por la plantilla Django */
    const pageConfig = document.body?.dataset || {};

    /** Clave única utilizada para persistir el carrito en localStorage */
    const STORAGE_KEY = "deliarepas_carrito_django";

    /** Ruta de imagen de respaldo cuando falla la carga o no existe fotografía */
    const FALLBACK_IMG =
        pageConfig.fallbackImg || "/static/deliapp/img/arepa3.jpg";

    /** Endpoint REST para registrar un nuevo pedido en Django */
    const URL_PEDIDOS =
        pageConfig.urlPedidos || "/api/pedidos/";

    /** Endpoint REST para generar los parámetros de firma de Wompi */
    const URL_INICIAR_PAGO =
        pageConfig.urlIniciarPago || "/api/pagos/iniciar/";

    /** Vista de retorno tras finalizar una transacción en el widget de Wompi */
    const URL_RETORNO_PAGO =
        pageConfig.urlRetornoPago || "/pagos/retorno/";

    /** Vista de consulta de estado de pedido si el pago no se confirma de inmediato */
    const URL_CONSULTAR_PEDIDO =
        pageConfig.urlConsultarPedido || "/consultar-pedido/";

    /** Límites de longitud para los campos del cliente */
    const LIMITES_CAMPOS = {
        nombre: { min: 3, max: 25 },
        apellido: { min: 3, max: 25 },
        telefono: { min: 7, max: 16 },
        direccion: { min: 5, max: 120 }
    };

    /** Formateador numérico para moneda colombiana (COP) sin decimales */
    const dineroCOP = new Intl.NumberFormat("es-CO", {
        style: "currency",
        currency: "COP",
        maximumFractionDigits: 0
    });

    // =========================================================
    // 2. REFERENCIAS A ELEMENTOS DEL DOM Y ESTADO REACTIVO
    // =========================================================

    const cards = [...document.querySelectorAll(".menu-card")];
    const searchInput = document.getElementById("searchInput");
    const btnClearSearch = document.getElementById("btnClearSearch");
    const catButtons = [...document.querySelectorAll(".cat-chip")];
    const menuSinResultados = document.getElementById("menuSinResultados");
    const btnResetFiltros = document.getElementById("btnResetFiltros");

    const toastEl = document.getElementById("menuToast");
    const toastText = document.getElementById("menuToastText");

    const btnAbrirCarrito = document.getElementById("btnAbrirCarrito");
    const btnCerrarCarrito = document.getElementById("btnCerrarCarrito");
    const cartOverlay = document.getElementById("cartOverlay");
    const cartBadge = document.getElementById("cartBadge");
    const cartDrawerTitle = document.getElementById("cartDrawerTitle");

    const cartEmptyView = document.getElementById("cartEmptyView");
    const cartActiveView = document.getElementById("cartActiveView");
    const cartSuccessView = document.getElementById("cartSuccessView");
    const cartItemsList = document.getElementById("cartItemsList");

    const cartSubtotal = document.getElementById("cartSubtotal");
    const cartSubtotalItems = document.getElementById("cartSubtotalItems");
    const cartTotalUnidades = document.getElementById("cartTotalUnidades");

    const checkoutForm = document.getElementById("checkoutForm");
    const nombreInput = document.getElementById("nombreCliente");
    const apellidoInput = document.getElementById("apellidoCliente");
    const telefonoInput = document.getElementById("telefonoCliente");
    const direccionInput = document.getElementById("direccionCliente");

    const btnConfirmarPedido = document.getElementById("btnConfirmarPedido");
    const btnVaciarCarrito = document.getElementById("btnVaciarCarrito");
    const radiosMetodoPago = [...document.querySelectorAll('input[name="metodoPago"]')];

    /** @type {string} Categoría seleccionada actualmente en los filtros */
    let categoriaActiva = "Todos";

    /** @type {number|null} Identificador del temporizador activo del toast */
    let toastTimer = null;

    /** @type {boolean} Bandera de bloqueo para evitar doble envío de pedido */
    let procesandoPedido = false;

    // =========================================================
    // 3. UTILIDADES GENERALES, SEGURIDAD HTTP Y DOM
    // =========================================================

    function numeroSeguro(valor, minimo = 0) {
        const numero = Number(valor);

        if (!Number.isFinite(numero)) {
            return minimo;
        }

        return Math.max(minimo, numero);
    }

    function escaparTexto(valor, predeterminado = "") {
        return String(valor ?? predeterminado).trim();
    }

    function normalizarTexto(valor) {
        return String(valor || "")
            .normalize("NFD")
            .replace(/[\u0300-\u036f]/g, "")
            .toLowerCase()
            .trim();
    }

    function crearTexto(tag, clase, contenido) {
        const elemento = document.createElement(tag);

        if (clase) {
            elemento.className = clase;
        }

        elemento.textContent = contenido;

        return elemento;
    }

    function mostrarToast(mensaje) {
        if (!toastEl || !toastText) {
            console.warn(mensaje);
            return;
        }

        toastText.textContent = mensaje;
        toastEl.hidden = false;

        clearTimeout(toastTimer);

        toastTimer = setTimeout(() => {
            toastEl.hidden = true;
        }, 3500);
    }

    async function leerRespuestaAPI(respuesta) {
        const contenido = await respuesta.text();

        if (!contenido) {
            return {};
        }

        try {
            return JSON.parse(contenido);
        } catch {
            throw new Error(
                "El servidor devolvió una respuesta inesperada. Intenta nuevamente."
            );
        }
    }

    function obtenerCookie(nombre) {
        const cookies = document.cookie
            ? document.cookie.split(";")
            : [];

        for (const cookie of cookies) {
            const parte = cookie.trim();

            if (parte.startsWith(`${nombre}=`)) {
                return decodeURIComponent(
                    parte.substring(nombre.length + 1)
                );
            }
        }

        return "";
    }

    function obtenerCSRFToken() {
        const tokenFormulario = checkoutForm?.querySelector(
            '[name="csrfmiddlewaretoken"]'
        )?.value;

        return tokenFormulario || obtenerCookie("csrftoken");
    }

    function obtenerCabeceras(csrfToken) {
        return {
            "Content-Type": "application/json",
            "X-CSRFToken": csrfToken,
            "X-Requested-With": "XMLHttpRequest"
        };
    }

    function ocultarCarrito() {
        if (!cartOverlay) return;

        cartOverlay.hidden = true;
        cartOverlay.style.display = "none";

        document.body.classList.remove("carrito-abierto");
    }

    // =========================================================
    // 4. PERSISTENCIA DEL CARRITO EN LOCALSTORAGE
    // =========================================================

    function cargarCarrito() {
        try {
            const guardado = localStorage.getItem(STORAGE_KEY);

            if (!guardado) {
                return [];
            }

            const datos = JSON.parse(guardado);

            if (!Array.isArray(datos)) {
                return [];
            }

            return datos
                .filter(item => {
                    if (!item || typeof item !== "object") {
                        return false;
                    }

                    const id = Number(item.id);
                    const cantidad = Number(item.cantidad);

                    return (
                        Number.isInteger(id) &&
                        id > 0 &&
                        Number.isInteger(cantidad) &&
                        cantidad > 0
                    );
                })
                .map(item => ({
                    id: Number(item.id),
                    nombre: escaparTexto(item.nombre, "Producto"),
                    precioUnitario: numeroSeguro(item.precioUnitario),
                    imagen: escaparTexto(item.imagen, FALLBACK_IMG),
                    stock: numeroSeguro(item.stock),
                    cantidad: Number(item.cantidad)
                }));
        } catch (error) {
            console.error("Error al cargar el carrito:", error);

            try {
                localStorage.removeItem(STORAGE_KEY);
            } catch (storageError) {
                console.error(storageError);
            }

            return [];
        }
    }

    let carrito = cargarCarrito();

    function guardarCarrito() {
        try {
            localStorage.setItem(
                STORAGE_KEY,
                JSON.stringify(carrito)
            );
        } catch (error) {
            console.error("Error al guardar el carrito:", error);

            mostrarToast(
                "No se pudo guardar el carrito en este navegador."
            );
        }

        renderCarrito();
    }

    function limpiarCarritoGuardado() {
        carrito = [];

        try {
            localStorage.removeItem(STORAGE_KEY);
        } catch (error) {
            console.error(
                "No se pudo limpiar el almacenamiento:",
                error
            );
        }

        renderCarrito();
    }

    // =========================================================
    // 5. CÁLCULO DE PRECIOS Y DESCUENTOS
    // =========================================================

    function calcularPrecioFinal(precio, descuento) {
        const valor = numeroSeguro(precio);
        const porcentaje = Math.min(100, numeroSeguro(descuento));

        return Math.round(valor * (1 - porcentaje / 100));
    }

    // =========================================================
    // 6. SELECCIÓN Y UI DE MÉTODOS DE PAGO
    // =========================================================

    function obtenerMetodoPagoSeleccionado() {
        const seleccionado = radiosMetodoPago.find(radio => radio.checked);
        return seleccionado?.value || "EFECTIVO";
    }

    function actualizarBotonPago() {
        const metodo = obtenerMetodoPagoSeleccionado();

        document.getElementById("labelPagoEfectivo")
            ?.classList.toggle("seleccionado", metodo === "EFECTIVO");

        document.getElementById("labelPagoOnline")
            ?.classList.toggle("seleccionado", metodo === "ONLINE");

        if (btnConfirmarPedido && !procesandoPedido) {
            btnConfirmarPedido.textContent =
                metodo === "ONLINE"
                    ? "Continuar al pago en línea"
                    : "Confirmar pedido en efectivo";
        }
    }

    radiosMetodoPago.forEach(radio => {
        radio.addEventListener("change", actualizarBotonPago);
    });

    // =========================================================
    // 7. GESTIÓN DE ÍTEMS EN EL CARRITO
    // =========================================================

    function agregarProducto(producto) {
        if (
            !producto ||
            !Number.isInteger(producto.id) ||
            producto.id <= 0
        ) {
            mostrarToast("No se pudo identificar este producto.");
            return;
        }

        if (producto.stock <= 0) {
            mostrarToast("Este producto no está disponible.");
            return;
        }

        const existente = carrito.find(item => item.id === producto.id);

        if (existente) {
            if (existente.cantidad >= producto.stock) {
                mostrarToast("Ya alcanzaste el máximo disponible.");
                return;
            }

            existente.cantidad += 1;
        } else {
            carrito.push({
                ...producto,
                cantidad: 1
            });
        }

        guardarCarrito();
        mostrarToast(`${producto.nombre} añadido al carrito.`);
    }

    function cambiarCantidad(id, cambio) {
        const producto = carrito.find(item => item.id === id);

        if (!producto) return;

        const nuevaCantidad = producto.cantidad + cambio;

        if (nuevaCantidad <= 0) {
            eliminarProducto(id);
            return;
        }

        if (nuevaCantidad > producto.stock) {
            mostrarToast("No hay más unidades disponibles.");
            return;
        }

        producto.cantidad = nuevaCantidad;
        guardarCarrito();
    }

    function eliminarProducto(id) {
        carrito = carrito.filter(item => item.id !== id);
        guardarCarrito();
        mostrarToast("Producto eliminado del carrito.");
    }

    // =========================================================
    // 8. INICIALIZACIÓN DE TARJETAS DEL CATÁLOGO
    // =========================================================

    cards.forEach(card => {
        const precio = numeroSeguro(card.dataset.precio);
        const descuento = numeroSeguro(card.dataset.descuento);
        const precioFinal = calcularPrecioFinal(precio, descuento);

        card.dataset.precioFinal = String(precioFinal);

        const display = card.querySelector("[data-precio-display]");
        const original = card.querySelector(".precio-original");

        if (display) {
            display.textContent = dineroCOP.format(precioFinal);
        }

        if (original) {
            original.textContent = dineroCOP.format(precio);
        }

        const btnAgregar = card.querySelector(".btn-agregar");

        btnAgregar?.addEventListener("click", () => {
            agregarProducto({
                id: Number(card.dataset.id),
                nombre: escaparTexto(card.dataset.nombre, "Producto"),
                precioUnitario: precioFinal,
                imagen: escaparTexto(card.dataset.imagen, FALLBACK_IMG),
                stock: numeroSeguro(card.dataset.stock)
            });
        });
    });

    // =========================================================
    // 9. RENDERIZADO DEL PANEL LATERAL DEL CARRITO
    // =========================================================

    function renderCarrito() {
        const totalItems = carrito.reduce(
            (total, item) => total + item.cantidad,
            0
        );

        const subtotal = carrito.reduce(
            (total, item) => total + item.precioUnitario * item.cantidad,
            0
        );

        if (cartBadge) cartBadge.textContent = String(totalItems);
        if (cartDrawerTitle) cartDrawerTitle.textContent = `Tu Pedido (${totalItems})`;
        if (cartSubtotal) cartSubtotal.textContent = dineroCOP.format(subtotal);
        if (cartSubtotalItems) cartSubtotalItems.textContent = dineroCOP.format(subtotal);
        if (cartTotalUnidades) cartTotalUnidades.textContent = String(totalItems);
        if (cartSuccessView) cartSuccessView.hidden = true;

        if (carrito.length === 0) {
            if (cartEmptyView) cartEmptyView.hidden = false;
            if (cartActiveView) cartActiveView.hidden = true;

            cartItemsList?.replaceChildren();
            actualizarBotonPago();
            return;
        }

        if (cartEmptyView) cartEmptyView.hidden = true;
        if (cartActiveView) cartActiveView.hidden = false;

        if (!cartItemsList) {
            actualizarBotonPago();
            return;
        }

        cartItemsList.replaceChildren();

        carrito.forEach(item => {
            const fila = document.createElement("div");
            fila.className = "cart-item";

            const imagen = document.createElement("img");
            imagen.className = "cart-item-img";
            imagen.src = item.imagen || FALLBACK_IMG;
            imagen.alt = item.nombre;
            imagen.loading = "lazy";

            imagen.onerror = () => {
                imagen.onerror = null;
                imagen.src = FALLBACK_IMG;
            };

            const detalles = document.createElement("div");
            detalles.className = "cart-item-details";

            const nombre = crearTexto("h4", "", item.nombre);
            const precio = crearTexto(
                "span",
                "cart-item-price",
                dineroCOP.format(item.precioUnitario * item.cantidad)
            );

            const controles = document.createElement("div");
            controles.className = "cart-item-controls";

            const menos = crearTexto("button", "", "−");
            menos.type = "button";
            menos.setAttribute("aria-label", `Disminuir cantidad de ${item.nombre}`);

            const cantidad = crearTexto("span", "", String(item.cantidad));

            const mas = crearTexto("button", "", "+");
            mas.type = "button";
            mas.setAttribute("aria-label", `Aumentar cantidad de ${item.nombre}`);

            menos.addEventListener("click", () => cambiarCantidad(item.id, -1));
            mas.addEventListener("click", () => cambiarCantidad(item.id, 1));

            controles.append(menos, cantidad, mas);
            detalles.append(nombre, precio, controles);

            const eliminar = crearTexto("button", "cart-remove-btn", "×");
            eliminar.type = "button";
            eliminar.title = "Eliminar producto";
            eliminar.setAttribute("aria-label", `Eliminar ${item.nombre}`);

            eliminar.addEventListener("click", () => eliminarProducto(item.id));

            fila.append(imagen, detalles, eliminar);
            cartItemsList.appendChild(fila);
        });

        actualizarBotonPago();
    }

    // =========================================================
    // 10. BÚSQUEDA Y FILTRADO DEL MENÚ
    // =========================================================

    function filtrarMenu() {
        const texto = normalizarTexto(searchInput?.value || "");
        let visibles = 0;

        cards.forEach(card => {
            const nombre = normalizarTexto(card.dataset.nombre);
            const descripcion = normalizarTexto(card.dataset.descripcion);
            const categoria = normalizarTexto(card.dataset.categoria || "Arepas");

            const coincideCategoria =
                categoriaActiva === "Todos" ||
                categoria === normalizarTexto(categoriaActiva);

            const coincideTexto =
                nombre.includes(texto) ||
                descripcion.includes(texto);

            const mostrar = coincideCategoria && coincideTexto;
            card.hidden = !mostrar;

            if (mostrar) visibles++;
        });

        if (btnClearSearch) {
            btnClearSearch.hidden = texto.length === 0;
        }

        if (menuSinResultados) {
            menuSinResultados.hidden = visibles > 0;
        }
    }

    searchInput?.addEventListener("input", filtrarMenu);

    btnClearSearch?.addEventListener("click", () => {
        if (!searchInput) return;
        searchInput.value = "";
        filtrarMenu();
        searchInput.focus();
    });

    catButtons.forEach(button => {
        button.addEventListener("click", () => {
            catButtons.forEach(item => {
                item.classList.remove("activo");
                item.setAttribute("aria-pressed", "false");
            });

            button.classList.add("activo");
            button.setAttribute("aria-pressed", "true");

            categoriaActiva = button.dataset.categoria || "Todos";
            filtrarMenu();
        });
    });

    btnResetFiltros?.addEventListener("click", () => {
        if (searchInput) searchInput.value = "";
        categoriaActiva = "Todos";

        catButtons.forEach(button => {
            const activo = button.dataset.categoria === "Todos";
            button.classList.toggle("activo", activo);
            button.setAttribute("aria-pressed", String(activo));
        });

        filtrarMenu();
    });

    // =========================================================
    // 11. APERTURA, CIERRE Y VACIADO DEL CARRITO
    // =========================================================

    function abrirCarrito() {
        if (!cartOverlay) return;

        renderCarrito();

        cartOverlay.hidden = false;
        cartOverlay.style.display = "flex";
        document.body.classList.add("carrito-abierto");

        btnCerrarCarrito?.focus();
    }

    function cerrarCarrito() {
        if (!cartOverlay) return;

        ocultarCarrito();
        btnAbrirCarrito?.focus();
    }

    btnAbrirCarrito?.addEventListener("click", abrirCarrito);
    btnCerrarCarrito?.addEventListener("click", cerrarCarrito);
    document.getElementById("btnExplorarMenu")?.addEventListener("click", cerrarCarrito);
    document.getElementById("btnContinuarComprando")?.addEventListener("click", cerrarCarrito);

    cartOverlay?.addEventListener("click", event => {
        if (event.target === cartOverlay) cerrarCarrito();
    });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && cartOverlay && !cartOverlay.hidden) {
            cerrarCarrito();
        }
    });

    btnVaciarCarrito?.addEventListener("click", () => {
        if (carrito.length === 0) return;

        carrito = [];
        guardarCarrito();
        mostrarToast("Se vació tu carrito.");
    });

    // =========================================================
    // 12. CONFIGURACIÓN Y VALIDACIÓN DE CAMPOS DEL CLIENTE
    // =========================================================

    /**
     * Aplica dinámicamente los atributos `minLength` y `maxLength` desde JS,
     * recorta valores iniciales largos y bloquea excedentes en tiempo real.
     */
    function configurarLimitesCampos() {
        const configuracion = [
            { input: nombreInput, limites: LIMITES_CAMPOS.nombre, soloLetras: true },
            { input: apellidoInput, limites: LIMITES_CAMPOS.apellido, soloLetras: true },
            { input: telefonoInput, limites: LIMITES_CAMPOS.telefono, soloLetras: false },
            { input: direccionInput, limites: LIMITES_CAMPOS.direccion, soloLetras: false }
        ];

        configuracion.forEach(({ input, limites, soloLetras }) => {
            if (!input) return;

            input.minLength = limites.min;
            input.maxLength = limites.max;

            if (input.value.length > limites.max) {
                input.value = input.value.slice(0, limites.max);
            }

            input.addEventListener("input", () => {
                if (soloLetras) {
                    input.value = input.value.replace(
                        /[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ '\-]/g,
                        ""
                    );
                }

                if (input.value.length > limites.max) {
                    input.value = input.value.slice(0, limites.max);
                }
            });
        });
    }

    /**
     * Lee y valida los campos de entrega del formulario de checkout.
     * @returns {{nombre: string, apellido: string, telefono: string, direccion: string}}
     */
    function obtenerDatosCliente() {
        if (!nombreInput || !apellidoInput || !telefonoInput || !direccionInput) {
            throw new Error("No se encontraron todos los campos del pedido.");
        }

        const nombre = nombreInput.value.trim();
        const apellido = apellidoInput.value.trim();
        const telefono = telefonoInput.value.trim();
        const direccion = direccionInput.value.trim();

        if (!nombre || !apellido || !telefono || !direccion) {
            throw new Error("Completa todos los datos obligatorios.");
        }

        if (
            nombre.length < LIMITES_CAMPOS.nombre.min ||
            nombre.length > LIMITES_CAMPOS.nombre.max
        ) {
            nombreInput.focus();
            throw new Error(
                `El nombre debe tener entre ${LIMITES_CAMPOS.nombre.min} y ${LIMITES_CAMPOS.nombre.max} caracteres.`
            );
        }

        if (
            apellido.length < LIMITES_CAMPOS.apellido.min ||
            apellido.length > LIMITES_CAMPOS.apellido.max
        ) {
            apellidoInput.focus();
            throw new Error(
                `El apellido debe tener entre ${LIMITES_CAMPOS.apellido.min} y ${LIMITES_CAMPOS.apellido.max} caracteres.`
            );
        }

        if (
            telefono.length < LIMITES_CAMPOS.telefono.min ||
            telefono.length > LIMITES_CAMPOS.telefono.max
        ) {
            telefonoInput.focus();
            throw new Error(
                `El teléfono debe tener entre ${LIMITES_CAMPOS.telefono.min} y ${LIMITES_CAMPOS.telefono.max} caracteres.`
            );
        }

        if (
            direccion.length < LIMITES_CAMPOS.direccion.min ||
            direccion.length > LIMITES_CAMPOS.direccion.max
        ) {
            direccionInput.focus();
            throw new Error(
                `La dirección debe tener entre ${LIMITES_CAMPOS.direccion.min} y ${LIMITES_CAMPOS.direccion.max} caracteres.`
            );
        }

        return { nombre, apellido, telefono, direccion };
    }

    async function enviarPedido(payload, csrfToken) {
        const respuesta = await fetch(URL_PEDIDOS, {
            method: "POST",
            credentials: "same-origin",
            headers: obtenerCabeceras(csrfToken),
            body: JSON.stringify(payload)
        });

        const datos = await leerRespuestaAPI(respuesta);

        if (!respuesta.ok) {
            throw new Error(
                datos.error ||
                datos.detail ||
                "No se pudo registrar el pedido."
            );
        }

        if (!datos.id) {
            throw new Error(
                "El servidor no devolvió el identificador del pedido."
            );
        }

        return datos;
    }

    async function iniciarPago(pedido, csrfToken) {
        const respuesta = await fetch(URL_INICIAR_PAGO, {
            method: "POST",
            credentials: "same-origin",
            headers: obtenerCabeceras(csrfToken),
            body: JSON.stringify({ pedidoId: pedido.id })
        });

        const datosPago = await leerRespuestaAPI(respuesta);

        if (!respuesta.ok || !datosPago.ok) {
            throw new Error(
                datosPago.error ||
                "No se pudo iniciar la pasarela de pago."
            );
        }

        if (typeof window.WidgetCheckout === "undefined") {
            throw new Error(
                "No se cargó el widget de Wompi. Recarga la página."
            );
        }

        const camposNecesarios = [
            "currency",
            "amount_in_cents",
            "reference",
            "public_key",
            "signature_integrity",
            "pedido_id"
        ];

        const faltantes = camposNecesarios.filter(
            campo =>
                datosPago[campo] === undefined ||
                datosPago[campo] === null ||
                datosPago[campo] === ""
        );

        if (faltantes.length > 0) {
            throw new Error(
                "La información de pago está incompleta. Contacta al equipo."
            );
        }

        const telefonoLimpio = String(datosPago.customer_phone || "")
            .replace(/\D/g, "")
            .replace(/^57/, "");

        const checkout = new window.WidgetCheckout({
            currency: datosPago.currency,
            amountInCents: datosPago.amount_in_cents,
            reference: datosPago.reference,
            publicKey: datosPago.public_key,
            signature: {
                integrity: datosPago.signature_integrity
            },
            customerData: {
                fullName: datosPago.customer_name || "",
                phoneNumber: telefonoLimpio,
                phoneNumberPrefix: "+57"
            }
        });

        checkout.open(result => {
            const transaccion = result?.transaction;

            if (transaccion?.id) {
                limpiarCarritoGuardado();

                const parametros = new URLSearchParams({
                    pedido_id: String(datosPago.pedido_id),
                    id: String(transaccion.id)
                });

                window.location.href =
                    `${URL_RETORNO_PAGO}?${parametros.toString()}`;
                return;
            }

            mostrarToast(
                "El pago no fue confirmado. Puedes consultar el estado de tu pedido."
            );

            window.location.href = URL_CONSULTAR_PEDIDO;
        });
    }

    function mostrarPedidoConfirmado(datos, nombre) {
        limpiarCarritoGuardado();
        checkoutForm?.reset();

        if (cartBadge) cartBadge.textContent = "0";
        if (cartDrawerTitle) cartDrawerTitle.textContent = "¡Pedido confirmado!";

        const successClienteTitle = document.getElementById("successClienteTitle");
        const successPedidoId = document.getElementById("successPedidoId");
        const successMetodoText = document.getElementById("successMetodoText");
        const successTotalText = document.getElementById("successTotalText");

        if (successClienteTitle) {
            successClienteTitle.textContent = `¡Gracias por tu compra, ${nombre}!`;
        }
        if (successPedidoId) {
            successPedidoId.textContent = `#${datos.id}`;
        }
        if (successMetodoText) {
            successMetodoText.textContent =
                "Método seleccionado: Pago en efectivo contra entrega";
        }
        if (successTotalText) {
            successTotalText.textContent =
                `Total: ${dineroCOP.format(numeroSeguro(datos.total))}`;
        }

        if (cartEmptyView) cartEmptyView.hidden = true;
        if (cartActiveView) cartActiveView.hidden = true;
        if (cartSuccessView) cartSuccessView.hidden = false;
    }

    checkoutForm?.addEventListener("submit", async event => {
        event.preventDefault();

        if (procesandoPedido) return;

        if (carrito.length === 0) {
            mostrarToast("Agrega productos antes de confirmar.");
            return;
        }

        try {
            const cliente = obtenerDatosCliente();
            const csrfToken = obtenerCSRFToken();

            if (!csrfToken) {
                throw new Error(
                    "No se pudo validar el formulario. Recarga la página."
                );
            }

            const metodoPago = obtenerMetodoPagoSeleccionado();

            if (metodoPago !== "EFECTIVO" && metodoPago !== "ONLINE") {
                throw new Error("Selecciona un método de pago válido.");
            }

            const payloadPedido = {
                clienteNombre: cliente.nombre,
                clienteApellido: cliente.apellido,
                telefono: cliente.telefono,
                direccion: cliente.direccion,
                metodoPago: metodoPago,
                items: carrito.map(item => ({
                    productoId: item.id,
                    cantidad: item.cantidad
                }))
            };

            procesandoPedido = true;

            if (btnConfirmarPedido) {
                btnConfirmarPedido.disabled = true;
                btnConfirmarPedido.textContent =
                    metodoPago === "ONLINE"
                        ? "Conectando con pasarela..."
                        : "Procesando pedido...";
            }

            const datos = await enviarPedido(payloadPedido, csrfToken);

            if (metodoPago === "ONLINE") {
                try {
                    await iniciarPago(datos, csrfToken);
                } catch (errorPago) {
                    throw new Error(
                        `El pedido #${datos.id} fue registrado, pero no se pudo iniciar el pago: ${errorPago.message} Consulta su estado antes de volver a realizar la compra.`
                    );
                }

                return;
            }

            mostrarPedidoConfirmado(datos, `${cliente.nombre} ${cliente.apellido}`);

        } catch (error) {
            console.error("Error al procesar el pedido:", error);

            mostrarToast(
                error.message ||
                "Ocurrió un error al procesar tu pedido."
            );

        } finally {
            procesandoPedido = false;

            if (btnConfirmarPedido) {
                btnConfirmarPedido.disabled = false;
            }

            actualizarBotonPago();
        }
    });

    // =========================================================
    // 13. INICIALIZACIÓN AL CARGAR LA PÁGINA
    // =========================================================

    configurarLimitesCampos();
    renderCarrito();
    filtrarMenu();
    actualizarBotonPago();
});