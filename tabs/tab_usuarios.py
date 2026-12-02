import re
import tkinter as tk
from tkinter import ttk, messagebox
import mysql.connector


class TabUsuarios(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=15)
        self.app = app
        self.empleados = {}

        # ---------------- FORMULARIO DE NUEVO PERFIL ----------------
        form = ttk.LabelFrame(self, text="Crear Perfil de Acceso (MySQL)", padding=10)
        form.pack(fill="x", pady=(0, 10))

        ttk.Label(form, text="Usuario:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        self.entry_user = ttk.Entry(form, width=20)
        self.entry_user.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(form, text="Contraseña:").grid(row=0, column=2, padx=5, pady=5, sticky="e")
        self.entry_pass = ttk.Entry(form, width=20, show="*")
        self.entry_pass.grid(row=0, column=3, padx=5, pady=5)

        ttk.Label(form, text="Rol:").grid(row=1, column=0, padx=5, pady=5, sticky="e")
        self.cb_rol = ttk.Combobox(form, values=["empleado", "admin"], state="readonly", width=18)
        self.cb_rol.set("empleado")
        self.cb_rol.grid(row=1, column=1, padx=5, pady=5)

        ttk.Label(form, text="Empleado (opcional):").grid(row=1, column=2, padx=5, pady=5, sticky="e")
        self.cb_emp = ttk.Combobox(form, state="readonly", width=24)
        self.cb_emp.grid(row=1, column=3, padx=5, pady=5)

        ttk.Button(form, text="Crear Perfil", command=self.crear_perfil).grid(row=0, column=4, rowspan=2, padx=12)

        # ---------------- TABLA DE PERFILES ----------------
        cols = ("ID", "Usuario", "Rol", "Empleado Asociado", "Estado")
        self.tree = ttk.Treeview(self, columns=cols, show="headings")
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=140, anchor="center")
        self.tree.column("ID", width=55, anchor="center")
        self.tree.column("Empleado Asociado", width=200, anchor="w")
        self.tree.pack(expand=True, fill="both")

        ttk.Button(
            self,
            text="Bloquear / Desbloquear perfil seleccionado",
            command=self.cambiar_estado_perfil
        ).pack(pady=8)

        self.cargar_combo_empleados()
        self.cargar_usuarios()

    def cargar_combo_empleados(self):
        cursor = self.app.conn.cursor()
        cursor.execute("SELECT id_empleado, CONCAT(nombre, ' ', apellido) FROM empleado WHERE activo = TRUE")
        self.empleados = {f"{id_e} - {nom}": id_e for id_e, nom in cursor.fetchall()}
        cursor.close()

        self.cb_emp["values"] = ["Ninguno"] + list(self.empleados.keys())
        self.cb_emp.set("Ninguno")

    def cargar_usuarios(self):
        for row in self.tree.get_children():
            self.tree.delete(row)

        cursor = self.app.conn.cursor()
        cursor.execute("""
            SELECT u.id_usuario, u.username, u.rol,
                   COALESCE(CONCAT(e.nombre, ' ', e.apellido), '-'),
                   u.activo
            FROM usuario u
            LEFT JOIN empleado e ON u.id_empleado = e.id_empleado
            ORDER BY u.id_usuario
        """)
        for id_u, user, rol, emp, act in cursor.fetchall():
            estado = "Activo" if act else "Bloqueado"
            self.tree.insert("", "end", values=(id_u, user, rol, emp, estado))
        cursor.close()

    def crear_perfil(self):
        username = self.entry_user.get().strip()
        password = self.entry_pass.get().strip()
        rol = self.cb_rol.get()
        emp_sel = self.cb_emp.get()
        id_emp = None if emp_sel in ("", "Ninguno") else self.empleados.get(emp_sel)

        # Valida formato seguro para el nombre de usuario en MySQL
        if not re.fullmatch(r"[a-zA-Z0-9_]{3,32}", username):
            messagebox.showwarning(
                "Usuario inválido",
                "El usuario debe tener entre 3 y 32 caracteres (solo letras, números o guion bajo, sin espacios)."
            )
            return

        if len(password) < 4:
            messagebox.showwarning("Contraseña corta", "La contraseña debe tener al menos 4 caracteres.")
            return

        try:
            cursor = self.app.conn.cursor()

            # 1. Crear el usuario real en MySQL
            cursor.execute(f"CREATE USER '{username}'@'localhost' IDENTIFIED BY %s", (password,))

            # 2. Asignar permisos según el rol
            if rol == "admin":
                cursor.execute(f"GRANT ALL PRIVILEGES ON heladeria_db.* TO '{username}'@'localhost' WITH GRANT OPTION")
                cursor.execute(f"GRANT CREATE USER ON *.* TO '{username}'@'localhost' WITH GRANT OPTION")
            else:
                cursor.execute(f"GRANT SELECT ON heladeria_db.producto TO '{username}'@'localhost'")
                cursor.execute(f"GRANT SELECT ON heladeria_db.empleado TO '{username}'@'localhost'")
                cursor.execute(f"GRANT SELECT ON heladeria_db.usuario TO '{username}'@'localhost'")
                cursor.execute(f"GRANT SELECT ON heladeria_db.vista_lista_compras TO '{username}'@'localhost'")
                cursor.execute(f"GRANT SELECT, INSERT ON heladeria_db.movimiento TO '{username}'@'localhost'")

            # 3. Registrar el perfil en la tabla usuario
            cursor.execute(
                "INSERT INTO usuario (username, rol, id_empleado) VALUES (%s, %s, %s)",
                (username, rol, id_emp)
            )
            self.app.conn.commit()
            cursor.close()

            self.entry_user.delete(0, tk.END)
            self.entry_pass.delete(0, tk.END)
            self.cb_emp.set("Ninguno")
            self.cargar_usuarios()
            messagebox.showinfo("Éxito", f"Perfil '{username}' ({rol}) creado con acceso a la base de datos.")
        except mysql.connector.Error as err:
            self.app.conn.rollback()
            messagebox.showerror("Error en MySQL", f"No se pudo crear el perfil:\n{err}")

    def cambiar_estado_perfil(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Sin selección", "Selecciona un perfil de la tabla primero.")
            return

        id_u, username, rol, _, estado_act = self.tree.item(sel[0], "values")

        if username == self.app.usuario_actual:
            messagebox.showwarning("Acción no permitida", "No puedes bloquear tu propio usuario mientras estás conectado.")
            return

        nuevo_activo = False if estado_act == "Activo" else True
        accion_mysql = "ACCOUNT UNLOCK" if nuevo_activo else "ACCOUNT LOCK"

        try:
            cursor = self.app.conn.cursor()
            cursor.execute(f"ALTER USER '{username}'@'localhost' {accion_mysql}")
            cursor.execute("UPDATE usuario SET activo = %s WHERE id_usuario = %s", (nuevo_activo, id_u))
            self.app.conn.commit()
            cursor.close()
            self.cargar_usuarios()
        except mysql.connector.Error as err:
            self.app.conn.rollback()
            messagebox.showerror("Error en MySQL", str(err))