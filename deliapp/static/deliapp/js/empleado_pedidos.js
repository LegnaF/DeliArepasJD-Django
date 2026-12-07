
// Función autoejecutable (IIFE).
// Permite ejecutar el código inmediatamente sin necesidad de llamarlo.
(() => {

    // Ayuda a detectar errores y evita algunas prácticas que pueden generar problemas.
    "use strict";


    /* =========================================
        ELEMENTOS DEL DISEÑO Y CAMBIO DE TEMA
    ========================================= */

    // Obtiene el contenedor principal de la interfaz del empleado.
    const layout = document.getElementById("empleado-layout");

    // Obtiene el botón que permite cambiar entre el modo claro y oscuro.
    const btnTheme = document.getElementById("btn-theme-toggle");

    // Obtiene el elemento donde se muestra el icono del tema actual.
    const themeIcon = document.getElementById("theme-icon");

    // Obtiene el elemento donde se muestra el texto del botón del tema.
    const themeText = document.getElementById("theme-text");


    // Define el código SVG del icono del sol.
    // Este icono se muestra cuando está activo el modo oscuro,
    // indicando que el usuario puede cambiar al modo día.
    // aria-hidden="true" evita que los lectores de pantalla
    // interpreten el icono como contenido independiente.
    const iconSol = `
        <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="12" cy="12" r="4"/>
            <path d="M12 2v2M12 20v2M4.93 4.93l1.42 1.42
            M17.65 17.65l1.42 1.42M2 12h2M20 12h2
            M4.93 19.07l1.42-1.42M17.65 6.35l1.42-1.42"/>
        </svg>`;


    // Define el código SVG del icono de la luna.
    // Este icono se muestra cuando está activo el modo claro,
    // indicando que el usuario puede cambiar al modo noche.
    const iconLuna = `
        <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M20 15.2A8.5 8.5 0 0 1 8.8 4
            8.5 8.5 0 1 0 20 15.2Z"/>
        </svg>`;


    // Función encargada de aplicar el tema visual seleccionado.
    // Recibe true para activar el modo oscuro y false para el modo claro.
    function aplicarTema(oscuro) {

        // Agrega o elimina la clase tema-oscuro del contenedor principal.
        // Si oscuro es true, agrega la clase; de lo contrario, la elimina.
        layout.classList.toggle("tema-oscuro", oscuro);

        // Agrega o elimina la clase tema-claro.
        // Se activa cuando el modo oscuro no está seleccionado.
        layout.classList.toggle("tema-claro", !oscuro);

        // Cambia también la apariencia del body para adaptar
        // el fondo general de la página al modo seleccionado.
        document.body.classList.toggle("empleado-dark-body", oscuro);

        // Actualiza el icono dependiendo del tema activo.
        // En modo oscuro muestra el sol y en modo claro muestra la luna.
        themeIcon.innerHTML = oscuro ? iconSol : iconLuna;

        // Actualiza el texto del botón para indicar
        // qué modo puede activar el usuario.
        themeText.textContent = oscuro ? "Modo día" : "Modo noche";
    }


    // Inicializa la variable con el tema claro como valor predeterminado.
    let temaGuardado = "light";

    // Intenta recuperar el tema que fue guardado anteriormente
    // en el almacenamiento local del navegador.
    try {

        // Obtiene el valor almacenado con la clave admin-theme.
        // Si no existe ningún valor guardado, utiliza light.
        temaGuardado = localStorage.getItem("admin-theme") || "light";

    } catch (error) {

        // Muestra una advertencia en la consola si el navegador
        // no permite acceder al almacenamiento local.
        console.warn("No se pudo recuperar el tema guardado.");
    }


    // Aplica el tema recuperado del almacenamiento local.
    // Si el valor es dark, activa el modo oscuro.
    // En cualquier otro caso, activa el modo claro.
    aplicarTema(temaGuardado === "dark");


    // Asigna el evento click al botón de cambio de tema.
    // El operador ?. comprueba que el botón exista antes de ejecutar el evento.
    btnTheme?.addEventListener("click", () => {

        // Comprueba si el contenedor tiene actualmente la clase tema-oscuro.
        // El signo ! invierte el resultado para obtener el tema contrario.
        const oscuro = !layout.classList.contains("tema-oscuro");

        // Aplica el nuevo tema seleccionado.
        aplicarTema(oscuro);

        // Intenta guardar la preferencia del usuario en localStorage.
        try {

            // Guarda dark si está activo el modo oscuro
            // o light si está activo el modo claro.
            localStorage.setItem("admin-theme", oscuro ? "dark" : "light");

        } catch (error) {

            // Muestra una advertencia si no es posible guardar el tema.
            console.warn("No se pudo guardar el tema.");
        }
    });



    /* =========================================
        BOTÓN VOLVER ARRIBA
    ========================================= */

    // Obtiene el botón que permite regresar al inicio de la página.
    const btnArriba = document.getElementById("btn-volver-arriba");


    // Función encargada de controlar cuándo debe mostrarse
    // u ocultarse el botón para volver arriba.
    function controlarBotonArriba() {

        // Comprueba la posición vertical del desplazamiento de la página.
        // Si el usuario ha bajado más de 350 píxeles,
        // agrega la clase que hace visible el botón.
        // Si está por encima de esa posición, elimina la clase.
        btnArriba?.classList.toggle(
            "volver-arriba-visible",
            window.scrollY > 350
        );
    }


    // Escucha el evento scroll, que se ejecuta cuando el usuario
    // se desplaza verticalmente por la página.
    // passive: true indica que el evento no necesita bloquear
    // el desplazamiento del navegador.
    window.addEventListener("scroll", controlarBotonArriba, {
        passive: true
    });


    // Ejecuta la función una primera vez para comprobar
    // si el botón debe mostrarse desde el inicio.
    controlarBotonArriba();


    // Detecta cuando el usuario presiona el botón para volver arriba.
    btnArriba?.addEventListener("click", () => {

        // Desplaza la página hasta la parte superior.
        // behavior: smooth permite realizar el desplazamiento
        // mediante una animación suave.
        window.scrollTo({
            top: 0,
            behavior: "smooth"
        });
    });



    /* =========================================
        CONFIGURACIÓN DE LOS ESTADOS DE LOS PEDIDOS
    ========================================= */

    // Objeto que relaciona los estados internos del sistema
    // con los nombres que se mostrarán al usuario.
    const ETIQUETAS_ESTADO = {

        // Pedido que todavía no ha comenzado a prepararse.
        PENDIENTE: "Pendiente",

        // Pedido que actualmente está siendo preparado.
        EN_PREPARACION: "En preparación",

        // Pedido que ya fue completado y entregado.
        ENTREGADO: "Entregado",

        // Pedido que fue cancelado.
        CANCELADO: "Cancelado"
    };


    // Objeto que relaciona cada estado del pedido
    // con la clase CSS que controla su apariencia visual.
    const CLASES_CSS_ESTADO = {

        // Clase para identificar pedidos pendientes.
        PENDIENTE: "pendiente",

        // Clase para identificar pedidos en preparación.
        EN_PREPARACION: "preparacion",

        // Clase para identificar pedidos entregados.
        ENTREGADO: "completado",

        // Clase para identificar pedidos cancelados.
        CANCELADO: "cancelado"
    };


    // Función flecha que obtiene todas las tarjetas de pedidos
    // presentes en la página y las devuelve como un arreglo.
    // El operador spread (...) convierte la colección de elementos
    // obtenida por querySelectorAll en un arreglo.
    const tarjetas = () => [
        ...document.querySelectorAll(".pedido-card")
    ];



    /* =========================================
        ESTADÍSTICAS DE LOS PEDIDOS
    ========================================= */

    // Función encargada de calcular las estadísticas generales.
    // Cuenta todos los pedidos registrados en la lista,
    // independientemente de los filtros de búsqueda activos.
    function recalcularEstadisticas() {

        // Obtiene todas las tarjetas de pedidos existentes.
        const lista = tarjetas();

        // Crea un objeto para almacenar la cantidad de pedidos
        // correspondiente a cada estado.
        // Todos los contadores comienzan en cero.
        const conteo = {
            PENDIENTE: 0,
            EN_PREPARACION: 0,
            ENTREGADO: 0,
            CANCELADO: 0
        };


        // Recorre todas las tarjetas para identificar
        // el estado de cada pedido.
        lista.forEach(tarjeta => {

            // Obtiene el estado almacenado en el atributo data-estado
            // de la tarjeta actual.
            const estado = tarjeta.dataset.estado;

            // Comprueba que el estado exista como propiedad del objeto conteo.
            // Esto evita intentar modificar contadores de estados desconocidos.
            if (Object.prototype.hasOwnProperty.call(conteo, estado)) {

                // Incrementa en uno el contador del estado correspondiente.
                conteo[estado]++;
            }
        });


        // Actualiza el elemento HTML que muestra la cantidad total de pedidos.
        // lista.length representa el número total de tarjetas encontradas.
        document.getElementById("stat-total").textContent = lista.length;

        // Actualiza la cantidad de pedidos pendientes.
        document.getElementById("stat-pendientes").textContent =
            conteo.PENDIENTE;

        // Actualiza la cantidad de pedidos en preparación.
        document.getElementById("stat-preparacion").textContent =
            conteo.EN_PREPARACION;

        // Actualiza la cantidad de pedidos entregados.
        document.getElementById("stat-completados").textContent =
            conteo.ENTREGADO;

        // Actualiza la cantidad de pedidos cancelados.
        document.getElementById("stat-cancelados").textContent =
            conteo.CANCELADO;
    }



    /* =========================================
        CÁLCULO DE SUBTOTALES DE LOS PRODUCTOS
    ========================================= */

    // Función encargada de calcular y mostrar
    // el subtotal individual de cada producto de un pedido.
    function calcularSubtotales() {

        // Busca todas las filas HTML que tengan la clase item-row.
        // Cada fila representa un producto dentro de un pedido.
        document.querySelectorAll(".item-row").forEach(fila => {

            // Obtiene la cantidad del producto desde el atributo data-cantidad.
            // Si no existe el valor, utiliza cero.
            const cantidad = Number(fila.dataset.cantidad || 0);

            // Obtiene el precio unitario del producto desde data-precio.
            // Number() convierte el valor obtenido en un número.
            const precio = Number(fila.dataset.precio || 0);

            // Calcula el subtotal multiplicando la cantidad
            // por el precio unitario del producto.
            const subtotal = cantidad * precio;

            // Busca dentro de la fila el elemento donde
            // se mostrará el subtotal calculado.
            const elemento = fila.querySelector(".item-subtotal");


            // Comprueba que el elemento donde se muestra el subtotal exista.
            if (elemento) {

                // Muestra el subtotal con formato de moneda colombiana.
                // toLocaleString() adapta la presentación numérica
                // a la configuración regional de Colombia.
                // maximumFractionDigits: 0 evita mostrar decimales.
                elemento.textContent = subtotal.toLocaleString("es-CO", {
                    style: "currency",
                    currency: "COP",
                    maximumFractionDigits: 0
                });
            }
        });
    }



    /* =========================================
        BÚSQUEDA Y FILTROS DE PEDIDOS
    ========================================= */

    // Obtiene el campo de texto utilizado para buscar pedidos.
    const campoBusqueda = document.getElementById("buscar-pedido");

    // Obtiene el selector que permite filtrar pedidos por su estado.
    const filtroEstado = document.getElementById("filtrar-estado");

    // Obtiene el elemento que muestra un mensaje
    // cuando no existen pedidos que coincidan con la búsqueda.
    const sinResultados = document.getElementById("sin-resultados");

    // Obtiene el elemento que muestra cuántos pedidos
    // permanecen visibles después de aplicar los filtros.
    const contadorVisibles = document.getElementById("pedidos-visibles");


    // Función encargada de aplicar simultáneamente
    // la búsqueda por texto y el filtro por estado.
    function aplicarFiltros() {

        // Obtiene el texto ingresado en el campo de búsqueda.
        // trim() elimina espacios sobrantes.
        // toLocaleLowerCase("es") convierte el texto a minúsculas
        // utilizando la configuración regional del español.
        const texto = (campoBusqueda?.value || "")
            .trim()
            .toLocaleLowerCase("es");


        // Obtiene el estado seleccionado en el filtro.
        // Si no existe un valor, utiliza TODOS para mostrar todos los pedidos.
        const estadoSeleccionado = filtroEstado?.value || "TODOS";


        // Inicializa el contador de pedidos que coinciden
        // con los criterios de búsqueda y filtrado.
        let visibles = 0;


        // Recorre todas las tarjetas de pedidos existentes.
        tarjetas().forEach(tarjeta => {

            // Construye un texto con la información de cada pedido.
            // Incluye identificador, cliente, teléfono, productos
            // y todo el contenido de texto de la tarjeta.
            // join(" ") une los valores utilizando espacios.
            // toLocaleLowerCase("es") convierte todo a minúsculas.
            const contenido = [
                tarjeta.dataset.pedidoId,
                tarjeta.dataset.cliente,
                tarjeta.dataset.telefono,
                tarjeta.dataset.productos,
                tarjeta.textContent
            ].join(" ").toLocaleLowerCase("es");


            // Comprueba si el contenido del pedido coincide con el texto buscado.
            // Si no se escribió nada, todos los pedidos coinciden.
            // includes() verifica si el texto aparece dentro del contenido.
            const coincideTexto = !texto || contenido.includes(texto);


            // Comprueba si el estado del pedido coincide con el estado seleccionado.
            // Si se seleccionó TODOS, no se aplica ninguna restricción por estado.
            const coincideEstado =
                estadoSeleccionado === "TODOS" ||
                tarjeta.dataset.estado === estadoSeleccionado;


            // Determina si el pedido debe permanecer visible.
            // Debe coincidir tanto con la búsqueda como con el filtro de estado.
            const mostrar = coincideTexto && coincideEstado;


            // Modifica la propiedad hidden de la tarjeta.
            // true oculta el pedido y false permite mostrarlo.
            tarjeta.hidden = !mostrar;


            // Si el pedido debe mostrarse, incrementa el contador de visibles.
            if (mostrar) visibles++;

        });


        // Muestra u oculta el mensaje de que no existen resultados.
        // Se muestra únicamente cuando el contador de pedidos visibles es cero.
        if (sinResultados) {
            sinResultados.hidden = visibles !== 0;
        }


        // Actualiza el número de pedidos que coinciden con los filtros.
        if (contadorVisibles) {
            contadorVisibles.textContent = visibles;
        }
    }


    // Detecta cuando el usuario escribe o modifica el texto de búsqueda.
    // Cada cambio ejecuta nuevamente la función de filtrado.
    campoBusqueda?.addEventListener("input", aplicarFiltros);


    // Detecta cuando el usuario selecciona otro estado en el filtro.
    // Actualiza inmediatamente los pedidos visibles.
    filtroEstado?.addEventListener("change", aplicarFiltros);


    // Obtiene el botón encargado de limpiar los filtros.
    // Al presionarlo, restablece los valores de búsqueda y estado.
    document.getElementById("limpiar-filtros")?.addEventListener("click", () => {

        // Comprueba que el campo de búsqueda exista
        // y elimina el texto que contiene.
        if (campoBusqueda) campoBusqueda.value = "";

        // Restablece el filtro de estado para mostrar todos los pedidos.
        if (filtroEstado) filtroEstado.value = "TODOS";

        // Vuelve a aplicar los filtros con los valores restablecidos.
        aplicarFiltros();
    });



    /* =========================================
        ACTUALIZACIÓN DE LA LISTA DE PEDIDOS
    ========================================= */

    // Detecta cuando el usuario presiona el botón para actualizar
    // la información de los pedidos.
    document.getElementById("btn-actualizar")?.addEventListener("click", () => {

        // Obtiene nuevamente el botón de actualización.
        const boton = document.getElementById("btn-actualizar");

        // Agrega una clase CSS para mostrar visualmente
        // que se está realizando una actualización.
        boton.classList.add("actualizando");

        // Deshabilita temporalmente el botón para evitar
        // que el usuario lo presione varias veces.
        boton.disabled = true;

        // Recarga completamente la página.
        // Esto permite solicitar nuevamente la información
        // actualizada de los pedidos al servidor.
        window.location.reload();
    });



    /* =========================================
        CAMBIO DE ESTADO DE LOS PEDIDOS
    ========================================= */

    // Declara una función asíncrona dentro del objeto window.
    // Esto permite que pueda ser llamada desde otros elementos
    // del HTML, por ejemplo, mediante un evento onchange.
    // Recibe el identificador del pedido y el selector de estado.
    window.cambiarEstadoPedido = async function(pedidoId, selectElement) {

        // Obtiene el nuevo estado seleccionado por el empleado.
        const nuevoEstado = selectElement.value;

        // Obtiene el estado que tenía anteriormente el pedido.
        // Este valor se encuentra almacenado en data-estado-anterior.
        const estadoAnterior = selectElement.dataset.estadoAnterior;

        // Busca la tarjeta HTML correspondiente al pedido actual.
        // closest() permite encontrar el elemento padre más cercano
        // que tenga la clase pedido-card.
        const tarjeta = selectElement.closest(".pedido-card");

        // Busca el indicador visual del estado del pedido.
        // El identificador se construye utilizando el ID del pedido.
        const badge = document.getElementById(`badge-${pedidoId}`);

        // Busca el elemento donde se mostrarán los mensajes
        // relacionados con la actualización del pedido.
        const mensaje = document.getElementById(`mensaje-${pedidoId}`);

        // Obtiene el token CSRF del formulario HTML.
        // Este token permite proteger las solicitudes
        // que modifican información en Django.
        const csrfToken = document.querySelector(
            "[name=csrfmiddlewaretoken]"
        )?.value;


        // Comprueba que existan los elementos necesarios
        // para realizar la actualización del pedido.
        if (!csrfToken || !badge || !tarjeta) {

            // Informa al usuario que no fue posible preparar
            // la actualización del pedido.
            alert("No se pudo preparar la actualización del pedido.");

            // Restablece el selector al estado que tenía anteriormente.
            selectElement.value = estadoAnterior;

            // Finaliza la función para evitar continuar
            // con una solicitud incompleta.
            return;
        }


        // Comprueba si el nuevo estado es igual al estado anterior.
        // Si no existe ningún cambio, termina la función.
        if (nuevoEstado === estadoAnterior) return;


        // Deshabilita el selector mientras se procesa la actualización.
        // Esto evita que el empleado realice otros cambios simultáneamente.
        selectElement.disabled = true;

        // Agrega una clase CSS a la tarjeta para indicar
        // visualmente que el pedido se está actualizando.
        tarjeta.classList.add("pedido-actualizando");


        // Comprueba que exista el elemento para mostrar mensajes.
        if (mensaje) {

            // Muestra un mensaje indicando que la actualización está en proceso.
            mensaje.textContent = "Actualizando estado del pedido...";

            // Asigna las clases CSS encargadas de mostrar
            // el estilo visual correspondiente al estado de carga.
            mensaje.className = "pedido-mensaje mensaje-cargando";
        }


        // Inicia un bloque try para ejecutar la solicitud al servidor.
        // Si ocurre algún error, será gestionado por el bloque catch.
        try {

            // Envía una solicitud HTTP al servidor Django
            // para actualizar el estado del pedido.
            // await espera a que el servidor responda.
            const respuesta = await fetch(
                `/api/empleado/pedidos/${pedidoId}/`,
                {

                    // PATCH permite modificar parcialmente
                    // la información de un recurso existente.
                    method: "PATCH",

                    // Define las cabeceras de la solicitud HTTP.
                    headers: {

                        // Indica que el contenido enviado está en formato JSON.
                        "Content-Type": "application/json",

                        // Envía el token CSRF para validar
                        // que la solicitud está autorizada por Django.
                        "X-CSRFToken": csrfToken,

                        // Identifica la solicitud como una petición AJAX.
                        "X-Requested-With": "XMLHttpRequest"
                    },

                    // Convierte el nuevo estado en formato JSON
                    // para enviarlo al servidor.
                    body: JSON.stringify({
                        estado: nuevoEstado
                    })
                }
            );


            // Convierte la respuesta del servidor a formato JSON.
            // Si la respuesta no contiene un JSON válido,
            // utiliza un objeto vacío para evitar otro error.
            const resultado = await respuesta.json().catch(() => ({}));


            // Comprueba si la respuesta HTTP fue exitosa
            // y si el servidor no informó un error mediante resultado.ok.
            if (!respuesta.ok || resultado.ok === false) {

                // Lanza un error con el mensaje enviado por el servidor.
                // Si no existe un mensaje específico, utiliza uno predeterminado.
                throw new Error(
                    resultado.error ||
                    resultado.mensaje ||
                    "No fue posible actualizar el estado."
                );
            }


            // Si la actualización fue exitosa,
            // guarda el nuevo estado como estado anterior.
            // Esto permite comparar los próximos cambios.
            selectElement.dataset.estadoAnterior = nuevoEstado;

            // Actualiza el atributo data-estado de la tarjeta.
            // Así los filtros y las estadísticas reconocen el nuevo estado.
            tarjeta.dataset.estado = nuevoEstado;


            // Actualiza las clases CSS del indicador visual del pedido.
            // La clase se obtiene del objeto CLASES_CSS_ESTADO.
            // Esto permite cambiar su apariencia según el nuevo estado.
            badge.className =
                `badge-estado estado-${CLASES_CSS_ESTADO[nuevoEstado]}`;


            // Busca el elemento interno encargado de mostrar
            // el nombre del estado dentro del indicador visual.
            // Actualiza el texto utilizando el nombre enviado por Django.
            // Si el servidor no proporciona ese valor,
            // utiliza la etiqueta definida en ETIQUETAS_ESTADO.
            badge.querySelector(".estado-texto").textContent =
                resultado.estado_display || ETIQUETAS_ESTADO[nuevoEstado];


            // Actualiza las estadísticas generales para reflejar
            // el cambio de estado realizado en el pedido.
            recalcularEstadisticas();


            // Vuelve a aplicar los filtros para comprobar
            // si el pedido debe seguir visible con el nuevo estado.
            aplicarFiltros();


            // Comprueba que exista el elemento de mensajes.
            if (mensaje) {

                // Informa que el estado del pedido se actualizó correctamente.
                mensaje.textContent = "El estado se actualizó correctamente.";

                // Asigna las clases CSS correspondientes
                // al mensaje de confirmación.
                mensaje.className = "pedido-mensaje mensaje-exito";
            }


        } catch (error) {

            // Si ocurre un error durante la solicitud,
            // devuelve el selector al estado que tenía anteriormente.
            selectElement.value = estadoAnterior;


            // Comprueba que exista el elemento de mensajes.
            if (mensaje) {

                // Muestra el mensaje de error recibido.
                // Si no existe uno específico, utiliza un mensaje predeterminado.
                mensaje.textContent =
                    error.message || "No se pudo actualizar el pedido.";

                // Asigna las clases CSS para mostrar el mensaje de error.
                mensaje.className = "pedido-mensaje mensaje-error";
            }


            // Registra los detalles del error en la consola del navegador.
            // Esto facilita identificar y solucionar problemas
            // durante el proceso de actualización.
            console.error("Error al actualizar el pedido:", error);


        } finally {

            // Este bloque se ejecuta siempre, independientemente
            // de si la solicitud terminó correctamente o presentó un error.

            // Habilita nuevamente el selector de estados.
            selectElement.disabled = false;

            // Elimina la clase visual que indica que el pedido
            // se encuentra en proceso de actualización.
            tarjeta.classList.remove("pedido-actualizando");
        }
    };



    /* =========================================
        INICIALIZACIÓN DEL SISTEMA
    ========================================= */

    // Calcula los subtotales de los productos
    // cuando se carga la interfaz del empleado.
    calcularSubtotales();

    // Calcula las estadísticas generales de todos los pedidos.
    recalcularEstadisticas();

    // Aplica inicialmente los filtros para mostrar
    // los pedidos que coincidan con los valores predeterminados.

    aplicarFiltros();

})();
