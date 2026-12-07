
// (IIFE).
// Permite ejecutar todo el código inmediatamente sin necesidad
// de llamar manualmente a una función.
(() => {

    // Obtiene el contenedor HTML donde se agregan las filas de productos que forman parte del pedido.
    const lista = document.getElementById("listaItemsEditables");

    // Obtiene el botón que permite agregar una nueva línea de producto al pedido.
    const btnAgregar = document.getElementById("btnAgregarLinea");

    // Obtiene la plantilla HTML que contiene la estructura
    // de una nueva fila de producto.
    const tpl = document.getElementById("templateNuevaLinea");

    // Obtiene el contenedor donde se muestran dinámicamente
    // los productos seleccionados en el resumen del pedido.
    const resumenProductos = document.getElementById("resumenProductosLive");

    // Obtiene el elemento donde se muestra el valor total
    // de todos los productos agregados al pedido.
    const resumenTotal = document.getElementById("resumenTotalLive");


    // Obtiene el campo donde el usuario escribe su número de teléfono.
    const inputTel = document.getElementById("telefono");

    // Obtiene el campo donde el usuario escribe su dirección.
    const inputDir = document.getElementById("direccion");

    // Obtiene el elemento donde se muestra el teléfono
    // en el resumen del pedido.
    const resumenTel = document.getElementById("resumenTelefono");

    // Obtiene el elemento donde se muestra la dirección
    // en el resumen del pedido.
    const resumenDir = document.getElementById("resumenDireccion");


    // Crea un objeto para dar formato a los valores monetarios.
    // Utiliza la configuración regional de Colombia (es-CO)
    // y la moneda colombiana (COP).
    // maximumFractionDigits: 0 evita mostrar decimales.
    const formatoCOP = new Intl.NumberFormat("es-CO", {
        style: "currency",
        currency: "COP",
        maximumFractionDigits: 0
    });


    // Escucha los cambios que realiza el usuario en el campo de teléfono.
    // El evento input se ejecuta cada vez que cambia su contenido.
    inputTel?.addEventListener("input", () => {

        // Actualiza el teléfono mostrado en el resumen.
        // trim() elimina los espacios al principio y al final.
        // Si el campo está vacío, muestra "Sin teléfono".
        resumenTel.textContent = inputTel.value.trim() || "Sin teléfono";

    });


    // Escucha los cambios realizados en el campo de dirección.
    inputDir?.addEventListener("input", () => {

        // Actualiza la dirección mostrada en el resumen.
        // Si no hay información escrita, muestra "Sin dirección".
        resumenDir.textContent = inputDir.value.trim() || "Sin dirección";

    });


    // Función encargada de calcular los subtotales
    // y el valor total de todos los productos del pedido.
    function recalcular() {

        // Busca todas las filas de productos que existen actualmente
        // dentro del contenedor y las convierte en un arreglo.
        const filas = Array.from(lista.querySelectorAll(".item-editable-row"));

        // Inicializa el acumulador del valor total del pedido.
        let totalGeneral = 0;

        // Limpia el resumen anterior para volver a construirlo
        // con la información actualizada de los productos.
        resumenProductos.innerHTML = "";


        // Recorre cada fila de producto para calcular sus valores.
        // index representa la posición de cada producto en el arreglo.
        filas.forEach((fila, index) => {

            // Obtiene el selector donde se elige el producto.
            const select = fila.querySelector(".select-producto-item");

            // Obtiene el campo donde se establece la cantidad del producto.
            const inputCant = fila.querySelector(".input-cantidad-item");

            // Obtiene el elemento donde se muestra el subtotal
            // correspondiente a esta fila.
            const spanSub = fila.querySelector(".item-subtotal-live");


            // Obtiene la opción actualmente seleccionada
            // dentro del selector de productos.
            const opt = select.options[select.selectedIndex];


            // Obtiene el precio original del producto desde su atributo data-precio.
            // String() convierte el valor en texto.
            // replace() reemplaza una coma por un punto para permitir
            // la conversión correcta de números decimales.
            // Number() convierte el resultado en número.
            // Si el valor no es válido o está vacío, utiliza cero.
            const precioBase = Number(
                String(opt?.dataset.precio || "0").replace(",", ".")
            ) || 0;


            // Obtiene el porcentaje de descuento del producto
            // desde el atributo personalizado data-descuento.
            // Si no existe un descuento, se establece en cero.
            const descuento = Number(
                String(opt?.dataset.descuento || "0").replace(",", ".")
            ) || 0;


            // Calcula el precio final del producto después de aplicar
            // el porcentaje de descuento correspondiente.
            // Math.round() redondea el resultado al número entero más cercano.
            const precioFinal = Math.round(
                precioBase * (1 - descuento / 100)
            );


            // Obtiene la cantidad seleccionada por el usuario.
            // Si el campo está vacío, utiliza cero.
            // Math.max() evita que la cantidad calculada sea negativa.
            const cant = Math.max(0, Number(inputCant.value || 0));


            // Calcula el subtotal multiplicando el precio final
            // del producto por la cantidad seleccionada.
            const subtotal = precioFinal * cant;


            // Suma el subtotal actual al total general del pedido.
            totalGeneral += subtotal;


            // Muestra el subtotal de esta fila con formato de pesos colombianos.
            spanSub.textContent = formatoCOP.format(subtotal);


            // Obtiene el nombre del producto seleccionado.
            // split("($") separa el nombre de cualquier información
            // adicional de precio que aparezca después de ese texto.
            // trim() elimina los espacios sobrantes.
            const nombreLimpio = (opt?.textContent || "").split("($")[0].trim();


            // Genera un número de identificación visual para cada producto.
            // index + 1 permite comenzar desde 1.
            // padStart(2, "0") agrega un cero al principio
            // cuando el número tiene solamente una cifra.
            // Ejemplo: 01, 02, 03...
            const idxStr = String(index + 1).padStart(2, "0");


            // Crea dinámicamente un nuevo elemento HTML <div>
            // que representará un producto dentro del resumen.
            const itemResumen = document.createElement("div");

            // Asigna la clase CSS producto al elemento creado
            // para permitir aplicar sus estilos visuales.
            itemResumen.className = "producto";


            // Construye el contenido HTML del producto que aparecerá
            // en el resumen del pedido.
            itemResumen.innerHTML = `
                <div class="producto-info">
                    <span class="producto-index">${idxStr}</span>
                    <div>
                        <strong>${nombreLimpio}</strong>
                        <span>Cant: ${cant} × ${formatoCOP.format(precioFinal)}</span>
                    </div>
                </div>
                <strong>${formatoCOP.format(subtotal)}</strong>
            `;


            // Agrega el producto creado al contenedor del resumen.
            resumenProductos.appendChild(itemResumen);

        });


        // Actualiza el valor total del pedido en pantalla
        // utilizando el formato monetario de Colombia.
        resumenTotal.textContent = formatoCOP.format(totalGeneral);

    }


    // Función encargada de asociar los eventos necesarios
    // a cada fila de producto, tanto a las existentes como a las nuevas.
    function enlazarFila(fila) {

        // Detecta cuando el usuario cambia el producto seleccionado.
        // Al producirse el cambio, ejecuta nuevamente los cálculos.
        fila.querySelector(".select-producto-item")
            ?.addEventListener("change", recalcular);


        // Detecta cuando el usuario modifica la cantidad del producto.
        // Cada modificación actualiza los subtotales y el total general.
        fila.querySelector(".input-cantidad-item")
            ?.addEventListener("input", recalcular);


        // Detecta cuando el usuario presiona el botón
        // para quitar una fila de producto del pedido.
        fila.querySelector(".btn-quitar-item")
            ?.addEventListener("click", () => {

                // Comprueba cuántas filas de productos existen actualmente.
                // El pedido debe conservar al menos un producto.
                if (lista.querySelectorAll(".item-editable-row").length <= 1) {

                    // Muestra una alerta informando que no se puede
                    // eliminar el último producto del pedido.
                    alert("El pedido debe tener al menos un producto.");

                    // Detiene la ejecución para evitar eliminar la última fila.
                    return;
                }


                // Elimina del documento HTML la fila seleccionada.
                fila.remove();


                // Vuelve a calcular los valores del pedido
                // después de eliminar el producto.
                recalcular();

            });

    }


    // Busca todas las filas de productos que ya existen al cargar
    // el código y les asigna los eventos correspondientes.
    lista.querySelectorAll(".item-editable-row").forEach(enlazarFila);


    // Agrega un evento click al botón para añadir productos.
    // El operador ?. comprueba que el botón exista antes de asignarle el evento.
    btnAgregar?.addEventListener("click", () => {

        // Obtiene el primer elemento HTML de la plantilla
        // y crea una copia independiente de su estructura.
        // cloneNode(true) copia también todos sus elementos internos.
        const clon = tpl.content.firstElementChild.cloneNode(true);


        // Inserta la nueva fila de producto dentro del contenedor principal.
        lista.appendChild(clon);


        // Asigna los eventos de cambio, cantidad y eliminación
        // a la nueva fila que acaba de crearse.
        enlazarFila(clon);


        // Actualiza el resumen y los valores del pedido.
        recalcular();

    });


    // Ejecuta los cálculos una primera vez al iniciar el código.
    // Esto permite mostrar correctamente los productos,
    // subtotales y total general desde el principio.
    recalcular();

})();
