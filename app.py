from datetime import datetime
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk
import customtkinter as ctk
from database import conectar, inicializar_base_datos
import logic

# Configuración inicial de CustomTkinter
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


class AppAdministracion(ctk.CTk):

  def __init__(self):
    super().__init__()

    # Asegurar base de datos inicializada
    inicializar_base_datos()

    self.title("ERP Ferretería - Panel de Administración")
    self.geometry("1150x750")

    # Contenedor de Pestañas Principal
    self.tabview = ctk.CTkTabview(self)
    self.tabview.pack(fill="both", expand=True, padx=15, pady=15)

    # Definir Pestañas
    self.tab_inventario = self.tabview.add("Registrar Productos")
    self.tab_ver_inventario = self.tabview.add("Ver Inventario General")
    self.tab_compras = self.tabview.add("Ingreso por Lotes")
    self.tab_proveedores = self.tabview.add("Registrar Proveedor")
    self.tab_ver_proveedores = self.tabview.add("Ver Proveedores")
    self.tab_movimientos = self.tabview.add("Historial y Movimientos")
    self.tab_config = self.tabview.add("Ajustes de Empresa")

    # Inicializar vistas en cada pestaña
    self.setup_inventario_tab()
    self.setup_ver_inventario_tab()
    self.setup_compras_tab()
    self.setup_proveedores_tab()
    self.setup_ver_proveedores_tab()
    self.setup_movimientos_tab()
    self.setup_config_tab()

  # ==========================================
  # 1. PESTAÑA INVENTARIO / PRODUCTOS (CON STOCK Y COSTO INICIAL)
  # ==========================================
  def setup_inventario_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_inventario,
        text="Gestión de Productos, Stock Inicial y Costos",
        font=("Arial", 16, "bold"),
    )
    titulo.pack(pady=10)

    form_frame = ctk.CTkFrame(self.tab_inventario)
    form_frame.pack(fill="x", padx=20, pady=10)

    ctk.CTkLabel(form_frame, text="SKU / Código:").grid(
        row=0, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_sku = ctk.CTkEntry(form_frame, width=150, placeholder_text="#####")
    self.entry_sku.grid(row=0, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Nombre del Producto:").grid(
        row=0, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prod_nombre = ctk.CTkEntry(form_frame, width=220, placeholder_text="Producto")
    self.entry_prod_nombre.grid(row=0, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Unidad de Medida:").grid(
        row=1, column=0, padx=10, pady=5, sticky="w"
    )
    self.combo_unidad = ctk.CTkComboBox(
        form_frame, values=["unidad", "metro", "kg", "litro", "bolsa", "par", "caja"]
    )
    self.combo_unidad.grid(row=1, column=1, padx=10, pady=5)
    self.combo_unidad.set("unidad")

    ctk.CTkLabel(form_frame, text="Precio de Venta ($):").grid(
        row=1, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_precio = ctk.CTkEntry(form_frame, placeholder_text="0.00")
    self.entry_precio.grid(row=1, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Ubicación (Pasillo/Estante):").grid(
        row=2, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_ubicacion = ctk.CTkEntry(form_frame, placeholder_text="0")
    self.entry_ubicacion.grid(row=2, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Proveedor Principal:").grid(
        row=2, column=2, padx=10, pady=5, sticky="w"
    )
    self.combo_proveedor_prod = ctk.CTkComboBox(form_frame, values=["Sin proveedor"])
    self.combo_proveedor_prod.grid(row=2, column=3, padx=10, pady=5)
    self.actualizar_combos_proveedores()

    # Campos de Stock y Costo Inicial para el Lote 0
    ctk.CTkLabel(form_frame, text="Agregar a Stock:").grid(
        row=3, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_stock_ini = ctk.CTkEntry(form_frame, placeholder_text="0.00")
    self.entry_stock_ini.grid(row=3, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Costo Unitario Compra ($):").grid(
        row=3, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_costo_ini = ctk.CTkEntry(form_frame, placeholder_text="0.00")
    self.entry_costo_ini.grid(row=3, column=3, padx=10, pady=5)

    btn_guardar_prod = ctk.CTkButton(
        form_frame,
        text="Agregar producto al stock",
        fg_color="green",
        command=self.guardar_producto,
    )
    btn_guardar_prod.grid(row=4, column=3, padx=10, pady=15, sticky="e")

  def actualizar_combos_proveedores(self):
    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()
      cursor.execute("SELECT id, nombre_empresa FROM proveedores")
      provs = cursor.fetchall()
      conn.close()

      self.proveedores_dict = {p[1]: p[0] for p in provs}
      nombres = list(self.proveedores_dict.keys()) if self.proveedores_dict else ["Sin proveedor"]
      if "Sin proveedor" not in nombres:
        nombres.insert(0, "Sin proveedor")
      
      self.combo_proveedor_prod.configure(values=nombres)
      self.combo_proveedor_prod.set("Sin proveedor")
    except Exception:
      if conn:
        try:
          conn.close()
        except:
          pass

  def guardar_producto(self):
    sku = self.entry_sku.get().strip()
    nombre = self.entry_prod_nombre.get().strip()
    unidad = self.combo_unidad.get()
    precio = self.entry_precio.get().strip()
    ubicacion = self.entry_ubicacion.get().strip()
    stock_txt = self.entry_stock_ini.get().strip()
    costo_txt = self.entry_costo_ini.get().strip()
    
    prov_nombre = self.combo_proveedor_prod.get()
    proveedor_id = self.proveedores_dict.get(prov_nombre, None) if (hasattr(self, 'proveedores_dict') and prov_nombre != "Sin proveedor") else None

    if not sku or not nombre or not precio:
      messagebox.showerror(
          "Error", "SKU, Nombre y Precio de Venta son obligatorios."
      )
      return

    try:
      precio_val = float(precio)
      stock_val = float(stock_txt) if stock_txt else 0.0
      costo_val = float(costo_txt) if costo_txt else 0.0
    except ValueError:
      messagebox.showerror("Error", "Precio, stock y costo deben ser números válidos.")
      return

    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()
      
      # 1. Insertar el producto
      if proveedor_id is not None:
        cursor.execute(
            """
                INSERT INTO productos (sku, codigo_sku, nombre, unidad_medida, stock_actual, precio_venta, ubicacion, proveedor_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (sku, sku, nombre, unidad, stock_val, precio_val, ubicacion, proveedor_id),
        )
      else:
        cursor.execute(
            """
                INSERT INTO productos (sku, codigo_sku, nombre, unidad_medida, stock_actual, precio_venta, ubicacion)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (sku, sku, nombre, unidad, stock_val, precio_val, ubicacion),
        )
      
      prod_id = cursor.lastrowid

      # 2. Si hay stock inicial y costo, registrar automáticamente como Lote Inicial y Movimiento Kardex
      if stock_val > 0 and costo_val > 0:
        codigo_lote_inicial = f"LOT-INIT-{sku}"
        cursor.execute(
            """
                INSERT INTO lotes (producto_id, proveedor_id, codigo_lote, costo_unitario, cantidad_inicial, cantidad_actual)
                VALUES (?, ?, ?, ?, ?, ?)
            """,
            (prod_id, proveedor_id, codigo_lote_inicial, costo_val, stock_val, stock_val)
        )
        lote_id = cursor.lastrowid

        cursor.execute(
            """
                INSERT INTO movimientos (producto_id, lote_id, tipo_movimiento, cantidad, costo_unitario, referencia_id)
                VALUES (?, ?, 'COMPRA_INICIAL', ?, ?, ?)
            """,
            (prod_id, lote_id, stock_val, costo_val, prod_id)
        )

      conn.commit()
      conn.close()

      messagebox.showinfo(
          "Éxito", f"Producto '{nombre}' registrado correctamente con stock inicial."
      )
      self.entry_sku.delete(0, tk.END)
      self.entry_prod_nombre.delete(0, tk.END)
      self.entry_precio.delete(0, tk.END)
      self.entry_ubicacion.delete(0, tk.END)
      self.entry_stock_ini.delete(0, tk.END)
      self.entry_stock_ini.insert(0, "0")
      self.entry_costo_ini.delete(0, tk.END)
      self.entry_costo_ini.insert(0, "0.00")
      self.combo_proveedor_prod.set("Sin proveedor")

      self.cargar_inventario_general()

    except Exception as e:
      if conn:
        try:
          conn.close()
        except:
          pass
      messagebox.showerror(
          "Error de Base de Datos",
          f"No se pudo registrar el producto. SKU duplicado o error: {e}",
      )

  # ==========================================
  # 2. PESTAÑA VER INVENTARIO GENERAL (CON PROVEEDOR Y FECHA)
  # ==========================================
  def setup_ver_inventario_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_ver_inventario,
        text="Auditoría General de Inventario y Stock",
        font=("Arial", 16, "bold"),
    )
    titulo.pack(pady=10)

    top_frame = ctk.CTkFrame(self.tab_ver_inventario, fg_color="transparent")
    top_frame.pack(fill="x", padx=20, pady=5)

    btn_actualizar = ctk.CTkButton(
        top_frame,
        text="🔄 Actualizar Tabla",
        fg_color="teal",
        command=self.cargar_inventario_general,
    )
    btn_actualizar.pack(side="left", padx=5)

    tabla_frame = ctk.CTkFrame(self.tab_ver_inventario)
    tabla_frame.pack(fill="both", expand=True, padx=20, pady=10)

    columns = (
        "id",
        "sku",
        "nombre",
        "unidad",
        "stock",
        "precio",
        "ubicacion",
        "proveedor",
        "fecha",
    )
    self.tree_inventario = ttk.Treeview(
        tabla_frame, columns=columns, show="headings", height=18
    )

    self.tree_inventario.heading("id", text="ID")
    self.tree_inventario.heading("sku", text="SKU")
    self.tree_inventario.heading("nombre", text="Nombre del Producto")
    self.tree_inventario.heading("unidad", text="Unidad")
    self.tree_inventario.heading("stock", text="Stock Actual")
    self.tree_inventario.heading("precio", text="P. Venta ($)")
    self.tree_inventario.heading("ubicacion", text="Ubicación")
    self.tree_inventario.heading("proveedor", text="Proveedor Principal")
    self.tree_inventario.heading("fecha", text="Fecha de Registro")

    self.tree_inventario.column("id", width=40, anchor="center")
    self.tree_inventario.column("sku", width=90, anchor="center")
    self.tree_inventario.column("nombre", width=190, anchor="w")
    self.tree_inventario.column("unidad", width=70, anchor="center")
    self.tree_inventario.column("stock", width=80, anchor="center")
    self.tree_inventario.column("precio", width=90, anchor="e")
    self.tree_inventario.column("ubicacion", width=90, anchor="center")
    self.tree_inventario.column("proveedor", width=140, anchor="w")
    self.tree_inventario.column("fecha", width=140, anchor="center")

    self.tree_inventario.pack(
        side="left", fill="both", expand=True, padx=5, pady=5
    )

    scrollbar = ttk.Scrollbar(
        tabla_frame, orient="vertical", command=self.tree_inventario.yview
    )
    scrollbar.pack(side="right", fill="y")
    self.tree_inventario.configure(yscrollcommand=scrollbar.set)

    self.cargar_inventario_general()

  def cargar_inventario_general(self):
    for row in self.tree_inventario.get_children():
      self.tree_inventario.delete(row)

    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()
      cursor.execute(
          """
              SELECT p.id, COALESCE(p.sku, p.codigo_sku), p.nombre, p.unidad_medida, p.stock_actual, p.precio_venta, p.ubicacion, COALESCE(pr.nombre_empresa, 'Sin proveedor'), p.fecha_creacion
              FROM productos p
              LEFT JOIN proveedores pr ON p.proveedor_id = pr.id
          """
      )
      productos = cursor.fetchall()
      conn.close()

      for p in productos:
        self.tree_inventario.insert(
            "",
            tk.END,
            values=(
                p[0],
                p[1],
                p[2],
                p[3],
                f"{p[4]:.2f}",
                f"${p[5]:.2f}",
                p[6] or "N/A",
                p[7],
                p[8] or "N/A",
            ),
        )
    except Exception as e:
      if conn:
        try:
          conn.close()
        except:
          pass
      messagebox.showerror("Error", f"No se pudo cargar el inventario: {e}")

  # ==========================================
  # 3. PESTAÑA INGRESOS POR LOTES (COMPRAS)
  # ==========================================
  def setup_compras_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_compras,
        text="Entrada de Mercancía por Lotes y Costos",
        font=("Arial", 16, "bold"),
    )
    titulo.pack(pady=10)

    form_frame = ctk.CTkFrame(self.tab_compras)
    form_frame.pack(fill="x", padx=20, pady=10)

    ctk.CTkLabel(form_frame, text="ID Producto:").grid(
        row=0, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_prod_id = ctk.CTkEntry(
        form_frame, placeholder_text="ID Numérico"
    )
    self.entry_lote_prod_id.grid(row=0, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="ID Proveedor:").grid(
        row=0, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_prov_id = ctk.CTkEntry(
        form_frame, placeholder_text="ID Proveedor"
    )
    self.entry_lote_prov_id.grid(row=0, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Código de Lote / Factura:").grid(
        row=1, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_codigo_lote = ctk.CTkEntry(
        form_frame, placeholder_text="Ej: LOT-2026-001"
    )
    self.entry_codigo_lote.grid(row=1, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Costo Unitario de Compra ($):").grid(
        row=1, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_costo_unit = ctk.CTkEntry(form_frame)
    self.entry_costo_unit.grid(row=1, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Cantidad Entrante (Soporta Decimales):").grid(
        row=2, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_cant_lote = ctk.CTkEntry(form_frame)
    self.entry_cant_lote.grid(row=2, column=1, padx=10, pady=5)

    btn_registrar_lote = ctk.CTkButton(
        form_frame,
        text="Registrar Compra y Lote",
        fg_color="teal",
        command=self.procesar_ingreso_lote,
    )
    btn_registrar_lote.grid(row=2, column=3, padx=10, pady=10)

  def procesar_ingreso_lote(self):
    try:
      p_id = int(self.entry_lote_prod_id.get().strip())
      prov_id = int(self.entry_lote_prov_id.get().strip())
      codigo_lote = self.entry_codigo_lote.get().strip()
      costo = float(self.entry_costo_unit.get().strip())
      cantidad = float(self.entry_cant_lote.get().strip())

      if not codigo_lote:
        raise ValueError("El código de lote no puede estar vacío.")

      logic.registrar_compra_lote(
          p_id, prov_id, codigo_lote, costo, cantidad
      )
      messagebox.showinfo(
          "Éxito",
          "Lote registrado con éxito y stock actualizado por incremento.",
      )

      self.entry_lote_prod_id.delete(0, tk.END)
      self.entry_lote_prov_id.delete(0, tk.END)
      self.entry_codigo_lote.delete(0, tk.END)
      self.entry_costo_unit.delete(0, tk.END)
      self.entry_cant_lote.delete(0, tk.END)

      self.cargar_inventario_general()

    except Exception as e:
      messagebox.showerror(
          "Error", f"Verifique los datos ingresados. Detalles: {e}"
      )

  # ==========================================
  # 4. PESTAÑA REGISTRAR PROVEEDOR
  # ==========================================
  def setup_proveedores_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_proveedores,
        text="Registro de Proveedores",
        font=("Arial", 16, "bold"),
    )
    titulo.pack(pady=10)

    form_frame = ctk.CTkFrame(self.tab_proveedores)
    form_frame.pack(fill="x", padx=20, pady=10)

    ctk.CTkLabel(form_frame, text="Empresa Proveedora:").grid(
        row=0, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_empresa = ctk.CTkEntry(form_frame, width=200)
    self.entry_prov_empresa.grid(row=0, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Nombre Contacto:").grid(
        row=0, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_contacto = ctk.CTkEntry(form_frame, width=200)
    self.entry_prov_contacto.grid(row=0, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Teléfono:").grid(
        row=1, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_tel = ctk.CTkEntry(form_frame)
    self.entry_prov_tel.grid(row=1, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Correo:").grid(
        row=1, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_correo = ctk.CTkEntry(form_frame)
    self.entry_prov_correo.grid(row=1, column=3, padx=10, pady=5)

    btn_guardar_prov = ctk.CTkButton(
        form_frame,
        text="Guardar Proveedor",
        fg_color="green",
        command=self.guardar_proveedor,
    )
    btn_guardar_prov.grid(row=2, column=3, padx=10, pady=10)

  def guardar_proveedor(self):
    empresa = self.entry_prov_empresa.get().strip()
    contacto = self.entry_prov_contacto.get().strip()
    tel = self.entry_prov_tel.get().strip()
    correo = self.entry_prov_correo.get().strip()

    if not empresa:
      messagebox.showerror(
          "Error", "El nombre de la empresa proveedora es obligatorio."
      )
      return

    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()
      cursor.execute(
          """
              INSERT INTO proveedores (nombre_empresa, nombre_contacto, telefono, correo)
              VALUES (?, ?, ?, ?)
          """,
          (empresa, contacto, tel, correo),
      )
      conn.commit()
      conn.close()

      messagebox.showinfo("Éxito", f"Proveedor '{empresa}' guardado con éxito.")
      self.entry_prov_empresa.delete(0, tk.END)
      self.entry_prov_contacto.delete(0, tk.END)
      self.entry_prov_tel.delete(0, tk.END)
      self.entry_prov_correo.delete(0, tk.END)

      self.actualizar_combos_proveedores()
      if hasattr(self, "cargar_tabla_proveedores"):
        self.cargar_tabla_proveedores()

    except Exception as e:
      if conn:
        try:
          conn.close()
        except:
          pass
      messagebox.showerror("Error", f"No se pudo guardar el proveedor: {e}")

  # ==========================================
  # 5. PESTAÑA VER PROVEEDORES
  # ==========================================
  def setup_ver_proveedores_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_ver_proveedores,
        text="Directorio General de Proveedores",
        font=("Arial", 16, "bold"),
    )
    titulo.pack(pady=10)

    top_frame = ctk.CTkFrame(self.tab_ver_proveedores, fg_color="transparent")
    top_frame.pack(fill="x", padx=20, pady=5)

    btn_actualizar = ctk.CTkButton(
        top_frame,
        text="🔄 Actualizar Directorio",
        fg_color="teal",
        command=self.cargar_tabla_proveedores,
    )
    btn_actualizar.pack(side="left", padx=5)

    tabla_frame = ctk.CTkFrame(self.tab_ver_proveedores)
    tabla_frame.pack(fill="both", expand=True, padx=20, pady=10)

    columns = ("id", "empresa", "contacto", "telefono", "correo")
    self.tree_proveedores = ttk.Treeview(
        tabla_frame, columns=columns, show="headings", height=18
    )

    self.tree_proveedores.heading("id", text="ID")
    self.tree_proveedores.heading("empresa", text="Empresa Proveedora")
    self.tree_proveedores.heading("contacto", text="Nombre de Contacto")
    self.tree_proveedores.heading("telefono", text="Teléfono")
    self.tree_proveedores.heading("correo", text="Correo Electrónico")

    self.tree_proveedores.column("id", width=40, anchor="center")
    self.tree_proveedores.column("empresa", width=220, anchor="w")
    self.tree_proveedores.column("contacto", width=200, anchor="w")
    self.tree_proveedores.column("telefono", width=120, anchor="center")
    self.tree_proveedores.column("correo", width=220, anchor="w")

    self.tree_proveedores.pack(
        side="left", fill="both", expand=True, padx=5, pady=5
    )

    scrollbar = ttk.Scrollbar(
        tabla_frame, orient="vertical", command=self.tree_proveedores.yview
    )
    scrollbar.pack(side="right", fill="y")
    self.tree_proveedores.configure(yscrollcommand=scrollbar.set)

    self.cargar_tabla_proveedores()

  def cargar_tabla_proveedores(self):
    for row in self.tree_proveedores.get_children():
      self.tree_proveedores.delete(row)

    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()
      cursor.execute(
          """
              SELECT id, nombre_empresa, nombre_contacto, telefono, correo
              FROM proveedores
          """
      )
      proveedores = cursor.fetchall()
      conn.close()

      for p in proveedores:
        self.tree_proveedores.insert(
            "",
            tk.END,
            values=(
                p[0],
                p[1],
                p[2] or "N/A",
                p[3] or "N/A",
                p[4] or "N/A",
            ),
        )
    except Exception as e:
      if conn:
        try:
          conn.close()
        except:
          pass
      messagebox.showerror("Error", f"No se pudo cargar el directorio: {e}")

  # ==========================================
  # 6. PESTAÑA HISTORIAL Y MOVIMIENTOS (KARDEX / FILTROS SQL)
  # ==========================================
  def setup_movimientos_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_movimientos,
        text="Historial de Movimientos, Ventas, Compras y Garantías",
        font=("Arial", 16, "bold"),
    )
    titulo.pack(pady=10)

    filter_frame = ctk.CTkFrame(self.tab_movimientos)
    filter_frame.pack(fill="x", padx=20, pady=5)

    ctk.CTkLabel(filter_frame, text="Tipo de Movimiento:").grid(
        row=0, column=0, padx=10, pady=8, sticky="w"
    )
    self.combo_filtro_tipo = ctk.CTkComboBox(
        filter_frame,
        values=[
            "TODOS",
            "COMPRA_INICIAL",
            "COMPRA_LOTE",
            "VENTA",
            "DEVOLUCION",
            "GARANTIA",
        ],
        width=170,
    )
    self.combo_filtro_tipo.grid(row=0, column=1, padx=10, pady=8)
    self.combo_filtro_tipo.set("TODOS")

    ctk.CTkLabel(filter_frame, text="Buscar (SKU / Producto / Fecha YYYY-MM-DD):").grid(
        row=0, column=2, padx=10, pady=8, sticky="w"
    )
    self.entry_filtro_busqueda = ctk.CTkEntry(filter_frame, width=200, placeholder_text="Ej: 2026-04 o SKU")
    self.entry_filtro_busqueda.grid(row=0, column=3, padx=10, pady=8)

    btn_buscar_mov = ctk.CTkButton(
        filter_frame,
        text="🔍 Buscar en calendario",
        fg_color="teal",
        command=self.cargar_movimientos,
    )
    btn_buscar_mov.grid(row=0, column=4, padx=15, pady=8)

    tabla_frame = ctk.CTkFrame(self.tab_movimientos)
    tabla_frame.pack(fill="both", expand=True, padx=20, pady=10)

    columns = ("id", "fecha", "tipo", "producto", "cantidad", "costo", "referencia")
    self.tree_movimientos = ttk.Treeview(
        tabla_frame, columns=columns, show="headings", height=16
    )

    self.tree_movimientos.heading("id", text="ID")
    self.tree_movimientos.heading("fecha", text="Fecha y Hora")
    self.tree_movimientos.heading("tipo", text="Tipo de Movimiento")
    self.tree_movimientos.heading("producto", text="Producto (SKU - Nombre)")
    self.tree_movimientos.heading("cantidad", text="Cantidad")
    self.tree_movimientos.heading("costo", text="Costo / Valor ($)")
    self.tree_movimientos.heading("referencia", text="Ref. ID")

    self.tree_movimientos.column("id", width=40, anchor="center")
    self.tree_movimientos.column("fecha", width=150, anchor="center")
    self.tree_movimientos.column("tipo", width=140, anchor="center")
    self.tree_movimientos.column("producto", width=280, anchor="w")
    self.tree_movimientos.column("cantidad", width=80, anchor="center")
    self.tree_movimientos.column("costo", width=100, anchor="e")
    self.tree_movimientos.column("referencia", width=70, anchor="center")

    self.tree_movimientos.pack(
        side="left", fill="both", expand=True, padx=5, pady=5
    )

    scrollbar = ttk.Scrollbar(
        tabla_frame, orient="vertical", command=self.tree_movimientos.yview
    )
    scrollbar.pack(side="right", fill="y")
    self.tree_movimientos.configure(yscrollcommand=scrollbar.set)

    self.cargar_movimientos()

  def cargar_movimientos(self):
    for row in self.tree_movimientos.get_children():
      self.tree_movimientos.delete(row)

    tipo_sel = self.combo_filtro_tipo.get()
    busqueda = self.entry_filtro_busqueda.get().strip()

    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()

      query = """
          SELECT m.id, m.fecha, m.tipo_movimiento, p.codigo_sku || ' - ' || p.nombre, m.cantidad, m.costo_unitario, m.referencia_id
          FROM movimientos m
          JOIN productos p ON m.producto_id = p.id
          WHERE 1=1
      """
      params = []

      if tipo_sel != "TODOS":
        query += " AND m.tipo_movimiento = ?"
        params.append(tipo_sel)

      if busqueda:
        query += " AND (p.codigo_sku LIKE ? OR p.nombre LIKE ? OR m.fecha LIKE ?)"
        like_term = f"%{busqueda}%"
        params.extend([like_term, like_term, like_term])

      query += " ORDER BY m.fecha DESC LIMIT 150"

      cursor.execute(query, params)
      movimientos = cursor.fetchall()
      conn.close()

      for m in movimientos:
        self.tree_movimientos.insert(
            "",
            tk.END,
            values=(
                m[0],
                m[1],
                m[2],
                m[3],
                f"{m[4]:.2f}",
                f"${m[5]:.2f}" if m[5] is not None else "$0.00",
                m[6] or "N/A",
            ),
        )
    except Exception as e:
      if conn:
        try:
          conn.close()
        except:
          pass
      messagebox.showerror("Error", f"No se pudo cargar el historial: {e}")

  # ==========================================
  # 7. PESTAÑA AJUSTES DE EMPRESA
  # ==========================================
  def setup_config_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_config,
        text="Configuración de la Empresa y Datos Fiscales",
        font=("Arial", 16, "bold"),
    )
    titulo.pack(pady=10)

    info_lbl = ctk.CTkLabel(
        self.tab_config,
        text=(
            "Estos datos aparecen impresos en la parte superior de las"
            " facturas PDF."
        ),
        text_color="gray",
    )
    info_lbl.pack(pady=5)

    form_frame = ctk.CTkFrame(self.tab_config)
    form_frame.pack(fill="x", padx=20, pady=10)

    ctk.CTkLabel(form_frame, text="Nombre del Negocio:").grid(
        row=0, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_cfg_nombre = ctk.CTkEntry(form_frame, width=250)
    self.entry_cfg_nombre.grid(row=0, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="NIT / NRC Fiscal:").grid(
        row=1, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_cfg_nit = ctk.CTkEntry(form_frame, width=250)
    self.entry_cfg_nit.grid(row=1, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Teléfono:").grid(
        row=2, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_cfg_tel = ctk.CTkEntry(form_frame, width=250)
    self.entry_cfg_tel.grid(row=2, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Dirección:").grid(
        row=3, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_cfg_dir = ctk.CTkEntry(form_frame, width=300)
    self.entry_cfg_dir.grid(row=3, column=1, padx=10, pady=5)

    btn_actualizar_cfg = ctk.CTkButton(
        form_frame,
        text="Guardar Cambios de Empresa",
        fg_color="blue",
        command=self.guardar_configuracion,
    )
    btn_actualizar_cfg.grid(row=4, column=1, padx=10, pady=15, sticky="e")

    self.cargar_configuracion_actual()

  def cargar_configuracion_actual(self):
    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()
      cursor.execute(
          "SELECT nombre_empresa, nit_nrc, telefono, direccion FROM"
          " configuracion_empresa LIMIT 1"
      )
      res = cursor.fetchone()
      conn.close()
      if res:
        self.entry_cfg_nombre.insert(0, res[0] or "")
        self.entry_cfg_nit.insert(0, res[1] or "")
        self.entry_cfg_tel.insert(0, res[2] or "")
        self.entry_cfg_dir.insert(0, res[3] or "")
    except Exception:
      if conn:
        try:
          conn.close()
        except:
          pass

  def guardar_configuracion(self):
    nombre = self.entry_cfg_nombre.get().strip()
    nit = self.entry_cfg_nit.get().strip()
    tel = self.entry_cfg_tel.get().strip()
    dir_emp = self.entry_cfg_dir.get().strip()

    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()
      cursor.execute(
          """
              UPDATE configuracion_empresa 
              SET nombre_empresa = ?, nit_nrc = ?, telefono = ?, direccion = ?
              WHERE id = 1
          """,
          (nombre, nit, tel, dir_emp),
      )
      conn.commit()
      conn.close()
      messagebox.showinfo(
          "Éxito", "Configuración de la empresa actualizada correctamente."
      )
    except Exception as e:
      if conn:
        try:
          conn.close()
        except:
          pass
      messagebox.showerror("Error", f"No se pudo guardar la configuración: {e}")


# ==========================================
# BLOQUE DE ARRANQUE
# ==========================================
if __name__ == "__main__":
  app = AppAdministracion()
  app.mainloop()