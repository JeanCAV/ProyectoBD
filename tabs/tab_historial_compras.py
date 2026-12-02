import tkinter as tk
from tkinter import ttk, messagebox
from datetime import date
import mysql.connector


class TabHistorialCompras(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        self.productos = {}

        # ---------------- BARRA DE FILTROS ----------------
        filtros = ttk.LabelFrame(self, text="Filtros de Consulta", padding=8)
        filtros.pack(fill="x", pady=(0, 8))

        ttk.Label(filtros, text="Desde (AAAA-MM-DD):").grid(row=0, column=0, padx=4, pady=4, sticky="e")
        self.entry_desde = ttk.Entry(filtros, width=12)
        self.entry_desde.insert(0, str(date.today().replace(day=1)))
        self.entry_desde.grid(row=0, column=1, padx=4, pady=4)

        ttk.Label(filtros, text="Hasta (AAAA-MM-DD):").grid(row=0, column=2, padx=4, pady=4, sticky="e")
        self.entry_hasta = ttk.Entry(filtros, width=12)
        self.entry_hasta.insert(0, str(date.today()))
        self.entry_hasta.grid(row=0, column=3, padx=4, pady=4)

        ttk.Label(filtros, text="Producto:").grid(row=0, column=4, padx=4, pady=4, sticky="e")
        self.cb_prod = ttk.Combobox(filtros, state="readonly", width=24)
        self.cb_prod.grid(row=0, column=5, padx=4, pady=4)

        ttk.Button(filtros, text="Consultar", command=self.cargar_historial).grid(row=0, column=6, padx=8, pady=4)

        # Opción para ver únicamente el último pedido de cada producto (RF-10)
        self.var_solo_ultimo = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            filtros,
            text="Mostrar solo el último pedido de cada producto (ignora fechas)",
            variable=self.var_solo_ultimo,
            command=self.cargar_historial
        ).grid(row=1, column=0, columnspan=5, sticky="w", padx=4, pady=(4, 0))

        # ---------------- TABLA DE RESULTADOS ----------------
        cols = (
            "Fecha", "Factura", "Producto", "Proveedor", "Teléfono",
            "Cantidad", "Precio Unit.", "Subtotal", "Precio Ant.", "Tendencia"
        )
        self.tree = ttk.Treeview(self, columns=cols, show="headings")

        anchos = {
            "Fecha": 85, "Factura": 80, "Producto": 145, "Proveedor": 135,
            "Teléfono": 90, "Cantidad": 65, "Precio Unit.": 85,
            "Subtotal": 90, "Precio Ant.": 85, "Tendencia": 95
        }
        for c in cols:
            self.tree.heading(c, text=c)
            alineacion = "w" if c in ("Producto", "Proveedor") else "center"
            self.tree.column(c, width=anchos[c], anchor=alineacion)

        # Colores para detectar rápidamente subidas o bajadas de precio (RF-11)
        self.tree.tag_configure("subio", foreground="#c0392b")
        self.tree.tag_configure("bajo", foreground="#1e8449")

        scroll_y = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll_y.set)
        self.tree.pack(side="top", expand=True, fill="both")
        scroll_y.place(relx=1.0, rely=0.22, relheight=0.68, anchor="ne")

        # ---------------- RESUMEN DE GASTO (RF-12) ----------------
        barra_totales = ttk.Frame(self, padding=(0, 8, 0, 0))
        barra_totales.pack(fill="x")

        self.lbl_total = ttk.Label(
            barra_totales,
            text="Gasto total en la consulta: $0.00",
            font=("Arial", 11, "bold")
        )
        self.lbl_total.pack(side="right")

        self.cargar_combo_productos()
        self.cargar_historial()

    def cargar_combo_productos(self):
        cursor = self.app.conn.cursor()
        cursor.execute("SELECT id_producto, nombre FROM producto WHERE activo = TRUE ORDER BY nombre")
        self.productos = {f"{id_p} - {nom}": id_p for id_p, nom in cursor.fetchall()}
        cursor.close()

        self.cb_prod["values"] = ["Todos"] + list(self.productos.keys())
        if not self.cb_prod.get():
            self.cb_prod.set("Todos")

    def cargar_historial(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        desde = self.entry_desde.get().strip()
        hasta = self.entry_hasta.get().strip()
        prod_sel = self.cb_prod.get()
        solo_ultimo = self.var_solo_ultimo.get()

        # Calcula el precio anterior sobre TODA la historia antes de filtrar por fechas
        query = """
            WITH historial AS (
                SELECT
                    c.id_compra,
                    c.fecha,
                    COALESCE(c.numero_factura, '-') AS numero_factura,
                    dc.id_producto,
                    p.nombre AS producto,
                    pr.nombre AS proveedor,
                    COALESCE(pr.telefono, '-') AS telefono,
                    dc.cantidad,
                    dc.precio_unitario,
                    (dc.cantidad * dc.precio_unitario) AS subtotal,
                    LAG(dc.precio_unitario) OVER (
                        PARTITION BY dc.id_producto
                        ORDER BY c.fecha ASC, c.id_compra ASC
                    ) AS precio_anterior,
                    ROW_NUMBER() OVER (
                        PARTITION BY dc.id_producto
                        ORDER BY c.fecha DESC, c.id_compra DESC
                    ) AS rn
                FROM detalle_compra dc
                JOIN compra c ON dc.id_compra = c.id_compra
                JOIN producto p ON dc.id_producto = p.id_producto
                JOIN proveedor pr ON c.id_proveedor = pr.id_proveedor
            )
            SELECT
                fecha, numero_factura, producto, proveedor, telefono,
                cantidad, precio_unitario, subtotal, precio_anterior,
                CASE
                    WHEN precio_anterior IS NULL THEN 'Primera compra'
                    WHEN precio_unitario > precio_anterior THEN 'Subió'
                    WHEN precio_unitario < precio_anterior THEN 'Bajó'
                    ELSE 'Sin cambio'
                END AS tendencia
            FROM historial
            WHERE 1=1
        """
        params = []

        if solo_ultimo:
            query += " AND rn = 1"
        else:
            if desde and hasta:
                query += " AND fecha BETWEEN %s AND %s"
                params.extend([desde, hasta])

        if prod_sel in self.productos:
            query += " AND id_producto = %s"
            params.append(self.productos[prod_sel])

        query += " ORDER BY fecha DESC, id_compra DESC"

        try:
            cursor = self.app.conn.cursor()
            cursor.execute(query, params)
            filas = cursor.fetchall()
            cursor.close()
        except mysql.connector.Error as err:
            messagebox.showerror("Error en consulta", f"Revisa el formato de fecha (AAAA-MM-DD):\n{err}")
            return

        gasto_total = 0.0
        for fila in filas:
            fecha, fact, prod, prov, tel, cant, p_unit, sub, p_ant, tend = fila
            gasto_total += float(sub)

            p_ant_txt = f"${p_ant:,.2f}" if p_ant is not None else "-"
            valores = (
                fecha,
                fact,
                prod,
                prov,
                tel,
                f"{cant:g}",
                f"${p_unit:,.2f}",
                f"${sub:,.2f}",
                p_ant_txt,
                tend
            )

            tag = ""
            if tend == "Subió":
                tag = "subio"
            elif tend == "Bajó":
                tag = "bajo"

            self.tree.insert("", "end", values=valores, tags=(tag,))

        etiqueta = "Total últimos pedidos mostrados" if solo_ultimo else "Gasto total en el periodo"
        self.lbl_total.config(text=f"{etiqueta}: ${gasto_total:,.2f}")