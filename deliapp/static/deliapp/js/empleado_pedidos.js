(() => {
    "use strict";

    const layout = document.getElementById("empleado-layout");
    const btnTheme = document.getElementById("btn-theme-toggle");
    const themeIcon = document.getElementById("theme-icon");
    const themeText = document.getElementById("theme-text");

    const iconSol = `
        <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="12" cy="12" r="4"/>
            <path d="M12 2v2M12 20v2M4.93 4.93l1.42 1.42
            M17.65 17.65l1.42 1.42M2 12h2M20 12h2
            M4.93 19.07l1.42-1.42M17.65 6.35l1.42-1.42"/>
        </svg>`;

    const iconLuna = `
        <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M20 15.2A8.5 8.5 0 0 1 8.8 4
            8.5 8.5 0 1 0 20 15.2Z"/>
        </svg>`;

    function aplicarTema(oscuro) {
        layout.classList.toggle("tema-oscuro", oscuro);
        layout.classList.toggle("tema-claro", !oscuro);
        document.body.classList.toggle("empleado-dark-body", oscuro);

        themeIcon.innerHTML = oscuro ? iconSol : iconLuna;
        themeText.textContent = oscuro ? "Modo día" : "Modo noche";
    }

    let temaGuardado = "light";
    try {
        temaGuardado = localStorage.getItem("admin-theme") || "light";
    } catch (error) {
        console.warn("No se pudo recuperar el tema guardado.");
    }

    aplicarTema(temaGuardado === "dark");

    btnTheme?.addEventListener("click", () => {
        const oscuro = !layout.classList.contains("tema-oscuro");
        aplicarTema(oscuro);

        try {
            localStorage.setItem("admin-theme", oscuro ? "dark" : "light");
        } catch (error) {
            console.warn("No se pudo guardar el tema.");
        }
    });

    /* Volver arriba */
    const btnArriba = document.getElementById("btn-volver-arriba");

    function controlarBotonArriba() {
        btnArriba?.classList.toggle("volver-arriba-visible", window.scrollY > 350);
    }

    window.addEventListener("scroll", controlarBotonArriba, { passive: true });
    controlarBotonArriba();

    btnArriba?.addEventListener("click", () => {
        window.scrollTo({ top: 0, behavior: "smooth" });
    });

    /* Estados */
    const ETIQUETAS_ESTADO = {
        PENDIENTE: "Pendiente",
        EN_PREPARACION: "En preparación",
        ENTREGADO: "Entregado",
        CANCELADO: "Cancelado"
    };

    const CLASES_CSS_ESTADO = {
        PENDIENTE: "pendiente",
        EN_PREPARACION: "preparacion",
        ENTREGADO: "completado",
        CANCELADO: "cancelado"
    };

    const tarjetas = () => [...document.querySelectorAll(".pedido-card")];

    /* Estadísticas: cuentan todos los pedidos, aunque haya filtros activos */
    function recalcularEstadisticas() {
        const lista = tarjetas();
        const conteo = {
            PENDIENTE: 0,
            EN_PREPARACION: 0,
            ENTREGADO: 0,
            CANCELADO: 0
        };

        lista.forEach(tarjeta => {
            const estado = tarjeta.dataset.estado;
            if (Object.prototype.hasOwnProperty.call(conteo, estado)) {
                conteo[estado]++;
            }
        });

        document.getElementById("stat-total").textContent = lista.length;
        document.getElementById("stat-pendientes").textContent = conteo.PENDIENTE;
        document.getElementById("stat-preparacion").textContent = conteo.EN_PREPARACION;
        document.getElementById("stat-completados").textContent = conteo.ENTREGADO;
        document.getElementById("stat-cancelados").textContent = conteo.CANCELADO;
    }

    /* Subtotales */
    function calcularSubtotales() {
        document.querySelectorAll(".item-row").forEach(fila => {
            const cantidad = Number(fila.dataset.cantidad || 0);
            const precio = Number(fila.dataset.precio || 0);
            const subtotal = cantidad * precio;
            const elemento = fila.querySelector(".item-subtotal");

            if (elemento) {
                elemento.textContent = subtotal.toLocaleString("es-CO", {
                    style: "currency",
                    currency: "COP",
                    maximumFractionDigits: 0
                });
            }
        });
    }

    /* Búsqueda y filtros */
    const campoBusqueda = document.getElementById("buscar-pedido");
    const filtroEstado = document.getElementById("filtrar-estado");
    const sinResultados = document.getElementById("sin-resultados");
    const contadorVisibles = document.getElementById("pedidos-visibles");

    function aplicarFiltros() {
        const texto = (campoBusqueda?.value || "").trim().toLocaleLowerCase("es");
        const estadoSeleccionado = filtroEstado?.value || "TODOS";
        let visibles = 0;

        tarjetas().forEach(tarjeta => {
            const contenido = [
                tarjeta.dataset.pedidoId,
                tarjeta.dataset.cliente,
                tarjeta.dataset.telefono,
                tarjeta.dataset.productos,
                tarjeta.textContent
            ].join(" ").toLocaleLowerCase("es");

            const coincideTexto = !texto || contenido.includes(texto);
            const coincideEstado =
                estadoSeleccionado === "TODOS" ||
                tarjeta.dataset.estado === estadoSeleccionado;

            const mostrar = coincideTexto && coincideEstado;
            tarjeta.hidden = !mostrar;

            if (mostrar) visibles++;
        });

        if (sinResultados) sinResultados.hidden = visibles !== 0;
        if (contadorVisibles) contadorVisibles.textContent = visibles;
    }

    campoBusqueda?.addEventListener("input", aplicarFiltros);
    filtroEstado?.addEventListener("change", aplicarFiltros);

    document.getElementById("limpiar-filtros")?.addEventListener("click", () => {
        if (campoBusqueda) campoBusqueda.value = "";
        if (filtroEstado) filtroEstado.value = "TODOS";
        aplicarFiltros();
    });

    /* Actualizar la lista */
    document.getElementById("btn-actualizar")?.addEventListener("click", () => {
        const boton = document.getElementById("btn-actualizar");
        boton.classList.add("actualizando");
        boton.disabled = true;
        window.location.reload();
    });

    /* Cambio de estado */
    window.cambiarEstadoPedido = async function(pedidoId, selectElement) {
        const nuevoEstado = selectElement.value;
        const estadoAnterior = selectElement.dataset.estadoAnterior;
        const tarjeta = selectElement.closest(".pedido-card");
        const badge = document.getElementById(`badge-${pedidoId}`);
        const mensaje = document.getElementById(`mensaje-${pedidoId}`);
        const csrfToken = document.querySelector("[name=csrfmiddlewaretoken]")?.value;

        if (!csrfToken || !badge || !tarjeta) {
            alert("No se pudo preparar la actualización del pedido.");
            selectElement.value = estadoAnterior;
            return;
        }

        if (nuevoEstado === estadoAnterior) return;

        selectElement.disabled = true;
        tarjeta.classList.add("pedido-actualizando");

        if (mensaje) {
            mensaje.textContent = "Actualizando estado del pedido...";
            mensaje.className = "pedido-mensaje mensaje-cargando";
        }

        try {
            const respuesta = await fetch(`/api/empleado/pedidos/${pedidoId}/`, {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                    "X-Requested-With": "XMLHttpRequest"
                },
                body: JSON.stringify({ estado: nuevoEstado })
            });

            const resultado = await respuesta.json().catch(() => ({}));

            if (!respuesta.ok || resultado.ok === false) {
                throw new Error(
                    resultado.error ||
                    resultado.mensaje ||
                    "No fue posible actualizar el estado."
                );
            }

            selectElement.dataset.estadoAnterior = nuevoEstado;
            tarjeta.dataset.estado = nuevoEstado;

            badge.className = `badge-estado estado-${CLASES_CSS_ESTADO[nuevoEstado]}`;
            badge.querySelector(".estado-texto").textContent =
                resultado.estado_display || ETIQUETAS_ESTADO[nuevoEstado];

            recalcularEstadisticas();
            aplicarFiltros();

            if (mensaje) {
                mensaje.textContent = "El estado se actualizó correctamente.";
                mensaje.className = "pedido-mensaje mensaje-exito";
            }

        } catch (error) {
            selectElement.value = estadoAnterior;

            if (mensaje) {
                mensaje.textContent = error.message || "No se pudo actualizar el pedido.";
                mensaje.className = "pedido-mensaje mensaje-error";
            }

            console.error("Error al actualizar el pedido:", error);
        } finally {
            selectElement.disabled = false;
            tarjeta.classList.remove("pedido-actualizando");
        }
    };

    calcularSubtotales();
    recalcularEstadisticas();
    aplicarFiltros();
})();