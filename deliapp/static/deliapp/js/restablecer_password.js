document.querySelectorAll(".reset-toggle").forEach(function(button) {
    button.addEventListener("click", function() {
        const targetId = this.getAttribute("data-target");
        const field = document.getElementById(targetId);

        if (!field) return;

        const showPassword = field.type === "password";

        field.type = showPassword ? "text" : "password";
        this.textContent = showPassword ? "Ocultar" : "Mostrar";
        this.setAttribute("aria-pressed", String(showPassword));
        this.setAttribute(
            "aria-label",
            showPassword ? "Ocultar contraseña" : "Mostrar contraseña"
        );
    });
});