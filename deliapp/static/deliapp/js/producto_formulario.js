document.addEventListener('DOMContentLoaded', function () {
    const imageInput = document.getElementById('id_imagen_archivo');
    const imagePreview = document.getElementById('image-preview');

    let previousImageUrl = null;

    if (!imageInput || !imagePreview) {
        return;
    }

    imageInput.addEventListener('change', function () {
        const file = this.files && this.files[0];

        if (!file) {
            return;
        }

        if (!file.type.startsWith('image/')) {
            alert('Selecciona un archivo de imagen válido.');
            this.value = '';
            return;
        }

        if (file.size > 5 * 1024 * 1024) {
            alert('La imagen no puede superar los 5 MB.');
            this.value = '';
            return;
        }

        if (previousImageUrl) {
            URL.revokeObjectURL(previousImageUrl);
        }

        previousImageUrl = URL.createObjectURL(file);
        imagePreview.src = previousImageUrl;
    });

    window.addEventListener('beforeunload', function () {
        if (previousImageUrl) {
            URL.revokeObjectURL(previousImageUrl);
        }
    });
});