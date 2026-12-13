
"use strict";

/* =====================================================
   NOTIFICACIONES GENERALES - DELI AREPAS JD

   Funcionalidades:
   1. Contar las notificaciones activas.
   2. Mostrar el tiempo restante.
   3. Actualizar la barra de progreso.
   4. Desaparecer automáticamente.
   5. Actualizar el contador cuando desaparezcan.
===================================================== */


/* =====================================================
   INICIALIZACIÓN
===================================================== */

document.addEventListener("DOMContentLoaded", () => {

    // Contenedor general de las notificaciones.
    const contenedor = document.getElementById(
        "notificacionesInicio"
    );

    // Contador que muestra las notificaciones activas.
    const contador = document.getElementById(
        "contadorNotificaciones"
    );

    // Si no existen notificaciones, no se ejecuta el código.
    if (!contenedor || !contador) {
        return;
    }

    // Obtiene todas las notificaciones generadas por Django.
    const notificaciones = contenedor.querySelectorAll(
        ".notificacion-inicio"
    );


    /* =====================================================
       ACTUALIZAR CONTADOR DE NOTIFICACIONES
    ====================================================== */

    function actualizarContador() {

        // Cuenta las notificaciones que todavía están visibles.
        const cantidad = contenedor.querySelectorAll(
            ".notificacion-inicio"
        ).length;

        // Actualiza el número mostrado en pantalla.
        contador.textContent = cantidad;

        // Actualiza el texto accesible para lectores de pantalla.
        contador.setAttribute(
            "aria-label",
            `${cantidad} notificaciones activas`
        );

        // Oculta el contador cuando no quedan notificaciones.
        contador.hidden = cantidad === 0;

        // Elimina el contenedor cuando ya no quedan mensajes.
        if (cantidad === 0) {
            contenedor.remove();
        }
    }


    /* =====================================================
       INICIAR TEMPORIZADOR DE CADA NOTIFICACIÓN
    ====================================================== */

    notificaciones.forEach((notificacion) => {

        // Obtiene la duración configurada en el HTML.
        const duracion = Number(
            notificacion.dataset.duracion
        ) || 7000;

        // Elemento que muestra los segundos restantes.
        const tiempoTexto = notificacion.querySelector(
            ".notificacion-tiempo"
        );

        // Barra de progreso de la notificación.
        const barraProgreso = notificacion.querySelector(
            ".notificacion-progreso"
        );

        // Tiempo inicial en milisegundos.
        const tiempoInicio = Date.now();

        // Indica si la notificación ya fue retirada.
        let finalizada = false;


        /* =================================================
           CONFIGURAR ANIMACIÓN DE LA BARRA
        ================================================== */

        if (barraProgreso) {

            // Configura la duración de la animación.
            barraProgreso.style.animationDuration =
                `${duracion}ms`;
        }


        /* =================================================
           ACTUALIZAR CUENTA REGRESIVA
        ================================================== */

        function actualizarTiempo() {

            // Calcula cuánto tiempo ha transcurrido.
            const transcurrido = Date.now() - tiempoInicio;

            // Calcula el tiempo que todavía queda.
            const restante = Math.max(
                0,
                duracion - transcurrido
            );

            // Convierte el tiempo restante a segundos.
            const segundos = Math.ceil(restante / 1000);

            // Actualiza el texto del temporizador.
            if (tiempoTexto) {
                tiempoTexto.textContent = `${segundos} s`;
            }

            // Comprueba si terminó el tiempo de visualización.
            if (restante <= 0) {
                desaparecerNotificacion();
            }
        }


        /* =================================================
           DESAPARICIÓN AUTOMÁTICA
        ================================================== */

        function desaparecerNotificacion() {

            // Evita ejecutar el cierre más de una vez.
            if (finalizada) {
                return;
            }

            finalizada = true;

            // Detiene el intervalo de actualización.
            clearInterval(intervalo);

            // Añade la animación de salida.
            notificacion.classList.add(
                "notificacion-desaparecer"
            );

            // Retira el elemento después de la animación.
            setTimeout(() => {

                notificacion.remove();

                // Actualiza la cantidad de notificaciones activas.
                actualizarContador();

            }, 350);
        }


        // Actualiza inmediatamente el tiempo inicial.
        actualizarTiempo();

        // Actualiza la cuenta regresiva cada segundo.
        const intervalo = setInterval(
            actualizarTiempo,
            1000
        );

    });


    /* =====================================================
       ACTUALIZACIÓN INICIAL DEL CONTADOR
    ====================================================== */

    actualizarContador();

});
