document.addEventListener('DOMContentLoaded', function () {
    /* =========================================
        CAMBIO DE TEMA EXCLUSIVO DEL ADMIN
    ========================================= */

    const toggle = document.getElementById('adminThemeToggle');
    const label = document.getElementById('adminThemeLabel');
    const root = document.documentElement;

    function actualizarBoton(tema) {
        const esOscuro = tema === 'dark';

        if (!toggle || !label) return;

        toggle.setAttribute('aria-pressed', String(esOscuro));
        toggle.setAttribute(
            'aria-label',
            esOscuro ? 'Activar modo día' : 'Activar modo noche'
        );

        label.textContent = esOscuro ? 'Modo día' : 'Modo noche';
    }

    function aplicarTema(tema, guardar = true) {
        root.dataset.theme = tema;
        actualizarBoton(tema);

        if (guardar) {
            try {
                localStorage.setItem('deli-admin-tema', tema);
            } catch (error) {
                // El tema permanece activo durante la visita.
            }
        }
    }

    aplicarTema(
        root.dataset.theme === 'dark' ? 'dark' : 'light',
        false
    );

    if (toggle) {
        toggle.addEventListener('click', function () {
            const nuevoTema =
                root.dataset.theme === 'dark' ? 'light' : 'dark';

            toggle.classList.add('is-animating');
            aplicarTema(nuevoTema);

            window.setTimeout(function () {
                toggle.classList.remove('is-animating');
            }, 550);
        });
    }

    /* =========================================
        ANIMACIÓN DE SECCIONES
    ========================================= */

    const elements = document.querySelectorAll('.reveal');

    if ('IntersectionObserver' in window) {
        const observer = new IntersectionObserver((entries) => {
            entries.forEach((entry) => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('visible');
                    observer.unobserve(entry.target);
                }
            });
        }, {
            threshold: 0.08,
            rootMargin: '0px 0px -35px 0px'
        });

        elements.forEach((element) => observer.observe(element));
    } else {
        elements.forEach((element) => element.classList.add('visible'));
    }

    /* =========================================
        ANIMACIÓN DE GRÁFICAS
    ========================================= */

    const bars = document.querySelectorAll('.chart-bar');

    bars.forEach((bar, index) => {
        const finalHeight = bar.style.height;
        bar.style.height = '0';

        window.setTimeout(() => {
            bar.style.height = finalHeight;
        }, 250 + (index * 100));
    });

    const progressBars = document.querySelectorAll('.state-progress-fill');

    progressBars.forEach((bar, index) => {
        const finalWidth = bar.style.width;
        bar.style.width = '0';

        window.setTimeout(() => {
            bar.style.width = finalWidth;
        }, 350 + (index * 120));
    });
});