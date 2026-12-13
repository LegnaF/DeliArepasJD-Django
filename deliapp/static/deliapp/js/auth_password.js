
"use strict";

/* =====================================================
   VISIBILIDAD DE CONTRASEÑAS
   DELI AREPAS JD

   Permite mostrar y ocultar los campos de contraseña
   del formulario de registro mediante botones independientes.
===================================================== */

document.addEventListener("DOMContentLoaded", () => {

    // Selecciona los botones de visibilidad de contraseña.
    const botones = document.querySelectorAll(".togglePassword");

    botones.forEach((boton) => {

        // Obtiene el identificador del campo asociado al botón.
        const identificador = boton.getAttribute("data-target");

        // Busca el campo correspondiente en el documento.
        const campo = document.getElementById(identificador);

        // Obtiene los iconos de ojo abierto y cerrado.
        const iconoAbierto = boton.querySelector(".eyeOpen");
        const iconoCerrado = boton.querySelector(".eyeClosed");

        // Comprueba que el campo exista antes de continuar.
        if (!campo) {
            console.warn(
                `No se encontró el campo de contraseña: ${identificador}`
            );
            return;
        }

        // Evita que el botón envíe accidentalmente el formulario.
        boton.type = "button";

        // Controla el evento de clic.
        boton.addEventListener("click", (evento) => {

            evento.preventDefault();

            // Comprueba si la contraseña está oculta.
            const mostrar = campo.type === "password";

            // Cambia la visibilidad del campo.
            campo.type = mostrar ? "text" : "password";

            // Actualiza el estado accesible del botón.
            boton.setAttribute(
                "aria-pressed",
                String(mostrar)
            );

            // Actualiza la descripción del botón.
            const descripcion = mostrar
                ? "Ocultar contraseña"
                : "Mostrar contraseña";

            boton.setAttribute("aria-label", descripcion);
            boton.setAttribute("title", descripcion);

            // Alterna los iconos SVG.
            if (iconoAbierto) {
                iconoAbierto.hidden = mostrar;
            }

            if (iconoCerrado) {
                iconoCerrado.hidden = !mostrar;
            }

        });

    });

});
