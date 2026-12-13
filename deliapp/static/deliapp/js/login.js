/**
 * ============================================================================
 * MÓDULO DE AUTENTICACIÓN (LOGIN Y REGISTRO) - DELI AREPAS JD
 * ============================================================================
 * Encapsula toda la lógica de interfaz de usuario para las vistas de inicio
 * de sesión y registro dentro de una IIFE (Expresión de Función Ejecutada
 * Inmediatamente) para evitar colisiones de variables en el ámbito global.
 *
 * Funcionalidades principales:
 * - Alternancia de visibilidad en campos de contraseña (mostrar/ocultar).
 * - Respaldo visual automático en caso de fallo al cargar el logotipo.
 * - Cronómetro regresivo para bloqueos temporales por intentos fallidos.
 * - Validación dinámica de longitud mínima y máxima en correo y contraseñas.
 */
(() => {
    "use strict";

    // ========================================================================
    // 1. ICONOS SVG PARA VISIBILIDAD DE CONTRASEÑA
    // ========================================================================

    /** @type {string} SVG de ojo abierto (indica acción de mostrar texto) */
    const ICON_SHOW = `
        <svg viewBox="0 0 24 24" fill="none"
             stroke="currentColor" stroke-width="1.8"
             stroke-linecap="round" stroke-linejoin="round"
             aria-hidden="true">
            <path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/>
            <circle cx="12" cy="12" r="3"/>
        </svg>
    `;

    /** @type {string} SVG de ojo tachado (indica acción de ocultar texto) */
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


    // ========================================================================
    // 2. LOCALIZACIÓN DEL CAMPO DE CONTRASEÑA ASOCIADO
    // ========================================================================

    /**
     * Busca el elemento <input> vinculado a un botón `.togglePassword`.
     * Prioriza el atributo `data-target` y, como respaldo, busca dentro del
     * contenedor padre `.passwordWrapper`.
     *
     * @param {HTMLButtonElement} button - Botón que disparó la acción.
     * @returns {HTMLInputElement|null} El input correspondiente o null si no existe.
     */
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


    // ========================================================================
    // 3. ACTUALIZACIÓN DE ESTADO VISUAL Y ACCESIBILIDAD DEL BOTÓN
    // ========================================================================

    /**
     * Sincroniza el icono SVG y los atributos ARIA (`aria-pressed`, `aria-label`,
     * `title`) del botón según si la contraseña está visible u oculta.
     *
     * @param {HTMLButtonElement} button - Botón a actualizar.
     * @param {boolean} mostrar - `true` si la contraseña está visible (type="text").
     */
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


    // ========================================================================
    // 4. INICIALIZACIÓN DE BOTONES DE CONTRASEÑA
    // ========================================================================

    /**
     * Recorre todos los botones `.togglePassword` presentes en el DOM,
     * fuerza `type="button"` para evitar envíos accidentales del formulario
     * y verifica que tengan un campo de entrada válido vinculado.
     */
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


    // ========================================================================
    // 5. DELEGACIÓN DE EVENTOS PARA MOSTRAR / OCULTAR CONTRASEÑA
    // ========================================================================

    /**
     * Registra un único listener global de clic (delegación de eventos) para
     * alternar el atributo `type` entre `"password"` y `"text"`, devolviendo
     * el foco al campo sin desplazar el scroll.
     */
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


    // ========================================================================
    // 6. CONTROL DE RESPUESTA ANTE FALLO DEL LOGOTIPO
    // ========================================================================

    /**
     * Detecta si la imagen `.brandLogo` falla al cargar o tiene ancho 0,
     * agregando la clase `.logoMissing` al contenedor `.visualLogo` para
     * mostrar las iniciales de respaldo ("JD").
     */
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


    // ========================================================================
    // 7. CONTROL DEL BLOQUEO TEMPORAL POR INTENTOS FALLIDOS
    // ========================================================================

    /**
     * Lee los segundos restantes desde `data-segundos` en `#loginLockNotice`,
     * deshabilita los campos y botones de `#loginForm`, y ejecuta un contador
     * regresivo en formato `MM:SS`. Recarga la página al llegar a `00:00` para
     * que el servidor (Django) valide el levantamiento del bloqueo.
     */
    function configurarContadorBloqueo() {
        const aviso = document.getElementById("loginLockNotice");
        const contador = document.getElementById("contador-bloqueo");
        const formulario = document.getElementById("loginForm");

        // Evitar ejecutar la función si no existe un bloqueo activo
        if (!aviso || !contador) {
            return;
        }

        // Evitar inicializaciones duplicadas
        if (aviso.dataset.contadorIniciado === "true") {
            return;
        }

        aviso.dataset.contadorIniciado = "true";

        // Obtener y sanear los segundos enviados por Django
        let segundos = Number(aviso.dataset.segundos);

        if (!Number.isFinite(segundos) || segundos < 0) {
            segundos = 0;
        }

        // Desactivar todos los controles del formulario durante el bloqueo
        if (formulario) {
            formulario.querySelectorAll(
                "input, button"
            ).forEach((elemento) => {
                elemento.disabled = true;
            });
        }

        /**
         * Formatea los segundos restantes a cadena `MM:SS` y actualiza el DOM.
         */
        function actualizarContador() {
            const minutos = Math.floor(segundos / 60);
            const resto = segundos % 60;

            contador.textContent =
                String(minutos).padStart(2, "0") +
                ":" +
                String(resto).padStart(2, "0");
        }

        /**
         * Recarga la vista para que Django compruebe la expiración del bloqueo.
         */
        function finalizarBloqueo() {
            window.location.reload();
        }

        // Mostrar el tiempo inicial
        actualizarContador();

        // Comprobar si el bloqueo ya expiró antes de iniciar el intervalo
        if (segundos <= 0) {
            finalizarBloqueo();
            return;
        }

        // Actualizar el cronómetro cada segundo
        const intervalo = window.setInterval(() => {
            segundos--;

            actualizarContador();

            if (segundos <= 0) {
                window.clearInterval(intervalo);
                finalizarBloqueo();
            }
        }, 1000);
    }


    // ========================================================================
    // 8. VALIDACIÓN DE LONGITUD (CORREO 8-50, CONTRASEÑAS 8-30)
    // ========================================================================

    /**
     * Aplica atributos HTML (`minlength` y `maxlength`) y mensajes de validación
     * nativa personalizados (`setCustomValidity`) a los campos de correo y
     * contraseña tanto en el inicio de sesión como en el registro.
     */
    function configurarLimitesCampos() {
        const campos = [
            {
                elemento: document.getElementById("id_email") || document.querySelector('input[type="email"]'),
                etiqueta: "El correo electrónico",
                min: 8,
                max: 50
            },
            {
                elemento: document.getElementById("id_password") || document.querySelector('input[name="password"]'),
                etiqueta: "La contraseña",
                min: 8,
                max: 30
            },
            {
                elemento: document.getElementById("id_password1") || document.querySelector('input[name="password1"]'),
                etiqueta: "La contraseña",
                min: 8,
                max: 30
            },
            {
                elemento: document.getElementById("id_password2") || document.querySelector('input[name="password2"]'),
                etiqueta: "La confirmación de contraseña",
                min: 8,
                max: 30
            }
        ];

        campos.forEach(({ elemento, etiqueta, min, max }) => {
            if (!elemento) {
                return;
            }

            elemento.setAttribute("minlength", String(min));
            elemento.setAttribute("maxlength", String(max));

            /**
             * Evalúa en tiempo real si la longitud sin espacios extremos cumple
             * con el rango permitido [min, max].
             */
            function validarLongitud() {
                const valor = elemento.value.trim();

                if (valor.length > 0 && valor.length < min) {
                    elemento.setCustomValidity(
                        `${etiqueta} debe tener mínimo ${min} caracteres.`
                    );
                } else if (valor.length > max) {
                    elemento.setCustomValidity(
                        `${etiqueta} no puede superar los ${max} caracteres.`
                    );
                } else {
                    elemento.setCustomValidity("");
                }
            }

            elemento.addEventListener("input", validarLongitud);
            elemento.addEventListener("invalid", validarLongitud);
        });
    }


    // ========================================================================
    // 9. ORQUESTACIÓN DE INICIALIZACIÓN
    // ========================================================================

    /**
     * Punto de entrada principal que ejecuta todas las configuraciones de UI
     * una vez que el árbol DOM está disponible.
     */
    function inicializar() {
        configurarContraseñas();
        configurarEventos();
        configurarLogos();
        configurarContadorBloqueo();
        configurarLimitesCampos();
    }


    // ========================================================================
    // 10. DETECCIÓN DE CARGA DEL DOCUMENTO
    // ========================================================================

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