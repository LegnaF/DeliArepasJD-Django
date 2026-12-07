
// Espera a que todo el contenido HTML de la página esté cargado antes de ejecutar las instrucciones de JavaScript.
document.addEventListener('DOMContentLoaded', function () {

    /* =========================================
        CAMBIO DE TEMA EXCLUSIVO DEL ADMIN
    ========================================= */

    // botón que permite cambiar entre el modo claro y oscuro.
    const toggle = document.getElementById('adminThemeToggle');

    // Obtiene el elemento HTML donde se muestra el texto del botón.
    const label = document.getElementById('adminThemeLabel');

    // Obtiene el elemento raíz del documento HTML (<html>).
    // Se utiliza para establecer el tema mediante un atributo data-theme.
    const root = document.documentElement;


    function actualizarBoton(tema) {

        // Comprueba si el tema recibido es oscuro.
        const esOscuro = tema === 'dark';

        // Verifica que tanto el botón como su etiqueta existan.
        // Si alguno no existe, termina la función para evitar errores.
        if (!toggle || !label) return;

        // Actualiza el atributo aria-pressed para indicar
        // si el botón está activado o desactivado.
        toggle.setAttribute('aria-pressed', String(esOscuro));

        
        toggle.setAttribute(
            'aria-label',
            esOscuro ? 'Activar modo día' : 'Activar modo noche'
        );

        // Cambia el texto visible del botón según el tema actual.
        label.textContent = esOscuro ? 'Modo día' : 'Modo noche';
    }


    // Aplica el tema seleccionado a toda la página.
    function aplicarTema(tema, guardar = true) {

        // Establece el atributo data-theme en la etiqueta HTML.
        // Los estilos CSS pueden utilizar este atributo para cambiar colores.
        root.dataset.theme = tema;

        
        actualizarBoton(tema);

        
        if (guardar) {

            // try permite ejecutar el almacenamiento evitando
            // que un posible error interrumpa el funcionamiento.
            try {

                // Guarda el tema seleccionado en localStorage
                // para conservar la preferencia del administrador.
                localStorage.setItem('deli-admin-tema', tema);

            } catch (error) {

                // Si el navegador no permite utilizar localStorage,
                // el tema seguirá funcionando durante la visita actual.
            }
        }
    }


    // Inicializa el tema de la página.
    // Si el HTML ya tiene establecido el tema oscuro, lo conserva.
    // En cualquier otro caso, utiliza el tema claro.
    
    aplicarTema(
        root.dataset.theme === 'dark' ? 'dark' : 'light',
        false
    );


    // Comprueba que el botón para cambiar el tema exista.
    if (toggle) {

        // Agrega un evento click para detectar cuando
        // el administrador presiona el botón de cambio de tema.
        toggle.addEventListener('click', function () {

            // Comprueba el tema actual y selecciona el contrario.
            // Si está oscuro, cambia a claro; si está claro, cambia a oscuro.
            const nuevoTema =
                root.dataset.theme === 'dark' ? 'light' : 'dark';

            // Agrega una clase CSS que permite ejecutar
            // una animación visual en el botón.
            toggle.classList.add('is-animating');

            // Aplica el nuevo tema y guarda la preferencia
            // del administrador en localStorage.
            aplicarTema(nuevoTema);

            // Espera 550 milisegundos antes de quitar
            // la clase de animación del botón.
            window.setTimeout(function () {

                // Elimina la clase para permitir
                // que la animación pueda ejecutarse nuevamente.
                toggle.classList.remove('is-animating');

            }, 550);
        });
    }


    /* =========================================
        ANIMACIÓN DE SECCIONES
    ========================================= */

    // Busca todos los elementos HTML que tengan la clase reveal.
    // Estos elementos tendrán una animación cuando aparezcan en pantalla.
    const elements = document.querySelectorAll('.reveal');


    // Comprueba si el navegador admite IntersectionObserver.
    // Esta herramienta permite detectar cuándo un elemento
    // entra o sale del área visible de la pantalla.
    if ('IntersectionObserver' in window) {

        // Crea un observador para detectar los elementos visibles.
        const observer = new IntersectionObserver((entries) => {

            // Recorre todos los elementos que han cambiado
            // su posición respecto al área visible.
            entries.forEach((entry) => {

                // Comprueba si el elemento está dentro
                // del área visible de la pantalla.
                if (entry.isIntersecting) {

                    // Agrega la clase visible al elemento.
                    // Normalmente esta clase activa la animación definida en CSS.
                    entry.target.classList.add('visible');

                    // Deja de observar el elemento porque
                    // su animación ya se ha ejecutado.
                    observer.unobserve(entry.target);
                }

            });

        }, {

            // Establece que el elemento debe ser visible
            // al menos en un 8% para activar la animación.
            threshold: 0.08,

            // Modifica el área de detección del observador.
            // Reduce 35 píxeles en la parte inferior para
            // activar la animación un poco antes de que aparezca.
            rootMargin: '0px 0px -35px 0px'
        });


        // Recorre todos los elementos encontrados con la clase reveal.
        elements.forEach((element) => {

            // Registra cada elemento en el observador
            // para detectar cuándo aparece en pantalla.
            observer.observe(element);

        });

    } else {

        // Si el navegador no admite IntersectionObserver,
        // agrega directamente la clase visible a todos los elementos.
        // Así se evita que las secciones permanezcan ocultas.
        elements.forEach((element) => element.classList.add('visible'));
    }


    /* =========================================
        ANIMACIÓN DE GRÁFICAS
    ========================================= */

    // Busca todos los elementos que representan barras de gráficas.
    const bars = document.querySelectorAll('.chart-bar');

    // Recorre cada barra de la gráfica junto con su posición.
    bars.forEach((bar, index) => {

        // Guarda la altura original de la barra.
        // Este valor representa la altura final establecida desde el HTML o CSS.
        const finalHeight = bar.style.height;

        // Establece temporalmente la altura en cero.
        // Esto permite iniciar la animación desde abajo.
        bar.style.height = '0';

        // Programa la animación para que comience después de un tiempo.
        // Cada barra tiene un retraso adicional de 100 milisegundos
        // dependiendo de su posición en la lista.
        window.setTimeout(() => {

            // Recupera la altura original de la barra.
            // Si el CSS tiene una transición configurada,
            // el cambio producirá un efecto de crecimiento.
            bar.style.height = finalHeight;

        }, 250 + (index * 100));

    });


    // Busca todos los elementos que representan
    // el relleno de las barras de progreso de los estados.
    const progressBars = document.querySelectorAll('.state-progress-fill');


    // Recorre cada barra de progreso junto con su posición.
    progressBars.forEach((bar, index) => {

        // Guarda el ancho original de la barra.
        // Este valor representa el porcentaje de progreso final.
        const finalWidth = bar.style.width;

        // Establece temporalmente el ancho en cero.
        // Esto permite que la barra comience vacía.
        bar.style.width = '0';

        // Programa la animación de crecimiento de la barra.
        // Cada barra comienza con un retraso adicional de 120 milisegundos.
        window.setTimeout(() => {

            // Restablece el ancho original de la barra.
            // El navegador muestra el crecimiento progresivo
            // si existe una transición configurada en CSS.
            bar.style.width = finalWidth;

        }, 350 + (index * 120));

    });

});
