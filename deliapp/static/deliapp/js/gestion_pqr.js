// =====================================================
// CSRF
// =====================================================

function obtenerCSRF() {

    const campo = document.querySelector(
        'input[name="csrfmiddlewaretoken"]'
    );

    if (campo) {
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
// NOTIFICACIONES
// =====================================================

function mostrarNotificacion(mensaje, tipo = "success") {

    const elemento = document.getElementById(
        "pqr-notification"
    );

    elemento.textContent = mensaje;

    elemento.className = "pqr-notification pqr-notification-" + tipo;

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

    const id = textarea.id.replace(
        "respuesta-",
        ""
    );

    const contador = document.getElementById(
        "contador-" + id
    );

    if (!contador) return;

    const cantidad = textarea.value.length;

    contador.textContent = cantidad + " / 1000";

    contador.classList.toggle(
        "pqr-counter-warning",
        cantidad > 900
    );

    contador.classList.toggle(
        "pqr-counter-error",
        cantidad > 1000 || (cantidad > 0 && cantidad < 10)
    );

}


// =====================================================
// ENVIAR RESPUESTA
// =====================================================

async function enviarRespuesta(event, formulario) {

    event.preventDefault();

    const textarea = formulario.querySelector(
        "textarea[name='respuesta']"
    );

    const boton = formulario.querySelector(
        ".pqr-submit-btn"
    );

    const textoBoton = boton.querySelector("span");

    const respuesta = textarea.value.trim();

    const url = formulario.dataset.url;

    if (!respuesta) {

        mostrarNotificacion(
            "Debes escribir una respuesta antes de enviarla.",
            "error"
        );

        textarea.focus();

        return;
    }

    if (respuesta.length < 10) {

        mostrarNotificacion(
            "La respuesta debe tener mínimo 10 caracteres.",
            "error"
        );

        textarea.focus();

        return;
    }

    if (respuesta.length > 1000) {

        mostrarNotificacion(
            "La respuesta no puede superar los 1.000 caracteres.",
            "error"
        );

        textarea.focus();

        return;
    }

    boton.disabled = true;
    textarea.disabled = true;

    textoBoton.textContent = "Guardando respuesta...";

    try {

        const response = await fetch(url, {

            method: "POST",

            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": obtenerCSRF(),
                "X-Requested-With": "XMLHttpRequest"
            },

            body: JSON.stringify({
                respuesta: respuesta
            })

        });

        const data = await response.json();

        if (!response.ok || data.status !== "success") {

            throw new Error(
                data.error || data.message ||
                "No fue posible registrar la respuesta."
            );

        }

        mostrarNotificacion(
            data.message || "Respuesta registrada correctamente.",
            "success"
        );

        // Se recarga para actualizar estado, responsable y fecha.
        setTimeout(() => {
            window.location.reload();
        }, 900);

    } catch (error) {

        mostrarNotificacion(
            error.message || "Ocurrió un error al enviar la respuesta.",
            "error"
        );

        boton.disabled = false;
        textarea.disabled = false;

        textoBoton.textContent = "Enviar respuesta";

    }

}


// =====================================================
// ELIMINAR PQR
// =====================================================

async function eliminarPqr(id) {

    const confirmar = confirm(
        "¿Estás seguro de eliminar esta solicitud? Esta acción no se puede deshacer."
    );

    if (!confirmar) return;

    try {

        const response = await fetch(
            `/gestion-pqr/eliminar/${id}/`,
            {
                method: "DELETE",

                headers: {
                    "X-CSRFToken": obtenerCSRF(),
                    "X-Requested-With": "XMLHttpRequest"
                }
            }
        );

        const data = await response.json();

        if (!response.ok || data.status !== "success") {

            throw new Error(
                data.error || data.message ||
                "No fue posible eliminar la solicitud."
            );

        }

        const tarjeta = document.getElementById(
            "pqr-card-" + id
        );

        if (tarjeta) {
            tarjeta.remove();
        }

        mostrarNotificacion(
            data.message || "Solicitud eliminada correctamente.",
            "success"
        );

        setTimeout(() => {
            window.location.reload();
        }, 700);

    } catch (error) {

        mostrarNotificacion(
            error.message || "Error al eliminar la solicitud.",
            "error"
        );

    }

}


// =====================================================
// INICIALIZAR CONTADORES
// =====================================================

document.addEventListener("DOMContentLoaded", () => {

    document.querySelectorAll(
        ".pqr-answer-input"
    ).forEach(textarea => {

        actualizarContador(textarea);

    });

});