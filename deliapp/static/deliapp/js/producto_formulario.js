// Este código se encarga de manejar la vista
//  previa de la imagen seleccionada en el formulario de producto.
//document.addEventListener('DOMContentLoaded', function () {sirve 
// para esperar a que el DOM esté completamente cargado antes de ejecutar
//  el código
document.addEventListener('DOMContentLoaded', function () {
    const imageInput = document.getElementById('id_imagen_archivo');
    const imagePreview = document.getElementById('image-preview');

    //let previousImageUrl = null; sirve para almacenar la URL
    // temporal de la imagen seleccionada previamente
    let previousImageUrl = null;

    //if (!imageInput || !imagePreview) { sirve para verificar si los
    // elementos del DOM existen antes de continuar con la ejecución del
    //  código
    if (!imageInput || !imagePreview) {
        return;
    }
    // Si hay una imagen previamente cargada, mostrarla en el preview
    //imageInput.addEventListener('change', function () { sirve para 
    // mostrar la imagen seleccionada en el preview
    imageInput.addEventListener('change', function () {
        //const file = this.files[0]; // 
        // obtiene el primer archivo seleccionado 
        const file = this.files && this.files[0];

        //if (!file) { sirve para verificar si se seleccionó un archivo
        if (!file) {
            return;
        }

        //if (!file.type.startsWith('image/')) { 
        // sirve para verificar si el archivo seleccionado es una imagen
        if (!file.type.startsWith('image/')) {
            alert('Selecciona un archivo de imagen válido.');
            //this.value = ''; sirve para limpiar el input de archivo
            this.value = '';
            return;
        }

        //if (file.size > 5 * 1024 * 1024) { 
        // sirve para verificar si el tamaño del archivo seleccionado 
        // es mayor a 5 MB
        if (file.size > 5 * 1024 * 1024) {
            alert('La imagen no puede superar los 5 MB.');
            //this.value = ''; sirve para limpiar el input de archivo
            this.value = '';
            return;
        }

        //if (previousImageUrl) { sirve para liberar la URL del objeto
        if (previousImageUrl) {
            //URL.revokeObjectURL(previousImageUrl); sirve para liberar 
            // la URL del objeto
            URL.revokeObjectURL(previousImageUrl);
        }

        //previousImageUrl = URL.createObjectURL(file); sirve para crear
        // una URL temporal para el archivo seleccionado y asignarla a 
        // la variable previousImageUrl
        previousImageUrl = URL.createObjectURL(file);
        //imagePreview.src = previousImageUrl; sirve para mostrar la imagen
        // seleccionada en el preview
        imagePreview.src = previousImageUrl;
    });

    //window.addEventListener('beforeunload', function () { sirve para 
    // liberar la URL del objeto cuando se abandona la página
    window.addEventListener('beforeunload', function () {
        //if (previousImageUrl) { sirve para verificar si hay una URL
        if (previousImageUrl) {
            //URL.revokeObjectURL(previousImageUrl); sirve para liberar 
            // la URL
            // del objeto
            URL.revokeObjectURL(previousImageUrl);
        }
    });
});