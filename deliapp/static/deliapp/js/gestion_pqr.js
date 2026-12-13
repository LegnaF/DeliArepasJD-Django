
//"use strict" activa el modo estricto de JavaScript, 
// que ayuda a detectar errores y malas prácticas.
"use strict";

/*
=========================================================
SISTEMA DE GESTIÓN DE PQR - DELI AREPAS JD
=========================================================

Este archivo controla las interacciones de la página
de administración de Peticiones, Quejas y Reclamos (PQR).

FUNCIONALIDADES:
1. Configurar los límites de las respuestas.
2. Obtener el token CSRF de Django.
3. Mostrar notificaciones al usuario.
4. Actualizar el listado de solicitudes.
5. Contar los caracteres de las respuestas.
6. Enviar respuestas mediante solicitudes AJAX.
7. Eliminar solicitudes PQR.
8. Inicializar los contadores al cargar la página.

IMPORTANTE:
- Django procesa y almacena la información.
- JavaScript permite realizar las acciones sin recargar
  inmediatamente toda la página.
- Las validaciones del navegador complementan las
  validaciones del servidor, pero no las reemplazan.
*/


// =====================================================
// 1. CONFIGURACIÓN GENERAL
// =====================================================

/*
Estas constantes establecen los límites de caracteres
permitidos para las respuestas de las PQR.

const declara valores que no se pueden reasignar.

RESPUESTA_MINIMA:
Cantidad mínima de caracteres que debe tener una respuesta.

RESPUESTA_MAXIMA:
Cantidad máxima de caracteres permitidos.

Estos valores deben coincidir con las reglas establecidas
en el modelo pqr de Django.
*/

const RESPUESTA_MINIMA = 10;
const RESPUESTA_MAXIMA = 200;


// =====================================================
// 2. OBTENER TOKEN CSRF
// =====================================================

/*
Esta función obtiene el token CSRF que utiliza Django
para proteger las solicitudes que modifican información.

El token evita que sitios externos puedan realizar
acciones no autorizadas utilizando la sesión del usuario.

Primero busca el token en un campo del formulario.
Si no lo encuentra, intenta obtenerlo desde las cookies.

Devuelve:
- El token CSRF cuando lo encuentra.
- Una cadena vacía cuando no está disponible.
*/

function obtenerCSRF() {

    // Busca el campo oculto que Django genera en los formularios.
    const campo = document.querySelector(
        'input[name="csrfmiddlewaretoken"]'
    );

    // Si existe el campo y contiene un valor, devuelve el token.
    if (campo && campo.value) {
        return campo.value;
    }

    // Obtiene todas las cookies almacenadas en el navegador.
    const cookies = document.cookie.split(";");

    // Recorre las cookies para encontrar la correspondiente a Django.
    for (let cookie of cookies) {

        // Elimina los espacios sobrantes de cada cookie.
        cookie = cookie.trim();

        // Comprueba si la cookie comienza con csrftoken=.
        if (cookie.startsWith("csrftoken=")) {

            // Extrae y decodifica el valor del token.
            return decodeURIComponent(
                cookie.substring("csrftoken=".length)
            );
        }
    }

    // Si no encuentra el token, devuelve una cadena vacía.
    return "";
}


// =====================================================
// 3. MOSTRAR NOTIFICACIONES
// =====================================================

/*
Esta función muestra mensajes en la página para informar
al administrador sobre el resultado de una operación.

Parámetros:
- mensaje: texto que se desea mostrar.
- tipo: categoría visual de la notificación.

Tipos utilizados:
- success: operación realizada correctamente.
- error: ocurrió un problema.
- warning: operación realizada con alguna advertencia.

El elemento HTML debe tener el identificador:
pqr-notification.

textContent muestra el mensaje como texto seguro,
sin interpretar contenido HTML.
*/

function mostrarNotificacion(
    mensaje,
    tipo = "success"
) {

    // Busca el contenedor de notificaciones en el HTML.
    const elemento = document.getElementById(
        "pqr-notification"
    );

    // Si no existe el elemento, termina la función.
    if (!elemento) return;

    // Coloca el mensaje dentro del elemento.
    elemento.textContent = mensaje;

    // Asigna las clases CSS según el tipo de notificación.
    elemento.className =
        "pqr-notification pqr-notification-" + tipo;

    // Hace visible el elemento.
    elemento.hidden = false;

    // Desplaza la página hasta la notificación.
    elemento.scrollIntoView({
        behavior: "smooth",
        block: "nearest"
    });
}


// =====================================================
// 4. ACTUALIZAR LISTADO DE PQR
// =====================================================

/*
Esta función permite actualizar el listado de solicitudes.

Busca el botón de actualización y:
1. Lo deshabilita para evitar varios clics.
2. Agrega una clase CSS de carga.
3. Cambia el texto del botón.
4. Recarga la página para consultar nuevamente
   la información almacenada en Django.

El botón debe tener el identificador:
btn-refresh-pqr.
*/

function actualizarLista() {

    // Busca el botón encargado de actualizar el listado.
    const boton = document.getElementById(
        "btn-refresh-pqr"
    );

    // Comprueba que el botón exista.
    if (boton) {

        // Evita que se presione nuevamente.
        boton.disabled = true;

        // Agrega la clase visual de carga.
        boton.classList.add("is-loading");

        // Informa que la actualización está en proceso.
        boton.textContent = "Actualizando...";
    }

    // Recarga la página y obtiene nuevamente los datos del servidor.
    window.location.reload();
}


// =====================================================
// 5. CONTADOR DE CARACTERES DE LAS RESPUESTAS
// =====================================================

/*
Esta función actualiza el contador de caracteres
de cada campo donde el administrador escribe una respuesta.

Parámetro:
- textarea: campo de texto que contiene la respuesta.

El contador muestra:
caracteres escritos / máximo permitido.

También modifica las clases CSS según la longitud:

- Advertencia: cuando se alcanzan 180 caracteres.
- Error: cuando se superan los 200 caracteres
  o cuando hay texto, pero tiene menos de 10 caracteres.

Identificadores utilizados:
- Campo: respuesta-ID.
- Contador: contador-ID.

Ejemplo:
respuesta-5
contador-5.
*/

function actualizarContador(textarea) {

    // Comprueba que se haya recibido un campo de texto.
    if (!textarea) return;

    // Obtiene el identificador de la solicitud.
    // Elimina el texto "respuesta-" del ID del campo.
    const id = textarea.id.replace(
        "respuesta-",
        ""
    );

    // Busca el contador correspondiente a esa solicitud.
    const contador = document.getElementById(
        "contador-" + id
    );

    // Si el contador no existe, termina la función.
    if (!contador) return;

    // Obtiene la cantidad de caracteres escritos.
    const cantidad = textarea.value.length;

    // Actualiza el texto del contador.
    contador.textContent =
        cantidad + " / " + RESPUESTA_MAXIMA;

    // Activa la advertencia cuando se alcanzan 180 caracteres.
    // La advertencia permanece activa hasta el máximo permitido.
    contador.classList.toggle(
        //contador.classList.toggle agrega o quita la clase CSS
        // según la condición que se cumpla.
        //cantidad >= 180 && cantidad <= RESPUESTA_MAXIMA 
        "pqr-counter-warning",
        cantidad >= 180 &&
        cantidad <= RESPUESTA_MAXIMA
    );

    // Activa el estado de error si:
    // - Se superan los 200 caracteres.
    // - Se escriben entre 1 y 9 caracteres.
    contador.classList.toggle(
        "pqr-counter-error",
        cantidad > RESPUESTA_MAXIMA ||
        (
            cantidad > 0 &&
            cantidad < RESPUESTA_MINIMA
        )
    );
}


// =====================================================
// 6. ENVIAR RESPUESTA DE UNA PQR
// =====================================================

/*
Esta función envía la respuesta escrita por un administrador
o empleado al servidor de Django.

Parámetros:
- event: evento que se produce al enviar el formulario.
- formulario: formulario HTML que contiene la respuesta.

PROCESO:
1. Evita el envío tradicional del formulario.
2. Obtiene el campo de respuesta y el botón.
3. Comprueba que exista la URL de envío.
4. Valida que la respuesta no esté vacía.
5. Comprueba los límites de caracteres.
6. Obtiene el token CSRF.
7. Deshabilita temporalmente los controles.
8. Envía los datos mediante fetch().
9. Comprueba la respuesta del servidor.
10. Muestra una notificación.
11. Actualiza la página cuando la operación finaliza.

El formulario debe contener:
- textarea con name="respuesta".
- Botón con clase pqr-submit-btn.
- Atributo data-url con la dirección de la vista Django.

El servidor debe devolver una respuesta JSON.
*/

async function enviarRespuesta(event, formulario) {

    // Evita que el formulario se envíe de manera tradicional.
    event.preventDefault();

    // Busca el campo donde se escribe la respuesta.
    const textarea = formulario.querySelector(
        "textarea[name='respuesta']"
    );

    // Busca el botón que envía la respuesta.
    const boton = formulario.querySelector(
        ".pqr-submit-btn"
    );

    // Comprueba que ambos elementos existan.
    if (!textarea || !boton) {

        mostrarNotificacion(
            "No se encontró el campo o el botón de respuesta.",
            "error"
        );

        return;
    }

    // Busca el elemento span que contiene el texto del botón.
    const textoBoton = boton.querySelector("span");

    // Obtiene la respuesta y elimina espacios exteriores.
    const respuesta = textarea.value.trim();

    // Obtiene la dirección de la vista Django desde data-url.
    const url = formulario.dataset.url;

    // Guarda el texto original del botón para restaurarlo si ocurre un error.
    const textoOriginal = textoBoton
        ? textoBoton.textContent.trim()
        : "Enviar respuesta";

    // -------------------------------------------------
    // VALIDACIÓN DE LA URL
    // -------------------------------------------------

    // Comprueba que el formulario tenga una dirección de envío.
    if (!url) {

        mostrarNotificacion(
            "No se encontró la dirección para enviar la respuesta.",
            "error"
        );

        return;
    }

    // -------------------------------------------------
    // VALIDACIÓN DE CAMPO VACÍO
    // -------------------------------------------------

    // Impide enviar una respuesta sin contenido.
    if (!respuesta) {

        mostrarNotificacion(
            "Debes escribir una respuesta antes de enviarla.",
            "error"
        );

        // Coloca el cursor en el campo para corregirlo.
        textarea.focus();

        return;
    }

    // -------------------------------------------------
    // VALIDACIÓN DE LONGITUD MÍNIMA
    // -------------------------------------------------

    // Comprueba que la respuesta tenga al menos 10 caracteres.
    if (respuesta.length < RESPUESTA_MINIMA) {

        mostrarNotificacion(
            "La respuesta debe tener mínimo 10 caracteres.",
            "error"
        );

        //textarea.focus() coloca el 
        // cursor en el campo para que el usuario pueda corregirlo.
        textarea.focus();

        return;
    }

    // -------------------------------------------------
    // VALIDACIÓN DE LONGITUD MÁXIMA
    // -------------------------------------------------

    // Comprueba que la respuesta no supere los 200 caracteres.
    if (respuesta.length > RESPUESTA_MAXIMA) {

        mostrarNotificacion(
            "La respuesta no puede superar los 200 caracteres.",
            "error"
        );

        textarea.focus();

        return;
    }

    // -------------------------------------------------
    // VALIDACIÓN DEL TOKEN CSRF
    // -------------------------------------------------

    // Obtiene el token de seguridad de Django.
    const csrfToken = obtenerCSRF();

    // Si no existe, no permite realizar la solicitud.
    if (!csrfToken) {

        mostrarNotificacion(
            "No se encontró el token de seguridad. Recarga la página.",
            "error"
        );

        return;
    }

    // -------------------------------------------------
    // BLOQUEO TEMPORAL DE LOS CONTROLES
    // -------------------------------------------------

    // Evita que el administrador envíe varias respuestas al mismo tiempo.
    boton.disabled = true;
    textarea.disabled = true;

    // Cambia el texto del botón para informar que se está guardando.
    if (textoBoton) {
        textoBoton.textContent = "Guardando respuesta...";
    }

    // -------------------------------------------------
    // ENVÍO DE DATOS AL SERVIDOR
    // -------------------------------------------------

    try {

        // fetch() realiza una solicitud HTTP a la vista de Django.
        const response = await fetch(url, {

            // POST indica que se enviarán datos al servidor.
            method: "POST",

            // Encabezados que describen el contenido y la seguridad.
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken,
                "X-Requested-With": "XMLHttpRequest"
            },

            // JSON.stringify convierte el objeto JavaScript en JSON.
            body: JSON.stringify({
                respuesta: respuesta
            })

        });

        // Obtiene el tipo de contenido de la respuesta del servidor.
        const contentType =
            response.headers.get("content-type") || "";

        // Comprueba que Django haya respondido con JSON.
        if (!contentType.includes("application/json")) {

            throw new Error(
                "El servidor no devolvió JSON. "
                + "Comprueba que tu sesión siga activa "
                + "y que tengas permisos."
            );
        }

        // Convierte la respuesta JSON en un objeto JavaScript.
        // const data contiene la información devuelta por Django,
        // incluyendo el estado de la operación y mensajes.
        //await sirve para esperar a que la promesa
        //  se resuelva antes de continuar.
        const data = await response.json();

        // Comprueba que la solicitud haya sido exitosa
        // y que Django haya informado el estado success.
        if (!response.ok || data.status !== "success") {

            throw new Error(
                data.error ||
                data.message ||
                "No fue posible registrar la respuesta."
            );
        }

        // -------------------------------------------------
        // NOTIFICACIÓN DE RESULTADO
        // -------------------------------------------------

        // Muestra el mensaje devuelto por Django.
        // Si no se envió el correo, muestra una advertencia.
        mostrarNotificacion(
            data.message ||
            "Respuesta registrada correctamente.",
            data.correo_enviado === false
                ? "warning"
                : "success"
        );

        // -------------------------------------------------
        // ACTUALIZACIÓN DE LA PÁGINA
        // -------------------------------------------------

        // Espera 1.2 segundos y recarga el listado.
        // Así se muestran la respuesta y las estadísticas actualizadas.
        window.setTimeout(() => {

            window.location.reload();

        }, 1200);

    } catch (error) {

        // -------------------------------------------------
        // MANEJO DE ERRORES
        // -------------------------------------------------

        // Muestra el error recibido o un mensaje general.
        mostrarNotificacion(
            error.message ||
            "Ocurrió un error al enviar la respuesta.",
            "error"
        );

        // Reactiva los controles para permitir otro intento.
        boton.disabled = false;
        textarea.disabled = false;

        // Recupera el texto original del botón.
        if (textoBoton) {
            textoBoton.textContent = textoOriginal;
        }
    }
}


// =====================================================
// 7. ELIMINAR SOLICITUD PQR
// =====================================================

/*
Esta función elimina una solicitud PQR mediante una petición DELETE.

Parámetro:
- id: identificador de la PQR que se desea eliminar.

PROCESO:
1. Solicita confirmación al administrador.
2. Busca la tarjeta de la PQR.
3. Obtiene la URL de eliminación.
4. Obtiene el token CSRF.
5. Envía una petición DELETE a Django.
6. Comprueba la respuesta del servidor.
7. Elimina visualmente la tarjeta.
8. Muestra una notificación.
9. Recarga la página para actualizar los datos.

ELEMENTOS HTML:
- Tarjeta: pqr-card-ID.
- Botón: pqr-delete-btn.
- URL: atributo data-url del botón.

La vista de Django debe aceptar el método DELETE
y comprobar los permisos antes de eliminar el registro.
*/

async function eliminarPqr(id) {

    // Solicita confirmación antes de eliminar definitivamente la PQR.
    const confirmar = window.confirm(
        "¿Estás seguro de eliminar esta solicitud? "
        + "Esta acción no se puede deshacer."
    );

    // Si el administrador cancela, no continúa.
    if (!confirmar) return;

    // Busca la tarjeta correspondiente a la solicitud.
    const tarjeta = document.getElementById(
        //pqr-card-ID es el identificador de la tarjeta que contiene la PQR.
        "pqr-card-" + id
    );

    // Busca el botón de eliminación dentro de la tarjeta.
    const botonEliminar = tarjeta
        ? tarjeta.querySelector(".pqr-delete-btn")
        : null;

    // Obtiene la URL configurada en el atributo data-url.
    const url = botonEliminar
    //? botonEliminar.dataset.url verifica 
    // que el botón tenga el atributo data-url
        ? botonEliminar.dataset.url
        : "";

    // Comprueba que exista la dirección para eliminar.
    if (!url) {

        mostrarNotificacion(
            "No se encontró la dirección para eliminar la solicitud.",
            "error"
        );

        return;
    }

    // Obtiene el token CSRF para proteger la solicitud.
    const csrfToken = obtenerCSRF();

    // Comprueba que el token esté disponible.
    //if (!csrfToken) verifica que el token CSRF no esté vacío.
    if (!csrfToken) {

        mostrarNotificacion(
            "No se encontró el token de seguridad. Recarga la página.",
            "error"
        );

        return;
    }

    // Deshabilita el botón para evitar varios intentos simultáneos.
    if (botonEliminar) {
        botonEliminar.disabled = true;
    }

    // -------------------------------------------------
    // SOLICITUD DE ELIMINACIÓN
    // -------------------------------------------------

    try {

        // Envía la solicitud de eliminación a Django.
        const response = await fetch(url, {

            // DELETE solicita eliminar el registro.
            method: "DELETE",

            // Envía el token CSRF y señala que es una solicitud AJAX.
            headers: {
                "X-CSRFToken": csrfToken,
                //"X-Requested-With" indica
                //  que la solicitud se hace desde JavaScript.
                "X-Requested-With": "XMLHttpRequest"
            }

        });

        // Obtiene el tipo de contenido de la respuesta.
        const contentType =
            response.headers.get("content-type") || "";

        // Comprueba que el servidor responda con JSON.
        //!contentType.includes("application/json")
        //  verifica que la respuesta no sea JSON.
        if (!contentType.includes("application/json")) {
            // Lanza un error que se captura en el bloque catch.
            //!contentType.includes("application/json") este
            //  condicional verifica que la respuesta del servidor
            //  no sea JSON como por ejemplo, 
            // si la sesión expira y Django devuelve un HTML de login.

            throw new Error(
                "El servidor no devolvió una respuesta válida."
            );
        }

        // Convierte el contenido JSON en un objeto JavaScript.
        const data = await response.json();

        // Comprueba que Django confirme la eliminación.
        if (!response.ok || data.status !== "success") {
            
            //throw new error lanza un error
            //  que se captura en el bloque catch.
            //trow es una forma de manejar errores en JavaScript.
            throw new Error(
                data.error ||
                data.message ||
                "No fue posible eliminar la solicitud."
            );
        }

        // -------------------------------------------------
        // ACTUALIZACIÓN VISUAL
        // -------------------------------------------------

        // Elimina la tarjeta del listado sin recargar inmediatamente.
        if (tarjeta) {
            tarjeta.remove();
        }

        // Informa que la solicitud fue eliminada correctamente.
        mostrarNotificacion(
            data.message ||
            "Solicitud eliminada correctamente.",
            "success"
        );

        // Recarga la página después de 900 milisegundos.
        // Esto actualiza los contadores y estadísticas.
        window.setTimeout(() => {
            
            //window.location.reload recarga la página 
            // para reflejar los cambios.
            window.location.reload();

        }, 900);
    
        //cath se ejecuta si ocurre un error durante la eliminación.
    } catch (error) {

        // -------------------------------------------------
        // MANEJO DE ERRORES
        // -------------------------------------------------

        // Muestra el mensaje del error.
        mostrarNotificacion(
            error.message ||
            "Error al eliminar la solicitud.",
            "error"
        );

        // Reactiva el botón para permitir un nuevo intento.
        if (botonEliminar) {
            botonEliminar.disabled = false;
        }
    }
}


// =====================================================
// 8. INICIALIZAR CONTADORES AL CARGAR LA PÁGINA
// =====================================================

/*
DOMContentLoaded se ejecuta cuando el navegador termina
de interpretar el documento HTML.

Esta función:
1. Busca todos los campos de respuesta.
2. Actualiza el contador inicial de cada campo.
3. Agrega un evento input a cada textarea.
4. Actualiza el contador cada vez que se escribe o elimina texto.

La clase utilizada en los campos es:
pqr-answer-input.

De esta manera, cada solicitud mantiene su propio contador.
*/

document.addEventListener(
    "DOMContentLoaded",
    () => {

        // Selecciona todos los campos de respuesta de la página.
        document.querySelectorAll(
            ".pqr-answer-input"
        ).forEach(textarea => {

            // Muestra la cantidad de caracteres inicial.
            actualizarContador(textarea);

            // Escucha los cambios que realiza el usuario.
            textarea.addEventListener(
                "input",
                () => actualizarContador(textarea)
            );
        });

    }
);


/*
=========================================================
FIN DEL ARCHIVO JAVASCRIPT - GESTIÓN DE PQR
=========================================================

RESUMEN DE FUNCIONES:

obtenerCSRF()
    Obtiene el token de seguridad de Django.

mostrarNotificacion()
    Muestra mensajes de éxito, error o advertencia.

actualizarLista()
    Recarga el listado de solicitudes.

actualizarContador()
    Actualiza el contador de caracteres de las respuestas.

enviarRespuesta()
    Envía una respuesta PQR al servidor mediante POST.

eliminarPqr()
    Elimina una solicitud mediante DELETE.

DOMContentLoaded
    Inicializa los contadores cuando se carga la página.

Las operaciones de guardar y eliminar dependen de las vistas
de Django, sus permisos y sus respuestas JSON.
*/
