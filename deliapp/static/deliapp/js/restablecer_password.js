/**
 * ============================================================================
 * CONTROL DE VISIBILIDAD DE CONTRASEÑA (RECUPERACIÓN / RESTABLECIMIENTO)
 * ============================================================================
 * Vincula eventos de clic a todos los botones con la clase `.reset-toggle`
 * para alternar la visualización de los campos de contraseña asociados mediante
 * su atributo `data-target`, actualizando tanto el texto del botón como sus
 * atributos de accesibilidad ARIA.
 */

// Selecciona todos los botones de alternancia en la vista de restablecimiento
document.querySelectorAll(".reset-toggle").forEach(function (button) {
    /**
     * Manejador de clic que alterna el tipo del input entre `"password"` y `"text"`.
     */
    button.addEventListener("click", function () {
        // Obtiene el ID del campo objetivo desde el atributo data-target del botón
        const targetId = this.getAttribute("data-target");
        const field = document.getElementById(targetId);

        // Si el campo no existe en el DOM, detiene la ejecución de forma segura
        if (!field) return;

        // Determina si la contraseña está oculta actualmente para proceder a mostrarla
        const showPassword = field.type === "password";

        // Cambia el tipo de entrada para mostrar u ocultar los caracteres
        field.type = showPassword ? "text" : "password";

        // Actualiza la etiqueta visible del botón
        this.textContent = showPassword ? "Ocultar" : "Mostrar";

        // Actualiza los atributos ARIA para lectores de pantalla
        this.setAttribute("aria-pressed", String(showPassword));
        this.setAttribute(
            "aria-label",
            showPassword ? "Ocultar contraseña" : "Mostrar contraseña"
        );
    });
});