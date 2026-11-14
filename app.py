from datetime import datetime
import email.utils
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import urllib.request
import customtkinter as ctk
from database import conectar, inicializar_base_datos

# Configuración inicial de CustomTkinter
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


# ==========================================
# FUNCIONES DE VERIFICACIÓN DE HORA / RELOJ
# ==========================================
def obtener_hora_global_confiable():
  """Consulta la hora UTC real a través del encabezado HTTP de un servidor

  público sin requerir librerías externas.
  """
  try:
    conn = urllib.request.urlopen("https://www.google.com", timeout=3)
    date_header = conn.headers.get("Date")
    if date_header:
      parsed_date = email.utils.parsedate_to_datetime(date_header)
      return parsed_date.replace(tzinfo=None)
  except Exception:
    return None
  return None


def verificar_sincronizacion_reloj():
  """Compara la hora local con la hora global de internet."""
  hora_global = obtener_hora_global_confiable()
  if hora_global:
    hora_local = datetime.utcnow()
    diferencia = abs((hora_local - hora_global).total_seconds())

    # Si la diferencia es mayor a 5 minutos (300 segundos), advertir
    if diferencia > 300:
      return False, (
          "⚠️ Advertencia: El reloj de esta computadora difiere de la hora"
          f" real por {int(diferencia / 60)} minutos. Esto puede afectar la"
          " trazabilidad de tu inventario y Kardex."
      )
  return True, "Reloj sincronizado."


class AppAdministracion(ctk.CTk):

  def __init__(self):
    super().__init__()

    # Asegurar base de datos inicializada
    inicializar_base_datos()

    self.title("ERP Ferretería - Panel de Administración")
    self.geometry("1280x850")

    # Verificar sincronización del reloj del sistema al arrancar
    ok, mensaje_reloj = verificar_sincronizacion_reloj()
    if not ok:
      messagebox.showwarning("Advertencia de Reloj del Sistema", mensaje_reloj)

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
  # 1. PESTAÑA INVENTARIO / PRODUCTOS
  # ==========================================
  def setup_inventario_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_inventario,
        text="Gestión de Productos, Stock, Precios y Encargado de Compra",
        font=("Arial", 16, "bold"),
    )
    titulo.pack(pady=10)

    form_frame = ctk.CTkFrame(self.tab_inventario)
    form_frame.pack(fill="x", padx=20, pady=10)

    ctk.CTkLabel(form_frame, text="SKU / Código:").grid(
        row=0, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_sku = ctk.CTkEntry(
        form_frame, width=150, placeholder_text="#####"
    )
    self.entry_sku.grid(row=0, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Nombre del Producto:").grid(
        row=0, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prod_nombre = ctk.CTkEntry(
        form_frame, width=220, placeholder_text="Producto"
    )
    self.entry_prod_nombre.grid(row=0, column=3, padx=10, pady=5)

    # Cuadro de descripción multilinea
    ctk.CTkLabel(form_frame, text="Descripción:").grid(
        row=1, column=0, padx=10, pady=5, sticky="nw"
    )
    self.text_prod_desc = ctk.CTkTextbox(form_frame, width=220, height=75)
    self.text_prod_desc.grid(row=1, column=1, padx=10, pady=5, sticky="w")

    left_inner = ctk.CTkFrame(form_frame, fg_color="transparent")
    left_inner.grid(row=1, column=2, columnspan=2, sticky="nsew", padx=5)

    ctk.CTkLabel(left_inner, text="Unidad de Medida:").pack(
        anchor="w", padx=5, pady=2
    )
    self.combo_unidad = ctk.CTkComboBox(
        left_inner,
        values=["unidad", "metro", "kg", "litro", "bolsa", "par", "caja"],
        width=200,
    )
    self.combo_unidad.pack(anchor="w", padx=5, pady=2)
    self.combo_unidad.set("unidad")

    # Ubicación y Precios
    loc_frame = ctk.CTkFrame(form_frame)
    loc_frame.grid(row=2, column=0, columnspan=4, sticky="ew", padx=10, pady=5)

    ctk.CTkLabel(loc_frame, text="Pasillo:").grid(
        row=0, column=0, padx=5, pady=5, sticky="w"
    )
    self.entry_pasillo = ctk.CTkEntry(
        loc_frame, width=110, placeholder_text="Pasillo"
    )
    self.entry_pasillo.grid(row=0, column=1, padx=5, pady=5)

    ctk.CTkLabel(loc_frame, text="Estante:").grid(
        row=0, column=2, padx=5, pady=5, sticky="w"
    )
    self.entry_estante = ctk.CTkEntry(
        loc_frame, width=110, placeholder_text="Estante"
    )
    self.entry_estante.grid(row=0, column=3, padx=5, pady=5)

    ctk.CTkLabel(loc_frame, text="P. Compra ($):").grid(
        row=0, column=4, padx=5, pady=5, sticky="w"
    )
    self.entry_costo_ini = ctk.CTkEntry(
        loc_frame, width=95, placeholder_text="0.00"
    )
    self.entry_costo_ini.grid(row=0, column=5, padx=5, pady=5)

    ctk.CTkLabel(loc_frame, text="P. Venta ($):").grid(
        row=0, column=6, padx=5, pady=5, sticky="w"
    )
    self.entry_precio = ctk.CTkEntry(
        loc_frame, width=95, placeholder_text="0.00"
    )
    self.entry_precio.grid(row=0, column=7, padx=5, pady=5)

    ctk.CTkLabel(loc_frame, text="Proveedor:").grid(
        row=0, column=8, padx=5, pady=5, sticky="w"
    )
    self.combo_proveedor_prod = ctk.CTkComboBox(
        loc_frame, values=["Sin proveedor"], width=130
    )
    self.combo_proveedor_prod.grid(row=0, column=9, padx=5, pady=5)
    self.actualizar_combos_proveedores()

    # Datos del Encargado de la Compra
    enc_frame = ctk.CTkFrame(form_frame)
    enc_frame.grid(row=3, column=0, columnspan=4, sticky="ew", padx=10, pady=5)

    ctk.CTkLabel(enc_frame, text="Encargado Compra:").grid(
        row=0, column=0, padx=5, pady=5, sticky="w"
    )
    self.entry_enc_nombre = ctk.CTkEntry(
        enc_frame, width=140, placeholder_text="Nombre completo"
    )
    self.entry_enc_nombre.grid(row=0, column=1, padx=5, pady=5)

    ctk.CTkLabel(enc_frame, text="Doc. Identidad:").grid(
        row=0, column=2, padx=5, pady=5, sticky="w"
    )
    self.entry_enc_doc = ctk.CTkEntry(
        enc_frame, width=110, placeholder_text="DUI / Pasaporte"
    )
    self.entry_enc_doc.grid(row=0, column=3, padx=5, pady=5)

    ctk.CTkLabel(enc_frame, text="Correo:").grid(
        row=0, column=4, padx=5, pady=5, sticky="w"
    )
    self.entry_enc_correo = ctk.CTkEntry(
        enc_frame, width=130, placeholder_text="correo@ferreteria.com"
    )
    self.entry_enc_correo.grid(row=0, column=5, padx=5, pady=5)

    ctk.CTkLabel(enc_frame, text="Teléfono:").grid(
        row=0, column=6, padx=5, pady=5, sticky="w"
    )
    self.entry_enc_tel = ctk.CTkEntry(
        enc_frame, width=105, placeholder_text="Teléfono"
    )
    self.entry_enc_tel.grid(row=0, column=7, padx=5, pady=5)

    # Stock Inicial
    stock_frame = ctk.CTkFrame(form_frame, fg_color="transparent")
    stock_frame.grid(row=4, column=0, columnspan=4, sticky="ew", padx=10, pady=5)

    ctk.CTkLabel(stock_frame, text="Stock Inicial:").pack(side="left", padx=5)
    self.entry_stock_ini = ctk.CTkEntry(
        stock_frame, width=100, placeholder_text="0.00"
    )
    self.entry_stock_ini.pack(side="left", padx=5)

    btn_guardar_prod = ctk.CTkButton(
        stock_frame,
        text="Guardar Producto y Lote Inicial",
        fg_color="green",
        command=self.guardar_producto,
    )
    btn_guardar_prod.pack(side="right", padx=10)

  def actualizar_combos_proveedores(self):
    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()
      cursor.execute("SELECT id, nombre_empresa FROM proveedores")
      provs = cursor.fetchall()
      conn.close()

      self.proveedores_dict = {p[1]: p[0] for p in provs}
      nombres = (
          list(self.proveedores_dict.keys())
          if self.proveedores_dict
          else ["Sin proveedor"]
      )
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
    descripcion = self.text_prod_desc.get("1.0", tk.END).strip()
    unidad = self.combo_unidad.get()
    pasillo = self.entry_pasillo.get().strip()
    estante = self.entry_estante.get().strip()
    precio = self.entry_precio.get().strip()
    costo_txt = self.entry_costo_ini.get().strip()
    stock_txt = self.entry_stock_ini.get().strip()

    enc_nombre = self.entry_enc_nombre.get().strip()
    enc_doc = self.entry_enc_doc.get().strip()
    enc_correo = self.entry_enc_correo.get().strip()
    enc_tel = self.entry_enc_tel.get().strip()

    prov_nombre = self.combo_proveedor_prod.get()
    proveedor_id = (
        self.proveedores_dict.get(prov_nombre, None)
        if (
            hasattr(self, "proveedores_dict") and prov_nombre != "Sin proveedor"
        )
        else None
    )

    if not sku or not nombre or not precio:
      messagebox.showerror(
          "Error", "SKU, Nombre y Precio de Venta son obligatorios."
      )
      return

    try:
      precio_val = float(precio)
      costo_val = float(costo_txt) if costo_txt else 0.0
      stock_val = float(stock_txt) if stock_txt else 0.0
    except ValueError:
      messagebox.showerror(
          "Error", "Precios y stock deben ser números válidos."
      )
      return

    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()

      cursor.execute(
          """
              INSERT INTO productos (sku, codigo_sku, nombre, descripcion, unidad_medida, stock_actual, precio_venta, pasillo, estante, proveedor_id, encargado_nombre, encargado_doc, encargado_correo, encargado_tel)
              VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
          """,
          (
              sku,
              sku,
              nombre,
              descripcion,
              unidad,
              stock_val,
              precio_val,
              pasillo,
              estante,
              proveedor_id,
              enc_nombre,
              enc_doc,
              enc_correo,
              enc_tel,
          ),
      )
      prod_id = cursor.lastrowid

      if stock_val > 0:
        codigo_lote_inicial = f"LOT-INIT-{sku}"
        costo_total_ini = stock_val * costo_val

        cursor.execute(
            """
                INSERT INTO lotes (producto_id, proveedor_id, codigo_lote, costo_unitario, precio_venta, costo_total, cantidad_inicial, cantidad_actual, pasillo, estante, usuario_responsable, encargado_nombre, encargado_doc, encargado_correo, encargado_tel)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                prod_id,
                proveedor_id,
                codigo_lote_inicial,
                costo_val,
                precio_val,
                costo_total_ini,
                stock_val,
                stock_val,
                pasillo,
                estante,
                enc_nombre or "Sistema",
                enc_nombre,
                enc_doc,
                enc_correo,
                enc_tel,
            ),
        )
        lote_id = cursor.lastrowid

        cursor.execute(
            """
                INSERT INTO movimientos (producto_id, lote_id, tipo_movimiento, cantidad, costo_unitario, precio_venta, referencia_id)
                VALUES (?, ?, 'COMPRA_INICIAL', ?, ?, ?, ?)
            """,
            (prod_id, lote_id, stock_val, costo_val, precio_val, prod_id),
        )

      conn.commit()
      conn.close()

      messagebox.showinfo(
          "Éxito", f"Producto '{nombre}' registrado correctamente."
      )
      self.entry_sku.delete(0, tk.END)
      self.entry_prod_nombre.delete(0, tk.END)
      self.text_prod_desc.delete("1.0", tk.END)
      self.entry_pasillo.delete(0, tk.END)
      self.entry_estante.delete(0, tk.END)
      self.entry_precio.delete(0, tk.END)
      self.entry_costo_ini.delete(0, tk.END)
      self.entry_costo_ini.insert(0, "0.00")
      self.entry_stock_ini.delete(0, tk.END)
      self.entry_stock_ini.insert(0, "0")
      self.entry_enc_nombre.delete(0, tk.END)
      self.entry_enc_doc.delete(0, tk.END)
      self.entry_enc_correo.delete(0, tk.END)
      self.entry_enc_tel.delete(0, tk.END)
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
          f"No se pudo registrar el producto: {e}",
      )

  # ==========================================
  # 2. PESTAÑA VER INVENTARIO GENERAL (CON ENCARGADO)
  # ==========================================
  def setup_ver_inventario_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_ver_inventario,
        text="Auditoría General de Inventario, Costos y Encargados",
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
        "costo_compra",
        "precio_venta",
        "pasillo",
        "estante",
        "proveedor",
        "encargado",
        "fecha",
    )
    self.tree_inventario = ttk.Treeview(
        tabla_frame, columns=columns, show="headings", height=18
    )

    self.tree_inventario.heading("id", text="ID")
    self.tree_inventario.heading("sku", text="SKU")
    self.tree_inventario.heading("nombre", text="Nombre del Producto")
    self.tree_inventario.heading("unidad", text="Unidad")
    self.tree_inventario.heading("stock", text="Stock")
    self.tree_inventario.heading("costo_compra", text="P. Compra ($)")
    self.tree_inventario.heading("precio_venta", text="P. Venta ($)")
    self.tree_inventario.heading("pasillo", text="Pasillo")
    self.tree_inventario.heading("estante", text="Estante")
    self.tree_inventario.heading("proveedor", text="Proveedor")
    self.tree_inventario.heading("encargado", text="Encargado Compra")
    self.tree_inventario.heading("fecha", text="Registro")

    self.tree_inventario.column("id", width=35, anchor="center")
    self.tree_inventario.column("sku", width=75, anchor="center")
    self.tree_inventario.column("nombre", width=150, anchor="w")
    self.tree_inventario.column("unidad", width=60, anchor="center")
    self.tree_inventario.column("stock", width=60, anchor="center")
    self.tree_inventario.column("costo_compra", width=85, anchor="e")
    self.tree_inventario.column("precio_venta", width=85, anchor="e")
    self.tree_inventario.column("pasillo", width=65, anchor="center")
    self.tree_inventario.column("estante", width=65, anchor="center")
    self.tree_inventario.column("proveedor", width=120, anchor="w")
    self.tree_inventario.column("encargado", width=130, anchor="w")
    self.tree_inventario.column("fecha", width=110, anchor="center")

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
              SELECT p.id, COALESCE(p.sku, p.codigo_sku), p.nombre, p.unidad_medida, p.stock_actual, 
                     COALESCE((SELECT costo_unitario FROM lotes WHERE producto_id = p.id ORDER BY id DESC LIMIT 1), 0.0),
                     p.precio_venta, p.pasillo, p.estante, COALESCE(pr.nombre_empresa, 'Sin proveedor'), 
                     COALESCE(p.encargado_nombre, 'N/A'), p.fecha_creacion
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
                f"${p[6]:.2f}",
                p[7] or "N/A",
                p[8] or "N/A",
                p[9],
                p[10],
                p[11] or "N/A",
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
  # 3. PESTAÑA INGRESOS POR LOTES (CON DATOS DE ENCARGADO Y PRECIOS)
  # ==========================================
  def setup_compras_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_compras,
        text="Entrada de Mercancía por Lotes y Control Trazable",
        font=("Arial", 16, "bold"),
    )
    titulo.pack(pady=10)

    form_frame = ctk.CTkFrame(self.tab_compras)
    form_frame.pack(fill="x", padx=20, pady=10)

    ctk.CTkLabel(form_frame, text="ID de Recepción:").grid(
        row=0, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_recepcion = ctk.CTkEntry(
        form_frame, placeholder_text="REC-2026-###"
    )
    self.entry_lote_recepcion.grid(row=0, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="ID Producto:").grid(
        row=0, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_prod_id = ctk.CTkEntry(
        form_frame, placeholder_text="ID Numérico"
    )
    self.entry_lote_prod_id.grid(row=0, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="ID Proveedor:").grid(
        row=1, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_prov_id = ctk.CTkEntry(
        form_frame, placeholder_text="ID Proveedor"
    )
    self.entry_lote_prov_id.grid(row=1, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Código de Lote / Factura:").grid(
        row=1, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_codigo_lote = ctk.CTkEntry(
        form_frame, placeholder_text="Ej: LOT-2026-001"
    )
    self.entry_codigo_lote.grid(row=1, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Cantidad Entrante:").grid(
        row=2, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_cant_lote = ctk.CTkEntry(
        form_frame, placeholder_text="0.00"
    )
    self.entry_cant_lote.grid(row=2, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Precio de Compra ($):").grid(
        row=2, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_costo_unit = ctk.CTkEntry(
        form_frame, placeholder_text="0.00"
    )
    self.entry_costo_unit.grid(row=2, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Precio de Venta ($):").grid(
        row=3, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_precio_venta = ctk.CTkEntry(
        form_frame, placeholder_text="0.00"
    )
    self.entry_lote_precio_venta.grid(row=3, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Fecha Fabricación:").grid(
        row=3, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_fecha_fab = ctk.CTkEntry(
        form_frame, placeholder_text="AAAA-MM-DD"
    )
    self.entry_fecha_fab.grid(row=3, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Fecha Caducidad:").grid(
        row=4, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_fecha_cad = ctk.CTkEntry(
        form_frame, placeholder_text="AAAA-MM-DD"
    )
    self.entry_fecha_cad.grid(row=4, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Pasillo:").grid(
        row=4, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_pasillo = ctk.CTkEntry(
        form_frame, placeholder_text="Pasillo"
    )
    self.entry_lote_pasillo.grid(row=4, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Estante:").grid(
        row=5, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_estante = ctk.CTkEntry(
        form_frame, placeholder_text="Estante"
    )
    self.entry_lote_estante.grid(row=5, column=1, padx=10, pady=5)

    # Datos del Encargado de la Compra para este Lote
    ctk.CTkLabel(form_frame, text="Encargado Compra:").grid(
        row=6, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_enc_nombre = ctk.CTkEntry(
        form_frame, placeholder_text="Nombre"
    )
    self.entry_lote_enc_nombre.grid(row=6, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Doc. Identidad:").grid(
        row=6, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_enc_doc = ctk.CTkEntry(
        form_frame, placeholder_text="DUI / Pasaporte"
    )
    self.entry_lote_enc_doc.grid(row=6, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Correo Encargado:").grid(
        row=7, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_enc_correo = ctk.CTkEntry(
        form_frame, placeholder_text="Correo"
    )
    self.entry_lote_enc_correo.grid(row=7, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Teléfono Encargado:").grid(
        row=7, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_enc_tel = ctk.CTkEntry(
        form_frame, placeholder_text="Teléfono"
    )
    self.entry_lote_enc_tel.grid(row=7, column=3, padx=10, pady=5)

    btn_registrar_lote = ctk.CTkButton(
        form_frame,
        text="Registrar Lote, Costos y Precios",
        fg_color="teal",
        command=self.procesar_ingreso_lote,
    )
    btn_registrar_lote.grid(row=8, column=3, padx=10, pady=15, sticky="e")

  def procesar_ingreso_lote(self):
    conn = None
    try:
      id_recepcion = self.entry_lote_recepcion.get().strip()
      p_id = int(self.entry_lote_prod_id.get().strip())
      prov_id = int(self.entry_lote_prov_id.get().strip())
      codigo_lote = self.entry_codigo_lote.get().strip()
      cantidad = float(self.entry_cant_lote.get().strip())
      costo_unit = float(self.entry_costo_unit.get().strip())
      precio_v = float(self.entry_lote_precio_venta.get().strip())
      fecha_fab = self.entry_fecha_fab.get().strip()
      fecha_cad = self.entry_fecha_cad.get().strip()
      pasillo = self.entry_lote_pasillo.get().strip()
      estante = self.entry_lote_estante.get().strip()

      enc_nombre = self.entry_lote_enc_nombre.get().strip()
      enc_doc = self.entry_lote_enc_doc.get().strip()
      enc_correo = self.entry_lote_enc_correo.get().strip()
      enc_tel = self.entry_lote_enc_tel.get().strip()

      if not codigo_lote or not id_recepcion:
        raise ValueError(
            "El ID de recepción y el código de lote son obligatorios."
        )

      costo_total = cantidad * costo_unit

      conn = conectar()
      cursor = conn.cursor()

      cursor.execute(
          """
              INSERT INTO lotes (producto_id, proveedor_id, id_recepcion, codigo_lote, costo_unitario, precio_venta, costo_total, cantidad_inicial, cantidad_actual, fecha_fabricacion, fecha_caducidad, pasillo, estante, usuario_responsable, encargado_nombre, encargado_doc, encargado_correo, encargado_tel)
              VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
          """,
          (
              p_id,
              prov_id,
              id_recepcion,
              codigo_lote,
              costo_unit,
              precio_v,
              costo_total,
              cantidad,
              cantidad,
              fecha_fab,
              fecha_cad,
              pasillo,
              estante,
              enc_nombre or "Sistema",
              enc_nombre,
              enc_doc,
              enc_correo,
              enc_tel,
          ),
      )
      lote_id = cursor.lastrowid

      cursor.execute(
          """
              UPDATE productos 
              SET stock_actual = stock_actual + ?, precio_venta = ?, pasillo = COALESCE(?, pasillo), estante = COALESCE(?, estante)
              WHERE id = ?
          """,
          (
              cantidad,
              precio_v,
              pasillo if pasillo else None,
              estante if estante else None,
              p_id,
          ),
      )

      cursor.execute(
          """
              INSERT INTO movimientos (producto_id, lote_id, tipo_movimiento, cantidad, costo_unitario, precio_venta, referencia_id)
              VALUES (?, ?, 'COMPRA_LOTE', ?, ?, ?, ?)
          """,
          (p_id, lote_id, cantidad, costo_unit, precio_v, p_id),
      )

      conn.commit()
      conn.close()

      messagebox.showinfo(
          "Éxito",
          f"Lote registrado correctamente.\nCosto Total: ${costo_total:.2f}",
      )

      self.entry_lote_recepcion.delete(0, tk.END)
      self.entry_lote_prod_id.delete(0, tk.END)
      self.entry_lote_prov_id.delete(0, tk.END)
      self.entry_codigo_lote.delete(0, tk.END)
      self.entry_cant_lote.delete(0, tk.END)
      self.entry_costo_unit.delete(0, tk.END)
      self.entry_lote_precio_venta.delete(0, tk.END)
      self.entry_fecha_fab.delete(0, tk.END)
      self.entry_fecha_cad.delete(0, tk.END)
      self.entry_lote_pasillo.delete(0, tk.END)
      self.entry_lote_estante.delete(0, tk.END)
      self.entry_lote_enc_nombre.delete(0, tk.END)
      self.entry_lote_enc_doc.delete(0, tk.END)
      self.entry_lote_enc_correo.delete(0, tk.END)
      self.entry_lote_enc_tel.delete(0, tk.END)

      self.cargar_inventario_general()

    except Exception as e:
      if conn:
        try:
          conn.close()
        except:
          pass
      messagebox.showerror(
          "Error", f"Verifique los datos ingresados. Detalles: {e}"
      )

  # ==========================================
  # 4. PESTAÑA REGISTRAR PROVEEDOR
  # ==========================================
  def setup_proveedores_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_proveedores,
        text="Registro Completo de Proveedores",
        font=("Arial", 16, "bold"),
    )
    titulo.pack(pady=10)

    form_frame = ctk.CTkFrame(self.tab_proveedores)
    form_frame.pack(fill="x", padx=20, pady=10)

    ctk.CTkLabel(form_frame, text="Empresa Proveedora:").grid(
        row=0, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_empresa = ctk.CTkEntry(form_frame, width=220)
    self.entry_prov_empresa.grid(row=0, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="ID Fiscal (NIT/NRC):").grid(
        row=0, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_idfiscal = ctk.CTkEntry(form_frame, width=220)
    self.entry_prov_idfiscal.grid(row=0, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Dirección Física:").grid(
        row=1, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_dir = ctk.CTkEntry(form_frame, width=220)
    self.entry_prov_dir.grid(row=1, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Nombre Contacto:").grid(
        row=1, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_contacto = ctk.CTkEntry(form_frame, width=220)
    self.entry_prov_contacto.grid(row=1, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Teléfono:").grid(
        row=2, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_tel = ctk.CTkEntry(form_frame, width=220)
    self.entry_prov_tel.grid(row=2, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Correo Electrónico:").grid(
        row=2, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_correo = ctk.CTkEntry(form_frame, width=220)
    self.entry_prov_correo.grid(row=2, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Plazos de Pago y Crédito:").grid(
        row=3, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_plazos = ctk.CTkEntry(
        form_frame, width=220, placeholder_text="Ej: 30 días"
    )
    self.entry_prov_plazos.grid(row=3, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Tiempos de Entrega:").grid(
        row=3, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_tiempos = ctk.CTkEntry(
        form_frame, width=220, placeholder_text="Ej: 3 a 5 días"
    )
    self.entry_prov_tiempos.grid(row=3, column=3, padx=10, pady=5)

    btn_guardar_prov = ctk.CTkButton(
        form_frame,
        text="Guardar Proveedor",
        fg_color="green",
        command=self.guardar_proveedor,
    )
    btn_guardar_prov.grid(row=4, column=3, padx=10, pady=15, sticky="e")

  def guardar_proveedor(self):
    empresa = self.entry_prov_empresa.get().strip()
    id_fiscal = self.entry_prov_idfiscal.get().strip()
    direccion = self.entry_prov_dir.get().strip()
    contacto = self.entry_prov_contacto.get().strip()
    tel = self.entry_prov_tel.get().strip()
    correo = self.entry_prov_correo.get().strip()
    plazos = self.entry_prov_plazos.get().strip()
    tiempos = self.entry_prov_tiempos.get().strip()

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
              INSERT INTO proveedores (nombre_empresa, id_fiscal, direccion, nombre_contacto, telefono, correo, plazos_pago, tiempos_entrega)
              VALUES (?, ?, ?, ?, ?, ?, ?, ?)
          """,
          (
              empresa,
              id_fiscal,
              direccion,
              contacto,
              tel,
              correo,
              plazos,
              tiempos,
          ),
      )
      conn.commit()
      conn.close()

      messagebox.showinfo("Éxito", f"Proveedor '{empresa}' guardado con éxito.")
      self.entry_prov_empresa.delete(0, tk.END)
      self.entry_prov_idfiscal.delete(0, tk.END)
      self.entry_prov_dir.delete(0, tk.END)
      self.entry_prov_contacto.delete(0, tk.END)
      self.entry_prov_tel.delete(0, tk.END)
      self.entry_prov_correo.delete(0, tk.END)
      self.entry_prov_plazos.delete(0, tk.END)
      self.entry_prov_tiempos.delete(0, tk.END)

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
        text="Directorio General de Proveedores y Condiciones Comerciales",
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

    columns = (
        "id",
        "empresa",
        "id_fiscal",
        "direccion",
        "contacto",
        "telefono",
        "correo",
        "plazos",
        "tiempos",
    )
    self.tree_proveedores = ttk.Treeview(
        tabla_frame, columns=columns, show="headings", height=18
    )

    self.tree_proveedores.heading("id", text="ID")
    self.tree_proveedores.heading("empresa", text="Empresa")
    self.tree_proveedores.heading("id_fiscal", text="ID Fiscal")
    self.tree_proveedores.heading("direccion", text="Dirección")
    self.tree_proveedores.heading("contacto", text="Contacto")
    self.tree_proveedores.heading("telefono", text="Teléfono")
    self.tree_proveedores.heading("correo", text="Correo")
    self.tree_proveedores.heading("plazos", text="Plazos Pago")
    self.tree_proveedores.heading("tiempos", text="Tiempos Entrega")

    self.tree_proveedores.column("id", width=35, anchor="center")
    self.tree_proveedores.column("empresa", width=150, anchor="w")
    self.tree_proveedores.column("id_fiscal", width=100, anchor="center")
    self.tree_proveedores.column("direccion", width=160, anchor="w")
    self.tree_proveedores.column("contacto", width=120, anchor="w")
    self.tree_proveedores.column("telefono", width=95, anchor="center")
    self.tree_proveedores.column("correo", width=150, anchor="w")
    self.tree_proveedores.column("plazos", width=100, anchor="center")
    self.tree_proveedores.column("tiempos", width=110, anchor="center")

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
          "SELECT id, nombre_empresa, id_fiscal, direccion, nombre_contacto,"
          " telefono, correo, plazos_pago, tiempos_entrega FROM proveedores"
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
                p[5] or "N/A",
                p[6] or "N/A",
                p[7] or "N/A",
                p[8] or "N/A",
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
  # 6. PESTAÑA HISTORIAL Y MOVIMIENTOS (KARDEX / CALENDARIO)
  # ==========================================
  def setup_movimientos_tab(self):
    titulo = ctk.CTkLabel(
        self.tab_movimientos,
        text=(
            "Historial Completo de Movimientos, Entradas, Ventas y Calendario"
        ),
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

    ctk.CTkLabel(
        filter_frame, text="Buscar (SKU / Producto / Fecha YYYY-MM-DD):"
    ).grid(row=0, column=2, padx=10, pady=8, sticky="w")
    self.entry_filtro_busqueda = ctk.CTkEntry(
        filter_frame, width=200, placeholder_text="Ej: 2026-04 o SKU"
    )
    self.entry_filtro_busqueda.grid(row=0, column=3, padx=10, pady=8)

    btn_buscar_mov = ctk.CTkButton(
        filter_frame,
        text="🔍 Buscar en Registro",
        fg_color="teal",
        command=self.cargar_movimientos,
    )
    btn_buscar_mov.grid(row=0, column=4, padx=15, pady=8)

    tabla_frame = ctk.CTkFrame(self.tab_movimientos)
    tabla_frame.pack(fill="both", expand=True, padx=20, pady=10)

    columns = (
        "id",
        "fecha",
        "tipo",
        "producto",
        "cantidad",
        "costo",
        "precio_venta",
        "lote",
        "responsable",
        "referencia",
    )
    self.tree_movimientos = ttk.Treeview(
        tabla_frame, columns=columns, show="headings", height=16
    )

    self.tree_movimientos.heading("id", text="ID")
    self.tree_movimientos.heading("fecha", text="Fecha y Hora")
    self.tree_movimientos.heading("tipo", text="Tipo Movimiento")
    self.tree_movimientos.heading("producto", text="Producto (SKU - Nombre)")
    self.tree_movimientos.heading("cantidad", text="Cantidad")
    self.tree_movimientos.heading("costo", text="Costo Unit. ($)")
    self.tree_movimientos.heading("precio_venta", text="P. Venta ($)")
    self.tree_movimientos.heading("lote", text="Lote / Recepción")
    self.tree_movimientos.heading("responsable", text="Encargado / Responsable")
    self.tree_movimientos.heading("referencia", text="Ref. ID")

    self.tree_movimientos.column("id", width=35, anchor="center")
    self.tree_movimientos.column("fecha", width=140, anchor="center")
    self.tree_movimientos.column("tipo", width=125, anchor="center")
    self.tree_movimientos.column("producto", width=220, anchor="w")
    self.tree_movimientos.column("cantidad", width=70, anchor="center")
    self.tree_movimientos.column("costo", width=90, anchor="e")
    self.tree_movimientos.column("precio_venta", width=90, anchor="e")
    self.tree_movimientos.column("lote", width=110, anchor="center")
    self.tree_movimientos.column("responsable", width=140, anchor="w")
    self.tree_movimientos.column("referencia", width=60, anchor="center")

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
          SELECT m.id, m.fecha, m.tipo_movimiento, p.codigo_sku || ' - ' || p.nombre, m.cantidad, m.costo_unitario, m.precio_venta,
                 COALESCE(l.id_recepcion, l.codigo_lote, 'N/A'), COALESCE(l.encargado_nombre, l.usuario_responsable, 'Sistema'), m.referencia_id
          FROM movimientos m
          JOIN productos p ON m.producto_id = p.id
          LEFT JOIN lotes l ON m.lote_id = l.id
          WHERE 1=1
      """
      params = []

      if tipo_sel != "TODOS":
        query += " AND m.tipo_movimiento = ?"
        params.append(tipo_sel)

      if busqueda:
        query += " AND (p.codigo_sku LIKE ? OR p.nombre LIKE ? OR m.fecha LIKE ? OR l.id_recepcion LIKE ?)"
        like_term = f"%{busqueda}%"
        params.extend([like_term, like_term, like_term, like_term])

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
                f"${m[6]:.2f}" if m[6] is not None else "$0.00",
                m[7],
                m[8],
                m[9] or "N/A",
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
        text="Configuración de la Empresa, Datos Fiscales y Logotipo",
        font=("Arial", 16, "bold"),
    )
    titulo.pack(pady=10)

    info_lbl = ctk.CTkLabel(
        self.tab_config,
        text=(
            "Estos datos y el logotipo aparecen en facturas PDF, interfaces de"
            " despacho e inventario."
        ),
        text_color="gray",
    )
    info_lbl.pack(pady=5)

    form_frame = ctk.CTkFrame(self.tab_config)
    form_frame.pack(fill="x", padx=20, pady=10)

    ctk.CTkLabel(form_frame, text="Nombre del Negocio:").grid(
        row=0, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_cfg_nombre = ctk.CTkEntry(form_frame, width=280)
    self.entry_cfg_nombre.grid(
        row=0, column=1, padx=10, pady=5, columnspan=2, sticky="w"
    )

    ctk.CTkLabel(form_frame, text="NIT / NRC Fiscal:").grid(
        row=1, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_cfg_nit = ctk.CTkEntry(form_frame, width=280)
    self.entry_cfg_nit.grid(
        row=1, column=1, padx=10, pady=5, columnspan=2, sticky="w"
    )

    ctk.CTkLabel(form_frame, text="Teléfono:").grid(
        row=2, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_cfg_tel = ctk.CTkEntry(form_frame, width=280)
    self.entry_cfg_tel.grid(
        row=2, column=1, padx=10, pady=5, columnspan=2, sticky="w"
    )

    ctk.CTkLabel(form_frame, text="Dirección:").grid(
        row=3, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_cfg_dir = ctk.CTkEntry(form_frame, width=350)
    self.entry_cfg_dir.grid(
        row=3, column=1, padx=10, pady=5, columnspan=2, sticky="w"
    )

    ctk.CTkLabel(form_frame, text="Ruta del Logotipo / Icono:").grid(
        row=4, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_cfg_logo = ctk.CTkEntry(
        form_frame, width=260, placeholder_text="Seleccione archivo..."
    )
    self.entry_cfg_logo.grid(row=4, column=1, padx=10, pady=5, sticky="w")

    btn_explorar = ctk.CTkButton(
        form_frame,
        text="📁 Explorar",
        width=80,
        fg_color="gray",
        command=self.explorar_logo,
    )
    btn_explorar.grid(row=4, column=2, padx=5, pady=5, sticky="w")

    btn_actualizar_cfg = ctk.CTkButton(
        form_frame,
        text="Guardar Cambios de Empresa",
        fg_color="blue",
        command=self.guardar_configuracion,
    )
    btn_actualizar_cfg.grid(row=5, column=2, padx=10, pady=15, sticky="e")

    self.cargar_configuracion_actual()

  def explorar_logo(self):
    archivo = filedialog.askopenfilename(
        title="Seleccionar Logotipo o Icono",
        filetypes=[
            ("Archivos de Imagen", "*.png *.jpg *.jpeg *.ico"),
            ("Todos los archivos", "*.*"),
        ],
    )
    if archivo:
      self.entry_cfg_logo.delete(0, tk.END)
      self.entry_cfg_logo.insert(0, archivo)

  def cargar_configuracion_actual(self):
    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()
      cursor.execute(
          "SELECT nombre_empresa, nit_nrc, telefono, direccion, logo_path FROM"
          " configuracion_empresa LIMIT 1"
      )
      res = cursor.fetchone()
      conn.close()
      if res:
        self.entry_cfg_nombre.insert(0, res[0] or "")
        self.entry_cfg_nit.insert(0, res[1] or "")
        self.entry_cfg_tel.insert(0, res[2] or "")
        self.entry_cfg_dir.insert(0, res[3] or "")
        self.entry_cfg_logo.insert(0, res[4] or "")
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
    logo_path = self.entry_cfg_logo.get().strip()

    conn = None
    try:
      conn = conectar()
      cursor = conn.cursor()
      cursor.execute(
          """
              UPDATE configuracion_empresa 
              SET nombre_empresa = ?, nit_nrc = ?, telefono = ?, direccion = ?, logo_path = ?
              WHERE id = 1
          """,
          (nombre, nit, tel, dir_emp, logo_path),
      )
      conn.commit()
      conn.close()
      messagebox.showinfo(
          "Éxito",
          "Configuración de la empresa y logotipo actualizados correctamente.",
      )
    except Exception as e:
      if conn:
        try:
          conn.close()
        except:
          pass
      messagebox.showerror(
          "Error", f"No se pudo guardar la configuración: {e}"
      )


# ==========================================
# BLOQUE DE ARRANQUE
# ==========================================
if __name__ == "__main__":
  app = AppAdministracion()
  app.mainloop()