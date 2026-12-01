(() => {

    'use strict';

    const searchInput = document.getElementById('product-search');
    const rows = document.querySelectorAll('#product-table tr');
    const noResults = document.getElementById('no-results');
    const visibleCount = document.getElementById('visible-count');
    const clearButton = document.getElementById('clear-search');

    if (!searchInput) {
        return;
    }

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

    searchInput.addEventListener('input', filterProducts);

    if (clearButton) {

        clearButton.addEventListener('click', () => {

            searchInput.value = '';

            filterProducts();

            searchInput.focus();

        });

    }

})();
