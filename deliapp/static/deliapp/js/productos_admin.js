/**
 * ============================================================================
 * MÓDULO DE BÚSQUEDA Y FILTRADO DE PRODUCTOS EN TABLA
 * ============================================================================
 * Encapsula la lógica de filtrado en tiempo real para la tabla de administración
 * de productos dentro de una IIFE (Expresión de Función Ejecutada
 * Inmediatamente) para mantener el ámbito global limpio.
 *
 * Funcionalidades principales:
 * - Filtra filas `<tr>` de `#product-table` según `data-name` y `data-description`.
 * - Actualiza el contador de productos visibles (`#visible-count`).
 * - Muestra u oculta el mensaje de estado vacío (`#no-results`).
 * - Permite limpiar la búsqueda con un clic y devolver el foco al buscador.
 */
(() => {
    'use strict';

    // ========================================================================
    // 1. REFERENCIAS A ELEMENTOS DEL DOM
    // ========================================================================

    /** @type {HTMLInputElement|null} Campo de texto del buscador */
    const searchInput = document.getElementById('product-search');

    /** @type {NodeListOf<HTMLTableRowElement>} Filas de productos en la tabla */
    const rows = document.querySelectorAll('#product-table tr');

    /** @type {HTMLElement|null} Contenedor de aviso cuando no hay coincidencias */
    const noResults = document.getElementById('no-results');

    /** @type {HTMLElement|null} Etiqueta numérica con la cantidad de filas visibles */
    const visibleCount = document.getElementById('visible-count');

    /** @type {HTMLButtonElement|null} Botón para limpiar el texto del buscador */
    const clearButton = document.getElementById('clear-search');

    // Si el campo de búsqueda no existe en la vista actual, detiene la ejecución
    if (!searchInput) {
        return;
    }

    // ========================================================================
    // 2. LÓGICA DE FILTRADO EN TIEMPO REAL
    // ========================================================================

    /**
     * Evalúa cada fila de la tabla comparando el texto ingresado en `searchInput`
     * contra los atributos `data-name` y `data-description`. Oculta las filas que
     * no coinciden y sincroniza el contador y el mensaje de sin resultados.
     */
    function filterProducts() {
        const query = searchInput.value
            .trim()
            .toLocaleLowerCase('es');

        let visible = 0;

        rows.forEach(row => {
            const name = row.dataset.name || '';
            const description = row.dataset.description || '';

            const matches = (
                name.includes(query) ||
                description.includes(query)
            );

            row.hidden = !matches;

            if (matches) {
                visible++;
            }
        });

        if (visibleCount) {
            visibleCount.textContent = visible;
        }

        if (noResults) {
            noResults.hidden = visible !== 0;
        }
    }

    // ========================================================================
    // 3. REGISTRO DE EVENTOS DE INTERFAZ
    // ========================================================================

    // Ejecuta el filtrado cada vez que el usuario escribe o borra en el buscador
    searchInput.addEventListener('input', filterProducts);

    // Restablece el buscador, muestra todos los productos y devuelve el foco
    if (clearButton) {
        clearButton.addEventListener('click', () => {
            searchInput.value = '';

            filterProducts();

            searchInput.focus();
        });
    }

})();