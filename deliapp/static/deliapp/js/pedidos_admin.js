/**
 * ============================================================================
 * DELI AREPAS JD - GESTIÓN ADMINISTRATIVA DE PEDIDOS
 * ============================================================================
 * Controla las interacciones del panel administrativo de pedidos:
 * - Apertura, cierre y accesibilidad del modal de edición de pedidos.
 * - Carga asíncrona del detalle de un pedido y catálogo disponible (GET).
 * - Edición dinámica de líneas de producto (agregar, quitar, cantidades,
 *   precios, descuentos) y recálculo automático de subtotales y total.
 * - Validación integral y guardado mediante petición POST con token CSRF.
 * - Filtrado instantáneo en cliente y sincronización por parámetros URL.
 */
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    // ========================================================================
    // 1. CONFIGURACIÓN GLOBAL Y REFERENCIAS AL DOM
    // ========================================================================

    /** Configuración inyectada desde la plantilla Django (`editUrlTemplate`, `csrfToken`) */
    const config = window.ORDERS_ADMIN_CONFIG || {};

    // Controles del modal de edición
    const modal = document.getElementById("orderModal");
    const closeModalButton = document.getElementById("closeOrderModal");
    const cancelModalButton = document.getElementById("cancelOrderEdit");
    const saveButton = document.getElementById("saveOrderChanges");
    const addProductButton = document.getElementById("addOrderProduct");

    // Campos y contenedores internos del modal
    const productEditor = document.getElementById("orderProductEditor");
    const modalOrderNumber = document.getElementById("modalOrderNumber");
    const modalCustomerName = document.getElementById("modalCustomerName");
    const modalOrderStatus = document.getElementById("modalOrderStatus");
    const modalOrderTotal = document.getElementById("modalOrderTotal");
    const modalFeedback = document.getElementById("modalFeedback");
    const toast = document.getElementById("ordersToast");

    // Controles de búsqueda y filtrado de la tabla principal
    const searchInput = document.getElementById("ordersSearch");
    const clearSearch = document.getElementById("clearSearch");
    const statusFilter = document.getElementById("ordersStatusFilter");
    const filterForm = document.getElementById("ordersFilterForm");
    const tableBody = document.getElementById("ordersTableBody");

    /** @type {string|number|null} ID del pedido abierto actualmente en el modal */
    let currentOrderId = null;

    /** @type {Array<Object>} Catálogo de productos activos devuelto por el backend */
    let availableProducts = [];

    /** @type {number|null} Identificador del temporizador activo del toast */
    let toastTimeout = null;

    // ========================================================================
    // 2. UTILIDADES DE FORMATO, SEGURIDAD Y NOTIFICACIONES
    // ========================================================================

    /**
     * Formatea un valor numérico como moneda colombiana (COP) sin decimales.
     * @param {number|string} value - Monto numérico a formatear.
     * @returns {string} Cadena formateada (ej. "$ 24.000").
     */
    const money = (value) => {
        return new Intl.NumberFormat("es-CO", {
            style: "currency",
            currency: "COP",
            maximumFractionDigits: 0
        }).format(Number(value) || 0);
    };

    /**
     * Escapa caracteres especiales de HTML (`&`, `<`, `>`, `"`, `'`) para
     * prevenir inyección de código (XSS) al construir plantillas con `innerHTML`.
     * @param {*} value - Cadena a sanear.
     * @returns {string} Texto seguro para insertar en HTML.
     */
    const escapeHTML = (value) => {
        return String(value ?? "").replace(/[&<>"']/g, (character) => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;"
        })[character]);
    };

    /**
     * Muestra una notificación flotante temporal durante 3.4 segundos.
     * @param {string} message - Texto informativo o de error a mostrar.
     */
    function showToast(message) {
        toast.textContent = message;
        toast.classList.add("is-visible");

        clearTimeout(toastTimeout);

        toastTimeout = setTimeout(() => {
            toast.classList.remove("is-visible");
        }, 3400);
    }

    // ========================================================================
    // 3. COMUNICACIÓN HTTP CON EL BACKEND DE DJANGO
    // ========================================================================

    /**
     * Construye la URL de edición reemplazando el marcador `/0/editar/` de la
     * plantilla de configuración por el identificador real del pedido.
     * @param {number|string} orderId - ID del pedido a consultar o modificar.
     * @returns {string} Ruta relativa completa hacia el endpoint de edición.
     * @throws {Error} Si `config.editUrlTemplate` no fue definido en la vista.
     */
    function getEditUrl(orderId) {
        if (!config.editUrlTemplate) {
            throw new Error("No está configurada la URL de edición.");
        }

        return config.editUrlTemplate.replace(/\/0\/editar\/?$/, `/${orderId}/editar/`);
    }

    /**
     * Realiza peticiones AJAX (`GET` o `POST`) al endpoint de edición de pedidos,
     * adjuntando cabeceras de Django (`X-Requested-With` y `X-CSRFToken`).
     * @async
     * @param {number|string} orderId - ID del pedido objetivo.
     * @param {"GET"|"POST"} [method="GET"] - Método HTTP de la petición.
     * @param {Object|null} [data=null] - Cuerpo JSON a enviar en peticiones POST.
     * @returns {Promise<Object>} Respuesta JSON deserializada del servidor.
     * @throws {Error} Si la respuesta no es JSON válido o el estado HTTP indica error.
     */
    async function requestOrder(orderId, method = "GET", data = null) {
        const options = {
            method,
            headers: {
                "X-Requested-With": "XMLHttpRequest"
            }
        };

        if (method === "POST") {
            options.headers["Content-Type"] = "application/json";
            options.headers["X-CSRFToken"] = config.csrfToken;
            options.body = JSON.stringify(data);
        }

        const response = await fetch(getEditUrl(orderId), options);

        let result;

        try {
            result = await response.json();
        } catch {
            throw new Error("El servidor devolvió una respuesta no válida.");
        }

        if (!response.ok) {
            throw new Error(result.error || "No se pudo completar la operación.");
        }

        return result;
    }

    // ========================================================================
    // 4. CONTROL DE APERTURA Y CIERRE DEL MODAL
    // ========================================================================

    /**
     * Abre el modal de edición, actualiza atributos ARIA, bloquea el scroll del
     * documento y mueve el foco al botón de cierre para accesibilidad.
     */
    function openModal() {
        modal.classList.add("is-open");
        modal.setAttribute("aria-hidden", "false");
        document.body.classList.add("order-modal-open");

        setTimeout(() => closeModalButton.focus(), 100);
    }

    /**
     * Cierra el modal de edición, restaura el scroll y limpia `currentOrderId`.
     */
    function closeModal() {
        modal.classList.remove("is-open");
        modal.setAttribute("aria-hidden", "true");
        document.body.classList.remove("order-modal-open");

        currentOrderId = null;
    }

    // ========================================================================
    // 5. EDITOR DINÁMICO DE PRODUCTOS Y CÁLCULO DE TOTALES
    // ========================================================================

    /**
     * Recorre todas las filas `.order-product-row` del editor, calcula el
     * subtotal de cada línea aplicando su descuento porcentual y actualiza
     * el total general del pedido en `modalOrderTotal`.
     */
    function updateTotal() {
        let total = 0;

        productEditor.querySelectorAll(".order-product-row").forEach((row) => {
            const quantity = Number(row.querySelector(".product-quantity").value) || 0;
            const price = Number(row.querySelector(".product-price").value) || 0;
            const discount = Number(row.querySelector(".product-discount").value) || 0;

            const finalPrice = price * (1 - discount / 100);
            const subtotal = quantity * finalPrice;

            total += subtotal;

            row.querySelector(".product-subtotal").textContent = money(subtotal);
        });

        modalOrderTotal.textContent = money(total);
    }

    /**
     * Crea e inserta una fila editable de producto dentro de `productEditor`.
     * Precarga valores si se edita un detalle existente, autocompleta precio y
     * descuento al cambiar de producto y enlaza eventos de cálculo y eliminación.
     * @param {Object} [detail={}] - Datos iniciales (`producto_id`, `nombre`, `cantidad`, `precio`, `descuento`).
     */
    function renderProductRow(detail = {}) {
        const row = document.createElement("div");
        row.className = "order-product-row";

        const selectedId = String(detail.producto_id ?? "");
        const selectedProduct = availableProducts.find(
            product => String(product.id) === selectedId
        );

        let options = '<option value="">Seleccionar producto</option>';

        availableProducts.forEach((product) => {
            const selected = String(product.id) === selectedId ? "selected" : "";

            options += `
                <option value="${product.id}" ${selected}>
                    ${escapeHTML(product.nombre)} — Stock: ${product.stock}
                </option>
            `;
        });

        // Conserva productos históricos o inactivos que ya no figuren en el catálogo activo
        if (!selectedProduct && selectedId) {
            options += `
                <option value="${escapeHTML(selectedId)}" selected>
                    ${escapeHTML(detail.nombre || "Producto no disponible")}
                </option>
            `;
        }

        row.innerHTML = `
            <div class="order-product-field">
                <label>Producto</label>
                <select class="product-select">${options}</select>
            </div>

            <div class="order-product-field">
                <label>Cantidad</label>
                <input class="product-quantity" type="number"
                       min="1" step="1" value="${Number(detail.cantidad) || 1}">
            </div>

            <div class="order-product-field">
                <label>Precio base</label>
                <input class="product-price" type="number"
                       min="0" step="0.01"
                       value="${Number(detail.precio) || 0}">
            </div>

            <div class="order-product-field">
                <label>Descuento %</label>
                <input class="product-discount" type="number"
                       min="0" max="100" step="1"
                       value="${Number(detail.descuento) || 0}">
            </div>

            <div class="order-product-field">
                <label>Subtotal</label>
                <input class="product-subtotal" type="text"
                       readonly value="$0">
            </div>

            <button type="button" class="remove-product-button"
                    title="Eliminar producto" aria-label="Eliminar producto">×</button>
        `;

        const select = row.querySelector(".product-select");
        const priceInput = row.querySelector(".product-price");
        const discountInput = row.querySelector(".product-discount");

        // Autocompleta precio base y descuento al elegir un producto del desplegable
        select.addEventListener("change", () => {
            const product = availableProducts.find(
                item => String(item.id) === select.value
            );

            if (product) {
                priceInput.value = product.precio;
                discountInput.value = product.descuento;
            }

            updateTotal();
        });

        // Recalcula el total en tiempo real al modificar cantidad, precio o descuento
        row.querySelectorAll("input").forEach((input) => {
            input.addEventListener("input", updateTotal);
        });

        // Elimina la fila y muestra mensaje vacío si no quedan más productos
        row.querySelector(".remove-product-button").addEventListener("click", () => {
            row.remove();

            if (!productEditor.querySelector(".order-product-row")) {
                productEditor.innerHTML = `
                    <div class="editor-empty">
                        No hay productos. Utiliza el botón para agregar uno.
                    </div>
                `;
            }

            updateTotal();
        });

        const emptyMessage = productEditor.querySelector(".editor-empty");

        if (emptyMessage) {
            emptyMessage.remove();
        }

        productEditor.appendChild(row);
        updateTotal();
    }

    // ========================================================================
    // 6. CARGA Y GUARDADO DE PEDIDOS (CRUD EN MODAL)
    // ========================================================================

    /**
     * Abre el modal en estado de carga, consulta los datos del pedido al servidor
     * y renderiza la información del cliente, estado y líneas de producto.
     * @async
     * @param {number|string} orderId - ID del pedido a editar.
     */
    async function loadOrder(orderId) {
        currentOrderId = orderId;

        modalFeedback.textContent = "Cargando información...";
        productEditor.innerHTML = `
            <div class="editor-empty">Cargando productos del pedido...</div>
        `;

        modalOrderNumber.textContent = `#${orderId}`;
        modalCustomerName.textContent = "Cargando...";
        openModal();

        try {
            const data = await requestOrder(orderId);

            availableProducts = data.productos || [];

            modalOrderNumber.textContent = `#${data.id}`;
            modalCustomerName.textContent = data.cliente.nombre;
            modalOrderStatus.value = data.estado;

            productEditor.innerHTML = "";

            (data.detalles || []).forEach((detail) => {
                renderProductRow(detail);
            });

            if (!data.detalles || data.detalles.length === 0) {
                productEditor.innerHTML = `
                    <div class="editor-empty">
                        Este pedido todavía no tiene productos.
                    </div>
                `;
            }

            modalFeedback.textContent = "";
            updateTotal();

        } catch (error) {
            modalFeedback.textContent = error.message;
            showToast(error.message);
        }
    }

    /**
     * Valida todas las filas del editor (productos seleccionados, cantidades enteras > 0,
     * precios válidos, descuentos 0–100% y ausencia de duplicados) y envía los cambios
     * mediante POST. Recarga la página tras guardar exitosamente.
     * @async
     */
    async function saveOrder() {
        if (!currentOrderId) return;

        const rows = [...productEditor.querySelectorAll(".order-product-row")];

        if (!rows.length) {
            showToast("Agrega al menos un producto.");
            return;
        }

        const products = [];

        for (const row of rows) {
            const productoId = row.querySelector(".product-select").value;
            const cantidad = Number(row.querySelector(".product-quantity").value);
            const precio = Number(row.querySelector(".product-price").value);
            const descuento = Number(row.querySelector(".product-discount").value);

            if (!productoId || !Number.isInteger(Number(productoId))) {
                showToast("Selecciona todos los productos.");
                return;
            }

            if (!Number.isInteger(cantidad) || cantidad <= 0) {
                showToast("Las cantidades deben ser números enteros mayores que cero.");
                return;
            }

            if (!Number.isFinite(precio) || precio < 0) {
                showToast("Revisa los precios ingresados.");
                return;
            }

            if (!Number.isFinite(descuento) || descuento < 0 || descuento > 100) {
                showToast("El descuento debe estar entre 0 y 100.");
                return;
            }

            products.push({
                producto_id: Number(productoId),
                cantidad,
                precio,
                descuento
            });
        }

        // Impide registrar el mismo producto en dos filas distintas
        const ids = products.map(product => product.producto_id);

        if (new Set(ids).size !== ids.length) {
            showToast("No repitas el mismo producto en varias filas.");
            return;
        }

        saveButton.disabled = true;
        saveButton.textContent = "Guardando...";
        modalFeedback.textContent = "Aplicando cambios...";

        try {
            const result = await requestOrder(currentOrderId, "POST", {
                productos: products,
                estado: modalOrderStatus.value
            });

            showToast(result.mensaje || "Pedido actualizado correctamente.");

            closeModal();

            // Refrescar la información para reflejar los cambios del servidor
            window.location.reload();

        } catch (error) {
            modalFeedback.textContent = error.message;
            showToast(error.message);

        } finally {
            saveButton.disabled = false;
            saveButton.textContent = "Guardar cambios";
        }
    }

    // ========================================================================
    // 7. EVENTOS DEL MODAL Y FILTRADO DE LA TABLA PRINCIPAL
    // ========================================================================

    // Enlaza los botones "Editar" de cada fila de pedido
    document.querySelectorAll(".edit-order-button").forEach((button) => {
        button.addEventListener("click", () => {
            loadOrder(button.dataset.orderId);
        });
    });

    // Añade una nueva fila vacía de producto en el editor
    addProductButton.addEventListener("click", () => {
        if (!availableProducts.length) {
            showToast("No hay productos disponibles para agregar.");
            return;
        }

        renderProductRow();
    });

    // Cierre del modal por botones, clic en el fondo oscuro o tecla Escape
    closeModalButton.addEventListener("click", closeModal);
    cancelModalButton.addEventListener("click", closeModal);

    modal.addEventListener("click", (event) => {
        if (event.target === modal) {
            closeModal();
        }
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && modal.classList.contains("is-open")) {
            closeModal();
        }
    });

    saveButton.addEventListener("click", saveOrder);

    /**
     * Filtra visualmente las filas `.order-row` de la tabla según el texto
     * buscado (`searchInput`) y el estado seleccionado (`statusFilter`).
     */
    function filterOrders() {
        const query = searchInput.value.trim().toLocaleLowerCase("es");
        const selectedStatus = statusFilter.value.toLowerCase();

        document.querySelectorAll(".order-row").forEach((row) => {
            const text = row.textContent.toLocaleLowerCase("es");
            const status = row.querySelector(".status-badge")
                ?.className.toLowerCase() || "";

            const matchesText = text.includes(query);

            const matchesStatus = !selectedStatus ||
                status.includes(selectedStatus.toLowerCase().replace("_", "_"));

            row.style.display = matchesText && matchesStatus ? "" : "none";
        });
    }

    searchInput.addEventListener("input", filterOrders);
    statusFilter.addEventListener("change", filterOrders);

    clearSearch.addEventListener("click", () => {
        searchInput.value = "";
        filterOrders();
        searchInput.focus();
    });

    // Al enviar el formulario de filtro, actualiza los query params de la URL
    filterForm.addEventListener("submit", (event) => {
        event.preventDefault();

        const params = new URLSearchParams();

        if (searchInput.value.trim()) {
            params.set("buscar", searchInput.value.trim());
        }

        if (statusFilter.value) {
            params.set("estado", statusFilter.value);
        }

        const query = params.toString();

        window.location.href = query
            ? `${window.location.pathname}?${query}`
            : window.location.pathname;
    });

    // Ejecutar filtrado inicial al cargar la vista
    filterOrders();
});