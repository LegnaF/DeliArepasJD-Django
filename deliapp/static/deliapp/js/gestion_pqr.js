
"use strict";

// =====================================================
// CONFIGURACIÓN GENERAL
// =====================================================

const RESPUESTA_MINIMA = 10;
const RESPUESTA_MAXIMA = 200;


// =====================================================
// OBTENER TOKEN CSRF
// =====================================================

function obtenerCSRF() {

    const campo = document.querySelector(
        'input[name="csrfmiddlewaretoken"]'
    );

    if (campo && campo.value) {
        return campo.value;
    }

    const cookies = document.cookie.split(";");

    for (let cookie of cookies) {

        cookie = cookie.trim();

        if (cookie.startsWith("csrftoken=")) {

            return decodeURIComponent(
                cookie.substring("csrftoken=".length)
            );
        }
    }

    return "";
}


// =====================================================
// MOSTRAR NOTIFICACIONES
// =====================================================

function mostrarNotificacion(
    mensaje,
    tipo = "success"
) {

    const elemento = document.getElementById(
        "pqr-notification"
    );

    if (!elemento) return;

    elemento.textContent = mensaje;

    elemento.className =
        "pqr-notification pqr-notification-" + tipo;

    elemento.hidden = false;

    elemento.scrollIntoView({
        behavior: "smooth",
        block: "nearest"
    });
}


// =====================================================
// ACTUALIZAR LISTADO
// =====================================================

function actualizarLista() {

    const boton = document.getElementById(
        "btn-refresh-pqr"
    );

    if (boton) {

        boton.disabled = true;

        boton.classList.add("is-loading");

        boton.textContent = "Actualizando...";
    }

    window.location.reload();
}


// =====================================================
// CONTADOR DE CARACTERES
// =====================================================

function actualizarContador(textarea) {

    if (!textarea) return;

    const id = textarea.id.replace(
        "respuesta-",
        ""
    );

    const contador = document.getElementById(
        "contador-" + id
    );

    if (!contador) return;

    const cantidad = textarea.value.length;

    contador.textContent =
        cantidad + " / " + RESPUESTA_MAXIMA;

    contador.classList.toggle(
        "pqr-counter-warning",
        cantidad >= 180 &&
        cantidad <= RESPUESTA_MAXIMA
    );

    contador.classList.toggle(
        "pqr-counter-error",
        cantidad > RESPUESTA_MAXIMA ||
        (
            cantidad > 0 &&
            cantidad < RESPUESTA_MINIMA
        )
    );
}


// =====================================================
// ENVIAR RESPUESTA PQR
// =====================================================

async function enviarRespuesta(event, formulario) {

    event.preventDefault();

    const textarea = formulario.querySelector(
        "textarea[name='respuesta']"
    );

    const boton = formulario.querySelector(
        ".pqr-submit-btn"
    );

    if (!textarea || !boton) {

        mostrarNotificacion(
            "No se encontró el campo o el botón de respuesta.",
            "error"
        );

        return;
    }

    const textoBoton = boton.querySelector("span");

    const respuesta = textarea.value.trim();

    const url = formulario.dataset.url;

    const textoOriginal = textoBoton
        ? textoBoton.textContent.trim()
        : "Enviar respuesta";

    // Comprobar URL.
    if (!url) {

        mostrarNotificacion(
            "No se encontró la dirección para enviar la respuesta.",
            "error"
        );

        return;
    }

    // Comprobar campo vacío.
    if (!respuesta) {

        mostrarNotificacion(
            "Debes escribir una respuesta antes de enviarla.",
            "error"
        );

        textarea.focus();

        return;
    }

    // Comprobar mínimo.
    if (respuesta.length < RESPUESTA_MINIMA) {

        mostrarNotificacion(
            "La respuesta debe tener mínimo 10 caracteres.",
            "error"
        );

        textarea.focus();

        return;
    }

    // Comprobar máximo.
    if (respuesta.length > RESPUESTA_MAXIMA) {

        mostrarNotificacion(
            "La respuesta no puede superar los 200 caracteres.",
            "error"
        );

        textarea.focus();

        return;
    }

    // Comprobar CSRF.
    const csrfToken = obtenerCSRF();

    if (!csrfToken) {

        mostrarNotificacion(
            "No se encontró el token de seguridad. Recarga la página.",
            "error"
        );

        return;
    }

    // Evitar envíos repetidos.
    boton.disabled = true;
    textarea.disabled = true;

    if (textoBoton) {
        textoBoton.textContent = "Guardando respuesta...";
    }

    try {

        const response = await fetch(url, {

            method: "POST",

            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken,
                "X-Requested-With": "XMLHttpRequest"
            },

            body: JSON.stringify({
                respuesta: respuesta
            })

        });

        const contentType =
            response.headers.get("content-type") || "";

        if (!contentType.includes("application/json")) {

            throw new Error(
                "El servidor no devolvió JSON. "
                + "Comprueba que tu sesión siga activa "
                + "y que tengas permisos."
            );
        }

        const data = await response.json();

        if (!response.ok || data.status !== "success") {

            throw new Error(
                data.error ||
                data.message ||
                "No fue posible registrar la respuesta."
            );
        }

        mostrarNotificacion(
            data.message ||
            "Respuesta registrada correctamente.",
            data.correo_enviado === false
                ? "warning"
                : "success"
        );

        // Recargar para mostrar la respuesta y estadísticas actualizadas.
        window.setTimeout(() => {

            window.location.reload();

        }, 1200);

    } catch (error) {

        mostrarNotificacion(
            error.message ||
            "Ocurrió un error al enviar la respuesta.",
            "error"
        );

        boton.disabled = false;
        textarea.disabled = false;

        if (textoBoton) {
            textoBoton.textContent = textoOriginal;
        }
    }
}


// =====================================================
// ELIMINAR SOLICITUD PQR
// =====================================================

async function eliminarPqr(id) {

    const confirmar = window.confirm(
        "¿Estás seguro de eliminar esta solicitud? "
        + "Esta acción no se puede deshacer."
    );

    if (!confirmar) return;

    const tarjeta = document.getElementById(
        "pqr-card-" + id
    );

    const botonEliminar = tarjeta
        ? tarjeta.querySelector(".pqr-delete-btn")
        : null;

    const url = botonEliminar
        ? botonEliminar.dataset.url
        : "";

    if (!url) {

        mostrarNotificacion(
            "No se encontró la dirección para eliminar la solicitud.",
            "error"
        );

        return;
    }

    const csrfToken = obtenerCSRF();

    if (!csrfToken) {

        mostrarNotificacion(
            "No se encontró el token de seguridad. Recarga la página.",
            "error"
        );

        return;
    }

    if (botonEliminar) {
        botonEliminar.disabled = true;
    }

    try {

        const response = await fetch(url, {

            method: "DELETE",

            headers: {
                "X-CSRFToken": csrfToken,
                "X-Requested-With": "XMLHttpRequest"
            }

        });

        const contentType =
            response.headers.get("content-type") || "";

        if (!contentType.includes("application/json")) {

            throw new Error(
                "El servidor no devolvió una respuesta válida."
            );
        }

        const data = await response.json();

        if (!response.ok || data.status !== "success") {

            throw new Error(
                data.error ||
                data.message ||
                "No fue posible eliminar la solicitud."
            );
        }

        if (tarjeta) {
            tarjeta.remove();
        }

        mostrarNotificacion(
            data.message ||
            "Solicitud eliminada correctamente.",
            "success"
        );

        window.setTimeout(() => {

            window.location.reload();

        }, 900);

    } catch (error) {

        mostrarNotificacion(
            error.message ||
            "Error al eliminar la solicitud.",
            "error"
        );

        if (botonEliminar) {
            botonEliminar.disabled = false;
        }
    }
}


// =====================================================
// INICIALIZAR CONTADORES
// =====================================================

document.addEventListener(
    "DOMContentLoaded",
    () => {

        document.querySelectorAll(
            ".pqr-answer-input"
        ).forEach(textarea => {

            actualizarContador(textarea);

            textarea.addEventListener(
                "input",
                () => actualizarContador(textarea)
            );
        });

    }
);
