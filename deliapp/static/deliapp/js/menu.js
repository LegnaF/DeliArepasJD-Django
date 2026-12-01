
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    // =========================================================
    // 1. CONFIGURACIÓN GENERAL
    // =========================================================

    const pageConfig = document.body?.dataset || {};

    const STORAGE_KEY = "deliarepas_carrito_django";

    const FALLBACK_IMG =
        pageConfig.fallbackImg || "/static/deliapp/img/arepa3.jpg";

    const URL_PEDIDOS =
        pageConfig.urlPedidos || "/api/pedidos/";

    const URL_INICIAR_PAGO =
        pageConfig.urlIniciarPago || "/api/pagos/iniciar/";

    const URL_RETORNO_PAGO =
        pageConfig.urlRetornoPago || "/pagos/retorno/";

    const URL_CONSULTAR_PEDIDO =
        pageConfig.urlConsultarPedido || "/consultar-pedido/";

    const dineroCOP = new Intl.NumberFormat("es-CO", {
        style: "currency",
        currency: "COP",
        maximumFractionDigits: 0
    });

    // =========================================================
    // 2. ELEMENTOS DEL DOM
    // =========================================================

    const cards = [
        ...document.querySelectorAll(".menu-card")
    ];

    const searchInput = document.getElementById("searchInput");
    const btnClearSearch = document.getElementById("btnClearSearch");

    const catButtons = [
        ...document.querySelectorAll(".cat-chip")
    ];

    const menuSinResultados =
        document.getElementById("menuSinResultados");

    const btnResetFiltros =
        document.getElementById("btnResetFiltros");

    const toastEl = document.getElementById("menuToast");
    const toastText = document.getElementById("menuToastText");

    const btnAbrirCarrito =
        document.getElementById("btnAbrirCarrito");

    const btnCerrarCarrito =
        document.getElementById("btnCerrarCarrito");

    const cartOverlay =
        document.getElementById("cartOverlay");

    const cartBadge =
        document.getElementById("cartBadge");

    const cartDrawerTitle =
        document.getElementById("cartDrawerTitle");

    const cartEmptyView =
        document.getElementById("cartEmptyView");

    const cartActiveView =
        document.getElementById("cartActiveView");

    const cartSuccessView =
        document.getElementById("cartSuccessView");

    const cartItemsList =
        document.getElementById("cartItemsList");

    const cartSubtotal =
        document.getElementById("cartSubtotal");

    const cartSubtotalItems =
        document.getElementById("cartSubtotalItems");

    const cartTotalUnidades =
        document.getElementById("cartTotalUnidades");

    const checkoutForm =
        document.getElementById("checkoutForm");

    const btnConfirmarPedido =
        document.getElementById("btnConfirmarPedido");

    const btnVaciarCarrito =
        document.getElementById("btnVaciarCarrito");

    const radiosMetodoPago = [
        ...document.querySelectorAll('input[name="metodoPago"]')
    ];

    let categoriaActiva = "Todos";
    let toastTimer = null;
    let procesandoPedido = false;

    // =========================================================
    // 3. UTILIDADES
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
    // 4. ALMACENAMIENTO DEL CARRITO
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
                    precioUnitario: numeroSeguro(
                        item.precioUnitario
                    ),
                    imagen: escaparTexto(
                        item.imagen,
                        FALLBACK_IMG
                    ),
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
    // 5. PRECIOS Y DESCUENTOS
    // =========================================================

    function calcularPrecioFinal(precio, descuento) {
        const valor = numeroSeguro(precio);

        const porcentaje = Math.min(
            100,
            numeroSeguro(descuento)
        );

        return Math.round(
            valor * (1 - porcentaje / 100)
        );
    }

    // =========================================================
    // 6. MÉTODOS DE PAGO
    // =========================================================

    function obtenerMetodoPagoSeleccionado() {
        const seleccionado = radiosMetodoPago.find(
            radio => radio.checked
        );

        return seleccionado?.value || "EFECTIVO";
    }

    function actualizarBotonPago() {
        const metodo = obtenerMetodoPagoSeleccionado();

        document.getElementById("labelPagoEfectivo")
            ?.classList.toggle(
                "seleccionado",
                metodo === "EFECTIVO"
            );

        document.getElementById("labelPagoOnline")
            ?.classList.toggle(
                "seleccionado",
                metodo === "ONLINE"
            );

        if (btnConfirmarPedido && !procesandoPedido) {
            btnConfirmarPedido.textContent =
                metodo === "ONLINE"
                    ? "Continuar al pago en línea"
                    : "Confirmar pedido en efectivo";
        }
    }

    radiosMetodoPago.forEach(radio => {
        radio.addEventListener(
            "change",
            actualizarBotonPago
        );
    });

    // =========================================================
    // 7. AGREGAR PRODUCTOS AL CARRITO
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

        const existente = carrito.find(
            item => item.id === producto.id
        );

        if (existente) {
            if (existente.cantidad >= producto.stock) {
                mostrarToast(
                    "Ya alcanzaste el máximo disponible."
                );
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

        mostrarToast(
            `${producto.nombre} añadido al carrito.`
        );
    }

    // =========================================================
    // 8. CANTIDADES Y ELIMINACIÓN
    // =========================================================

    function cambiarCantidad(id, cambio) {
        const producto = carrito.find(
            item => item.id === id
        );

        if (!producto) return;

        const nuevaCantidad =
            producto.cantidad + cambio;

        if (nuevaCantidad <= 0) {
            eliminarProducto(id);
            return;
        }

        if (nuevaCantidad > producto.stock) {
            mostrarToast(
                "No hay más unidades disponibles."
            );
            return;
        }

        producto.cantidad = nuevaCantidad;

        guardarCarrito();
    }

    function eliminarProducto(id) {
        carrito = carrito.filter(
            item => item.id !== id
        );

        guardarCarrito();

        mostrarToast("Producto eliminado del carrito.");
    }

    // =========================================================
    // 9. MOSTRAR PRECIOS Y BOTONES EN EL MENÚ
    // =========================================================

    cards.forEach(card => {
        const precio = numeroSeguro(card.dataset.precio);
        const descuento = numeroSeguro(
            card.dataset.descuento
        );

        const precioFinal = calcularPrecioFinal(
            precio,
            descuento
        );

        card.dataset.precioFinal = String(precioFinal);

        const display = card.querySelector(
            "[data-precio-display]"
        );

        const original = card.querySelector(
            ".precio-original"
        );

        if (display) {
            display.textContent =
                dineroCOP.format(precioFinal);
        }

        if (original) {
            original.textContent =
                dineroCOP.format(precio);
        }

        const btnAgregar = card.querySelector(
            ".btn-agregar"
        );

        btnAgregar?.addEventListener("click", () => {
            agregarProducto({
                id: Number(card.dataset.id),
                nombre: escaparTexto(
                    card.dataset.nombre,
                    "Producto"
                ),
                precioUnitario: precioFinal,
                imagen: escaparTexto(
                    card.dataset.imagen,
                    FALLBACK_IMG
                ),
                stock: numeroSeguro(
                    card.dataset.stock
                )
            });
        });
    });

    // =========================================================
    // 10. RENDERIZAR EL CARRITO
    // =========================================================

    function renderCarrito() {
        const totalItems = carrito.reduce(
            (total, item) => total + item.cantidad,
            0
        );

        const subtotal = carrito.reduce(
            (total, item) =>
                total +
                item.precioUnitario * item.cantidad,
            0
        );

        if (cartBadge) {
            cartBadge.textContent = String(totalItems);
        }

        if (cartDrawerTitle) {
            cartDrawerTitle.textContent =
                `Tu Pedido (${totalItems})`;
        }

        if (cartSubtotal) {
            cartSubtotal.textContent =
                dineroCOP.format(subtotal);
        }

        if (cartSubtotalItems) {
            cartSubtotalItems.textContent =
                dineroCOP.format(subtotal);
        }

        if (cartTotalUnidades) {
            cartTotalUnidades.textContent =
                String(totalItems);
        }

        if (cartSuccessView) {
            cartSuccessView.hidden = true;
        }

        if (carrito.length === 0) {
            if (cartEmptyView) {
                cartEmptyView.hidden = false;
            }

            if (cartActiveView) {
                cartActiveView.hidden = true;
            }

            cartItemsList?.replaceChildren();

            actualizarBotonPago();

            return;
        }

        if (cartEmptyView) {
            cartEmptyView.hidden = true;
        }

        if (cartActiveView) {
            cartActiveView.hidden = false;
        }

        if (!cartItemsList) {
            actualizarBotonPago();
            return;
        }

        cartItemsList.replaceChildren();

        carrito.forEach(item => {
            const fila = document.createElement("div");
            fila.className = "cart-item";

            // Imagen del producto
            const imagen = document.createElement("img");

            imagen.className = "cart-item-img";
            imagen.src = item.imagen || FALLBACK_IMG;
            imagen.alt = item.nombre;
            imagen.loading = "lazy";

            imagen.onerror = () => {
                imagen.onerror = null;
                imagen.src = FALLBACK_IMG;
            };

            // Información del producto
            const detalles = document.createElement("div");

            detalles.className = "cart-item-details";

            const nombre = crearTexto(
                "h4",
                "",
                item.nombre
            );

            const precio = crearTexto(
                "span",
                "cart-item-price",
                dineroCOP.format(
                    item.precioUnitario * item.cantidad
                )
            );

            // Controles de cantidad
            const controles = document.createElement("div");

            controles.className = "cart-item-controls";

            const menos = crearTexto(
                "button",
                "",
                "−"
            );

            menos.type = "button";

            menos.setAttribute(
                "aria-label",
                `Disminuir cantidad de ${item.nombre}`
            );

            const cantidad = crearTexto(
                "span",
                "",
                String(item.cantidad)
            );

            const mas = crearTexto(
                "button",
                "",
                "+"
            );

            mas.type = "button";

            mas.setAttribute(
                "aria-label",
                `Aumentar cantidad de ${item.nombre}`
            );

            menos.addEventListener("click", () => {
                cambiarCantidad(item.id, -1);
            });

            mas.addEventListener("click", () => {
                cambiarCantidad(item.id, 1);
            });

            controles.append(
                menos,
                cantidad,
                mas
            );

            detalles.append(
                nombre,
                precio,
                controles
            );

            // Botón eliminar
            const eliminar = crearTexto(
                "button",
                "cart-remove-btn",
                "×"
            );

            eliminar.type = "button";
            eliminar.title = "Eliminar producto";

            eliminar.setAttribute(
                "aria-label",
                `Eliminar ${item.nombre}`
            );

            eliminar.addEventListener("click", () => {
                eliminarProducto(item.id);
            });

            fila.append(
                imagen,
                detalles,
                eliminar
            );

            cartItemsList.appendChild(fila);
        });

        actualizarBotonPago();
    }

    // =========================================================
    // 11. BÚSQUEDA Y FILTROS
    // =========================================================

    function filtrarMenu() {
        const texto = normalizarTexto(
            searchInput?.value || ""
        );

        let visibles = 0;

        cards.forEach(card => {
            const nombre = normalizarTexto(
                card.dataset.nombre
            );

            const descripcion = normalizarTexto(
                card.dataset.descripcion
            );

            const categoria = normalizarTexto(
                card.dataset.categoria || "Arepas"
            );

            const coincideCategoria =
                categoriaActiva === "Todos" ||
                categoria === normalizarTexto(
                    categoriaActiva
                );

            const coincideTexto =
                nombre.includes(texto) ||
                descripcion.includes(texto);

            const mostrar =
                coincideCategoria && coincideTexto;

            card.hidden = !mostrar;

            if (mostrar) {
                visibles++;
            }
        });

        if (btnClearSearch) {
            btnClearSearch.hidden = texto.length === 0;
        }

        if (menuSinResultados) {
            menuSinResultados.hidden = visibles > 0;
        }
    }

    searchInput?.addEventListener(
        "input",
        filtrarMenu
    );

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

                item.setAttribute(
                    "aria-pressed",
                    "false"
                );
            });

            button.classList.add("activo");

            button.setAttribute(
                "aria-pressed",
                "true"
            );

            categoriaActiva =
                button.dataset.categoria || "Todos";

            filtrarMenu();
        });
    });

    btnResetFiltros?.addEventListener(
        "click",
        () => {
            if (searchInput) {
                searchInput.value = "";
            }

            categoriaActiva = "Todos";

            catButtons.forEach(button => {
                const activo =
                    button.dataset.categoria === "Todos";

                button.classList.toggle(
                    "activo",
                    activo
                );

                button.setAttribute(
                    "aria-pressed",
                    String(activo)
                );
            });

            filtrarMenu();
        }
    );

    // =========================================================
    // 12. ABRIR Y CERRAR CARRITO
    // =========================================================

    function abrirCarrito() {
        if (!cartOverlay) return;

        renderCarrito();

        cartOverlay.hidden = false;
        cartOverlay.style.display = "flex";

        document.body.classList.add(
            "carrito-abierto"
        );

        btnCerrarCarrito?.focus();
    }

    function cerrarCarrito() {
        if (!cartOverlay) return;

        ocultarCarrito();

        btnAbrirCarrito?.focus();
    }

    btnAbrirCarrito?.addEventListener(
        "click",
        abrirCarrito
    );

    btnCerrarCarrito?.addEventListener(
        "click",
        cerrarCarrito
    );

    document.getElementById("btnExplorarMenu")
        ?.addEventListener(
            "click",
            cerrarCarrito
        );

    document.getElementById("btnContinuarComprando")
        ?.addEventListener(
            "click",
            cerrarCarrito
        );

    cartOverlay?.addEventListener(
        "click",
        event => {
            if (event.target === cartOverlay) {
                cerrarCarrito();
            }
        }
    );

    document.addEventListener(
        "keydown",
        event => {
            if (
                event.key === "Escape" &&
                cartOverlay &&
                !cartOverlay.hidden
            ) {
                cerrarCarrito();
            }
        }
    );

    // =========================================================
    // 13. VACIAR CARRITO
    // =========================================================

    btnVaciarCarrito?.addEventListener(
        "click",
        () => {
            if (carrito.length === 0) {
                return;
            }

            carrito = [];

            guardarCarrito();

            mostrarToast("Se vació tu carrito.");
        }
    );

    // =========================================================
    // 14. VALIDAR DATOS DEL CLIENTE
    // =========================================================

    function obtenerDatosCliente() {
        const nombreInput =
            document.getElementById("nombreCliente");

        const telefonoInput =
            document.getElementById("telefonoCliente");

        const direccionInput =
            document.getElementById("direccionCliente");

        if (
            !nombreInput ||
            !telefonoInput ||
            !direccionInput
        ) {
            throw new Error(
                "No se encontraron todos los campos del pedido."
            );
        }

        const nombre = nombreInput.value.trim();
        const telefono = telefonoInput.value.trim();
        const direccion = direccionInput.value.trim();

        if (!nombre || !telefono || !direccion) {
            throw new Error(
                "Completa todos los datos obligatorios."
            );
        }

        if (nombre.length < 3) {
            throw new Error(
                "El nombre debe tener al menos 3 caracteres."
            );
        }

        if (telefono.length < 7) {
            throw new Error(
                "Verifica que el número de teléfono sea correcto."
            );
        }

        if (direccion.length < 5) {
            throw new Error(
                "Escribe una dirección más completa."
            );
        }

        return {
            nombre,
            telefono,
            direccion
        };
    }

    // =========================================================
    // 15. CREAR PEDIDO EN EL SERVIDOR
    // =========================================================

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

    // =========================================================
    // 16. INICIAR PAGO CON WOMPI
    // =========================================================

    async function iniciarPago(pedido, csrfToken) {
        const respuesta = await fetch(
            URL_INICIAR_PAGO,
            {
                method: "POST",
                credentials: "same-origin",
                headers: obtenerCabeceras(csrfToken),
                body: JSON.stringify({
                    pedidoId: pedido.id
                })
            }
        );

        const datosPago = await leerRespuestaAPI(
            respuesta
        );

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
            campo => datosPago[campo] === undefined ||
                datosPago[campo] === null ||
                datosPago[campo] === ""
        );

        if (faltantes.length > 0) {
            throw new Error(
                "La información de pago está incompleta. Contacta al equipo."
            );
        }

        const telefonoLimpio = String(
            datosPago.customer_phone || ""
        )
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

            // Si el cliente cierra o cancela el widget,
            // no se vacía el carrito automáticamente.
            mostrarToast(
                "El pago no fue confirmado. Puedes consultar el estado de tu pedido."
            );

            window.location.href = URL_CONSULTAR_PEDIDO;
        });
    }

    // =========================================================
    // 17. MOSTRAR CONFIRMACIÓN DE PEDIDO EN EFECTIVO
    // =========================================================

    function mostrarPedidoConfirmado(datos, nombre) {
        limpiarCarritoGuardado();

        checkoutForm?.reset();

        if (cartBadge) {
            cartBadge.textContent = "0";
        }

        if (cartDrawerTitle) {
            cartDrawerTitle.textContent =
                "¡Pedido confirmado!";
        }

        const successClienteTitle =
            document.getElementById("successClienteTitle");

        const successPedidoId =
            document.getElementById("successPedidoId");

        const successMetodoText =
            document.getElementById("successMetodoText");

        const successTotalText =
            document.getElementById("successTotalText");

        if (successClienteTitle) {
            successClienteTitle.textContent =
                `¡Gracias por tu compra, ${nombre}!`;
        }

        if (successPedidoId) {
            successPedidoId.textContent =
                `#${datos.id}`;
        }

        if (successMetodoText) {
            successMetodoText.textContent =
                "Método seleccionado: Pago en efectivo contra entrega";
        }

        if (successTotalText) {
            successTotalText.textContent =
                `Total: ${dineroCOP.format(
                    numeroSeguro(datos.total)
                )}`;
        }

        if (cartEmptyView) {
            cartEmptyView.hidden = true;
        }

        if (cartActiveView) {
            cartActiveView.hidden = true;
        }

        if (cartSuccessView) {
            cartSuccessView.hidden = false;
        }
    }

    // =========================================================
    // 18. PROCESAR FORMULARIO DE COMPRA
    // =========================================================

    checkoutForm?.addEventListener(
        "submit",
        async event => {
            event.preventDefault();

            if (procesandoPedido) {
                return;
            }

            if (carrito.length === 0) {
                mostrarToast(
                    "Agrega productos antes de confirmar."
                );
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

                const metodoPago =
                    obtenerMetodoPagoSeleccionado();

                if (
                    metodoPago !== "EFECTIVO" &&
                    metodoPago !== "ONLINE"
                ) {
                    throw new Error(
                        "Selecciona un método de pago válido."
                    );
                }

                const payloadPedido = {
                    clienteNombre: cliente.nombre,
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

                const datos = await enviarPedido(
                    payloadPedido,
                    csrfToken
                );

                if (metodoPago === "ONLINE") {
                    try {
                        await iniciarPago(
                            datos,
                            csrfToken
                        );
                    } catch (errorPago) {
                        throw new Error(
                            `El pedido #${datos.id} fue registrado, pero no se pudo iniciar el pago: ${errorPago.message} Consulta su estado antes de volver a realizar la compra.`
                        );
                    }

                    return;
                }

                mostrarPedidoConfirmado(
                    datos,
                    cliente.nombre
                );

            } catch (error) {
                console.error(
                    "Error al procesar el pedido:",
                    error
                );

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
        }
    );

    // =========================================================
    // 19. INICIALIZACIÓN
    // =========================================================

    renderCarrito();

    filtrarMenu();

    actualizarBotonPago();

});
