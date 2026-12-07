
(() => {
    "use strict";

    // =====================================================
    // 1. ICONOS PARA MOSTRAR Y OCULTAR CONTRASEÑA
    // =====================================================

    const ICON_SHOW = `
        <svg viewBox="0 0 24 24" fill="none"
             stroke="currentColor" stroke-width="1.8"
             stroke-linecap="round" stroke-linejoin="round"
             aria-hidden="true">
            <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/>
            <circle cx="12" cy="12" r="3"/>
        </svg>
    `;

    const ICON_HIDE = `
        <svg viewBox="0 0 24 24" fill="none"
             stroke="currentColor" stroke-width="1.8"
             stroke-linecap="round" stroke-linejoin="round"
             aria-hidden="true">
            <path d="M3 3l18 18"/>
            <path d="M10.6 10.6a2 2 0 0 0 2.8 2.8"/>
            <path d="M9.9 5.2A10.8 10.8 0 0 1 12 5c6.4 0 10 7 10 7s-1.1 2.2-3.1 3.8"/>
            <path d="M6.2 6.2C3.5 8 2 12 2 12s3.6 7 10 7c1.2 0 2.3-.2 3.3-.6"/>
        </svg>
    `;


    // =====================================================
    // 2. OBTENER EL CAMPO DE CONTRASEÑA
    // =====================================================

    function obtenerCampo(button) {

        const target = button.getAttribute("data-target");

        if (target) {
            return document.getElementById(target);
        }

        const wrapper = button.closest(".passwordWrapper");

        return wrapper
            ? wrapper.querySelector("input")
            : null;
    }


    // =====================================================
    // 3. ACTUALIZAR EL ICONO DEL BOTÓN
    // =====================================================

    function actualizarBoton(button, mostrar) {

        button.innerHTML = mostrar ? ICON_HIDE : ICON_SHOW;

        button.setAttribute(
            "aria-pressed",
            String(mostrar)
        );

        button.setAttribute(
            "aria-label",
            mostrar
                ? "Ocultar contraseña"
                : "Mostrar contraseña"
        );

        button.setAttribute(
            "title",
            mostrar
                ? "Ocultar contraseña"
                : "Mostrar contraseña"
        );
    }


    // =====================================================
    // 4. CONFIGURAR LOS BOTONES DE CONTRASEÑA
    // =====================================================

    function configurarContraseñas() {

        document.querySelectorAll(".togglePassword").forEach((button) => {

            button.type = "button";

            const input = obtenerCampo(button);

            if (!input) {

                console.warn(
                    "No se encontró el campo asociado al botón:",
                    button
                );

                button.hidden = true;

                return;
            }

            button.hidden = false;

            actualizarBoton(
                button,
                input.type === "text"
            );

        });
    }


    // =====================================================
    // 5. EVENTOS PARA MOSTRAR Y OCULTAR LA CONTRASEÑA
    // =====================================================

    function configurarEventos() {

        if (
            document.documentElement.dataset.passwordEvents === "true"
        ) {
            return;
        }

        document.documentElement.dataset.passwordEvents = "true";

        document.addEventListener("click", (event) => {

            const button = event.target.closest(".togglePassword");

            if (!button || button.disabled) {
                return;
            }

            event.preventDefault();

            const input = obtenerCampo(button);

            if (!input) {
                return;
            }

            const mostrar = input.type === "password";

            input.type = mostrar ? "text" : "password";

            actualizarBoton(button, mostrar);

            input.focus({
                preventScroll: true
            });

        });
    }


    // =====================================================
    // 6. CONFIGURACIÓN DEL LOGOTIPO
    // =====================================================

    function configurarLogos() {

        document.querySelectorAll(".brandLogo").forEach((logo) => {

            const contenedor = logo.closest(".visualLogo");

            if (!contenedor) {
                return;
            }

            function logoNoDisponible() {
                contenedor.classList.add("logoMissing");
            }

            logo.addEventListener(
                "error",
                logoNoDisponible,
                { once: true }
            );

            if (logo.complete && logo.naturalWidth === 0) {
                logoNoDisponible();
            }

        });
    }


    
    // =====================================================
    // 7. CONTROL DEL BLOQUEO TEMPORAL
    //
    // Django proporciona el tiempo restante.
    // JavaScript únicamente muestra el cronómetro.
    // La seguridad del bloqueo se valida en el servidor.
    // =====================================================

    function configurarContadorBloqueo() {

        const aviso = document.getElementById("loginLockNotice");

        const contador = document.getElementById("contador-bloqueo");

        const formulario = document.getElementById("loginForm");

        // Evitar ejecutar la función si no existe un bloqueo.
        if (!aviso || !contador) {
            return;
        }

        // Evitar inicializaciones duplicadas.
        if (aviso.dataset.contadorIniciado === "true") {
            return;
        }

        aviso.dataset.contadorIniciado = "true";

        // Obtener los segundos enviados por Django.
        let segundos = Number(aviso.dataset.segundos);

        if (!Number.isFinite(segundos) || segundos < 0) {
            segundos = 0;
        }

        // Desactivar todos los controles del formulario.
        if (formulario) {

            formulario.querySelectorAll(
                "input, button"
            ).forEach((elemento) => {

                elemento.disabled = true;

            });

        }

        // Mostrar el tiempo en formato MM:SS.
        function actualizarContador() {

            const minutos = Math.floor(segundos / 60);

            const resto = segundos % 60;

            contador.textContent =
                String(minutos).padStart(2, "0") +
                ":" +
                String(resto).padStart(2, "0");

        }

        // Recargar para que Django compruebe el bloqueo.
        function finalizarBloqueo() {

            window.location.reload();

        }

        // Mostrar el tiempo inicial.
        actualizarContador();

        // Comprobar si el bloqueo ya terminó.
        if (segundos <= 0) {

            finalizarBloqueo();

            return;
        }

        // Actualizar el cronómetro cada segundo.
        const intervalo = window.setInterval(() => {

            segundos--;

            actualizarContador();

            if (segundos <= 0) {

                window.clearInterval(intervalo);

                finalizarBloqueo();

            }

        }, 1000);

    }



    // =====================================================
    // 8. INICIALIZACIÓN GENERAL DEL LOGIN
    //
    // Ejecuta las funciones cuando el documento está listo.
    // =====================================================

    function inicializar() {

        configurarContraseñas();

        configurarEventos();

        configurarLogos();

        configurarContadorBloqueo();

    }


    // =====================================================
    // 9. DETECTAR CUÁNDO ESTÁ LISTO EL DOCUMENTO
    // =====================================================

    if (document.readyState === "loading") {

        document.addEventListener(
            "DOMContentLoaded",
            inicializar,
            { once: true }
        );

    } else {

        inicializar();

    }

})();
