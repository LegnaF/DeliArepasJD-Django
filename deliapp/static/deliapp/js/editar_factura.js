(() => {
        const lista = document.getElementById("listaItemsEditables");
        const btnAgregar = document.getElementById("btnAgregarLinea");
        const tpl = document.getElementById("templateNuevaLinea");
        const resumenProductos = document.getElementById("resumenProductosLive");
        const resumenTotal = document.getElementById("resumenTotalLive");

        const inputTel = document.getElementById("telefono");
        const inputDir = document.getElementById("direccion");
        const resumenTel = document.getElementById("resumenTelefono");
        const resumenDir = document.getElementById("resumenDireccion");

        const formatoCOP = new Intl.NumberFormat("es-CO", {
            style: "currency",
            currency: "COP",
            maximumFractionDigits: 0
        });

        inputTel?.addEventListener("input", () => {
            resumenTel.textContent = inputTel.value.trim() || "Sin teléfono";
        });

        inputDir?.addEventListener("input", () => {
            resumenDir.textContent = inputDir.value.trim() || "Sin dirección";
        });

        function recalcular() {
            const filas = Array.from(lista.querySelectorAll(".item-editable-row"));
            let totalGeneral = 0;
            resumenProductos.innerHTML = "";

            filas.forEach((fila, index) => {
                const select = fila.querySelector(".select-producto-item");
                const inputCant = fila.querySelector(".input-cantidad-item");
                const spanSub = fila.querySelector(".item-subtotal-live");

                const opt = select.options[select.selectedIndex];
                const precioBase = Number(String(opt?.dataset.precio || "0").replace(",", ".")) || 0;
                const descuento = Number(String(opt?.dataset.descuento || "0").replace(",", ".")) || 0;
                const precioFinal = Math.round(precioBase * (1 - descuento / 100));
                const cant = Math.max(0, Number(inputCant.value || 0));
                const subtotal = precioFinal * cant;

                totalGeneral += subtotal;
                spanSub.textContent = formatoCOP.format(subtotal);

                const nombreLimpio = (opt?.textContent || "").split("($")[0].trim();
                const idxStr = String(index + 1).padStart(2, "0");

                const itemResumen = document.createElement("div");
                itemResumen.className = "producto";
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
                resumenProductos.appendChild(itemResumen);
            });

            resumenTotal.textContent = formatoCOP.format(totalGeneral);
        }

        function enlazarFila(fila) {
            fila.querySelector(".select-producto-item")?.addEventListener("change", recalcular);
            fila.querySelector(".input-cantidad-item")?.addEventListener("input", recalcular);
            fila.querySelector(".btn-quitar-item")?.addEventListener("click", () => {
                if (lista.querySelectorAll(".item-editable-row").length <= 1) {
                    alert("El pedido debe tener al menos un producto.");
                    return;
                }
                fila.remove();
                recalcular();
            });
        }

        lista.querySelectorAll(".item-editable-row").forEach(enlazarFila);

        btnAgregar?.addEventListener("click", () => {
            const clon = tpl.content.firstElementChild.cloneNode(true);
            lista.appendChild(clon);
            enlazarFila(clon);
            recalcular();
        });

        recalcular();
    })();