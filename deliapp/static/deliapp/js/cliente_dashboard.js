/**
 * ============================================================================
 * MÓDULO DEL PANEL DE CLIENTE - CANCELACIÓN DE PEDIDOS
 * ============================================================================
 * Gestiona la cancelación de pedidos en estado PENDIENTE desde el historial
 * del cliente (`cliente_dashboard.html`), actualizando la tarjeta en vivo y
 * mostrando notificaciones flotantes sin recargar la página.
 */
document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    /** @type {string} Token CSRF extraído del formulario oculto de Django */
    const csrfToken = document.querySelector("[name=csrfmiddlewaretoken]")?.value || "";

    /** @type {HTMLElement|null} Contenedor de notificación flotante */
    const toastEl = document.getElementById("clienteToast");

    /** @type {number|null} Temporizador activo del toast */
    let toastTimer = null;

    /**
     * Muestra un mensaje temporal en pantalla durante 3.5 segundos.
     * @param {string} mensaje - Texto informativo o de error.
     * @param {boolean} [esError=false] - Aplica estilo visual de error si es true.
     */
    function mostrarToast(mensaje, esError = false) {
        if (!toastEl) {
            alert(mensaje);
            return;
        }

        toastEl.textContent = mensaje;
        toastEl.classList.toggle("is-error", esError);
        toastEl.hidden = false;

        clearTimeout(toastTimer);
        toastTimer = setTimeout(() => {
            toastEl.hidden = true;
        }, 3500);
    }

    /**
     * Envía la solicitud POST para cancelar un pedido pendiente y actualiza la UI.
     * @async
     * @param {HTMLButtonElement} boton - Botón pulsado por el cliente.
     */
    async function cancelarPedido(boton) {
        const pedidoId = boton.dataset.pedidoId;
        const url = boton.dataset.url;

        if (!url || !pedidoId) {
            mostrarToast("No se pudo identificar el pedido a cancelar.", true);
            return;
        }

        if (!confirm(`¿Estás seguro de que deseas cancelar el Pedido #${pedidoId}?`)) {
            return;
        }

        boton.disabled = true;
        boton.textContent = "Cancelando...";

        try {
            const respuesta = await fetch(url, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                    "X-Requested-With": "XMLHttpRequest",
                },
            });

            const datos = await respuesta.json();

            if (!respuesta.ok || !datos.ok) {
                throw new Error(datos.error || "No se pudo cancelar el pedido.");
            }

            // Actualiza la insignia de estado de la tarjeta al instante
            const tarjeta = boton.closest(".tarjeta-pedido-cliente");
            const badge = tarjeta?.querySelector(".badge-cliente");
            const badgeTexto = tarjeta?.querySelector(".badge-texto");

            if (badge) {
                badge.className = `badge-cliente estado-${datos.estado}`;
            }
            if (badgeTexto) {
                badgeTexto.textContent = datos.estado_display || "Cancelado";
            }

            // Remueve el botón de cancelación y notifica al cliente
            boton.remove();
            mostrarToast(datos.mensaje || `Pedido #${pedidoId} cancelado.`);
        } catch (error) {
            mostrarToast(error.message || "Error al cancelar el pedido.", true);
            boton.disabled = false;
            boton.textContent = "Cancelar pedido";
        }
    }

    // Vincula el evento de clic a cada botón "Cancelar pedido"
    document.querySelectorAll(".btn-cancelar-pedido").forEach((boton) => {
        boton.addEventListener("click", () => cancelarPedido(boton));
    });
});