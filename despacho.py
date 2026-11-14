from datetime import datetime
import os
import tkinter as tk
from tkinter import messagebox, ttk
import customtkinter as ctk
from database import conectar, inicializar_base_datos
import logic

# Configuración inicial
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


class AppDespacho(ctk.CTk):

  def __init__(self):
    super().__init__()

    # Asegurar base de datos inicializada antes de cargar la interfaz
    inicializar_base_datos()

    self.title("Ferretería - Módulo de Mostrador y Despacho")
    self.geometry("1200x750")

    self.carrito = []  # Lista de dicts

    # Layout Principal
    self.grid_columnconfigure(0, weight=3)
    self.grid_columnconfigure(1, weight=2)
    self.grid_rowconfigure(0, weight=1)

    self.setup_panel_izquierdo()
    self.setup_panel_derecho()
    self.cargar_productos_catalogo()

  # ==========================================
  # PANEL IZQUIERDO: PRODUCTOS Y CARRITO
  # ==========================================
  def setup_panel_izquierdo(self):
    frame_izq = ctk.CTkFrame(self)
    frame_izq.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
    frame_izq.grid_rowconfigure(2, weight=1)
    frame_izq.grid_columnconfigure(0, weight=1)

    # 1. Buscador rápido
    search_frame = ctk.CTkFrame(frame_izq, fg_color="transparent")
    search_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=10)

    ctk.CTkLabel(search_frame, text="Buscar Producto:", font=("Arial", 12, "bold")).pack(
        side="left", padx=5
    )
    self.entry_buscar = ctk.CTkEntry(
        search_frame, placeholder_text="SKU o Nombre...", width=250
    )
    self.entry_buscar.pack(side="left", padx=5)
    self.entry_buscar.bind("<KeyRelease>", self.filtrar_productos)

    # 2. Catálogo de Productos Disponibles (Tabla visual)
    cat_frame = ctk.CTkFrame(frame_izq)
    cat_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)

    columns = (
        "id",
        "sku",
        "nombre",
        "unidad",
        "stock",
        "precio",
        "ubicacion",
    )
    self.tree_catalogo = ttk.Treeview(
        cat_frame, columns=columns, show="headings", height=8
    )

    self.tree_catalogo.heading("id", text="ID")
    self.tree_catalogo.heading("sku", text="SKU")
    self.tree_catalogo.heading("nombre", text="Producto")
    self.tree_catalogo.heading("unidad", text="Unidad")
    self.tree_catalogo.heading("stock", text="Stock")
    self.tree_catalogo.heading("precio", text="Precio ($)")
    self.tree_catalogo.heading("ubicacion", text="Ubicación")

    self.tree_catalogo.column("id", width=30, anchor="center")
    self.tree_catalogo.column("sku", width=70, anchor="center")
    self.tree_catalogo.column("nombre", width=180, anchor="w")
    self.tree_catalogo.column("unidad", width=60, anchor="center")
    self.tree_catalogo.column("stock", width=60, anchor="center")
    self.tree_catalogo.column("precio", width=70, anchor="e")
    self.tree_catalogo.column("ubicacion", width=90, anchor="center")

    self.tree_catalogo.pack(side="left", fill="both", expand=True, padx=5, pady=5)

    # Botón agregar al carrito
    btn_agregar = ctk.CTkButton(
        frame_izq,
        text="Agregar al Carrito ➔",
        fg_color="green",
        command=self.agregar_al_carrito,
    )
    btn_agregar.grid(row=2, column=0, sticky="ew", padx=10, pady=5)

    # 3. Carrito de Ventas Actual
    cart_frame = ctk.CTkFrame(frame_izq)
    cart_frame.grid(row=3, column=0, sticky="nsew", padx=10, pady=10)

    ctk.CTkLabel(
        cart_frame,
        text="Carrito de Compras Actual",
        font=("Arial", 14, "bold"),
    ).pack(anchor="w", padx=10, pady=5)

    cart_cols = ("id", "nombre", "unidad", "cantidad", "precio", "subtotal")
    self.tree_carrito = ttk.Treeview(
        cart_frame, columns=cart_cols, show="headings", height=8
    )

    self.tree_carrito.heading("id", text="ID")
    self.tree_carrito.heading("nombre", text="Producto")
    self.tree_carrito.heading("unidad", text="Unidad")
    self.tree_carrito.heading("cantidad", text="Cant.")
    self.tree_carrito.heading("precio", text="P. Unit")
    self.tree_carrito.heading("subtotal", text="Subtotal")

    self.tree_carrito.column("id", width=30, anchor="center")
    self.tree_carrito.column("nombre", width=180, anchor="w")
    self.tree_carrito.column("unidad", width=60, anchor="center")
    self.tree_carrito.column("cantidad", width=60, anchor="center")
    self.tree_carrito.column("precio", width=70, anchor="e")
    self.tree_carrito.column("subtotal", width=70, anchor="e")

    self.tree_carrito.pack(
        side="left", fill="both", expand=True, padx=5, pady=5
    )

    btn_quitar = ctk.CTkButton(
        cart_frame,
        text="Quitar Selección",
        fg_color="crimson",
        command=self.quitar_del_carrito,
    )
    btn_quitar.pack(side="bottom", padx=5, pady=5)

  # ==========================================
  # PANEL DERECHO: CLIENTES Y COBRO
  # ==========================================
  def setup_panel_derecho(self):
    frame_der = ctk.CTkFrame(self)
    frame_der.grid(row=0, column=1, sticky="nsew", padx=10, pady=10)

    ctk.CTkLabel(
        frame_der, text="Datos del Cliente y Cobro", font=("Arial", 16, "bold")
    ).pack(pady=15)

    # Datos Cliente
    cli_frame = ctk.CTkFrame(frame_der)
    cli_frame.pack(fill="x", padx=10, pady=5)

    ctk.CTkLabel(
        cli_frame, text="Buscar Cliente por Documento (DUI/NIT):", font=("Arial", 11)
    ).pack(anchor="w", padx=10, pady=2)
    
    self.entry_cli_doc = ctk.CTkEntry(
        cli_frame, placeholder_text="Número de documento..."
    )
    self.entry_cli_doc.pack(fill="x", padx=10, pady=5)

    btn_buscar_cli = ctk.CTkButton(
        cli_frame, text="Buscar Cliente", command=self.buscar_cliente
    )
    btn_buscar_cli.pack(padx=10, pady=5)

    self.lbl_cli_info = ctk.CTkLabel(
        cli_frame,
        text="Cliente: Consumidor Final (Sin registrar)",
        text_color="gray",
        font=("Arial", 11, "italic"),
    )
    self.lbl_cli_info.pack(anchor="w", padx=10, pady=5)
    self.cliente_id_seleccionado = None

    btn_nuevo_cli = ctk.CTkButton(
        cli_frame,
        text="+ Registrar Cliente Rápido",
        fg_color="teal",
        command=self.abrir_ventana_nuevo_cliente,
    )
    btn_nuevo_cli.pack(padx=10, pady=5)

    # Opciones de Facturación
    fact_frame = ctk.CTkFrame(frame_der)
    fact_frame.pack(fill="x", padx=10, pady=10)

    ctk.CTkLabel(fact_frame, text="Tipo de Comprobante:").pack(
        anchor="w", padx=10, pady=2
    )
    self.combo_comprobante = ctk.CTkComboBox(
        fact_frame, values=["CONSUMIDOR_FINAL", "CREDITO_FISCAL"]
    )
    self.combo_comprobante.pack(fill="x", padx=10, pady=5)
    self.combo_comprobante.set("CONSUMIDOR_FINAL")

    ctk.CTkLabel(fact_frame, text="Forma de Pago:").pack(
        anchor="w", padx=10, pady=2
    )
    self.combo_pago = ctk.CTkComboBox(
        fact_frame, values=["EFECTIVO", "TARJETA", "TRANSFERENCIA", "CREDITO"]
    )
    self.combo_pago.pack(fill="x", padx=10, pady=5)
    self.combo_pago.set("EFECTIVO")

    # Resumen de Totales
    total_frame = ctk.CTkFrame(frame_der, fg_color="transparent")
    total_frame.pack(fill="x", padx=10, pady=15)

    self.lbl_subtotal = ctk.CTkLabel(
        total_frame, text="Subtotal: $0.00", font=("Arial", 14)
    )
    self.lbl_subtotal.pack(anchor="e", padx=10)

    self.lbl_iva = ctk.CTkLabel(
        total_frame, text="IVA (13%): $0.00", font=("Arial", 14)
    )
    self.lbl_iva.pack(anchor="e", padx=10)

    self.lbl_total = ctk.CTkLabel(
        total_frame, text="TOTAL: $0.00", font=("Arial", 18, "bold")
    )
    self.lbl_total.pack(anchor="e", padx=10, pady=5)

    # Botón Procesar Venta
    btn_cobrar = ctk.CTkButton(
        frame_der,
        text="PROCESAR VENTA Y GENERAR PDF",
        fg_color="green",
        height=45,
        font=("Arial", 14, "bold"),
        command=self.procesar_cobro,
    )
    btn_cobrar.pack(fill="x", padx=10, pady=10)

  # ==========================================
  # FUNCIONALIDADES Y LOGICA DE MOSTRADOR
  # ==========================================
  def cargar_productos_catalogo(self, filtro=""):
    for row in self.tree_catalogo.get_children():
      self.tree_catalogo.delete(row)

    conn = conectar()
    cursor = conn.cursor()
    if filtro:
      cursor.execute(
          """
                SELECT id, codigo_sku, nombre, unidad_medida, stock_actual, precio_venta, ubicacion
                FROM productos WHERE nombre LIKE ? OR codigo_sku LIKE ?
            """,
          (f"%{filtro}%", f"%{filtro}%"),
      )
    else:
      cursor.execute(
          """
                SELECT id, codigo_sku, nombre, unidad_medida, stock_actual, precio_venta, ubicacion
                FROM productos
            """
      )

    productos = cursor.fetchall()
    conn.close()

    for p in productos:
      self.tree_catalogo.insert(
          "",
          tk.END,
          values=(p[0], p[1], p[2], p[3], f"{p[4]:.2f}", f"${p[5]:.2f}", p[6]),
      )

  def filtrar_productos(self, event):
    texto = self.entry_buscar.get().strip()
    self.cargar_productos_catalogo(texto)

  def agregar_al_carrito(self):
    selected_item = self.tree_catalogo.selection()
    if not selected_item:
      messagebox.showwarning(
          "Aviso", "Seleccione un producto del catálogo primero."
      )
      return

    item_data = self.tree_catalogo.item(selected_item[0])["values"]
    p_id, sku, nombre, unidad, stock_disp, precio_str, ubic = item_data
    precio = float(precio_str.replace("$", ""))
    stock_disp = float(stock_disp)

    dialog = ctk.CTkInputDialog(
        text=(
            f"Ingrese cantidad para '{nombre}'\n(Disponible: {stock_disp}"
            f" {unidad}):"
        ),
        title="Cantidad a Vender",
    )
    cantidad_str = dialog.get_input()

    if not cantidad_str:
      return

    try:
      cantidad = float(cantidad_str)
      if cantidad <= 0:
        raise ValueError()
    except ValueError:
      messagebox.showerror(
          "Error", "Ingrese una cantidad numérica válida mayor a 0."
      )
      return

    if cantidad > stock_disp:
      messagebox.showerror(
          "Stock Insuficiente",
          f"Solo hay {stock_disp} {unidad}(s) disponibles en inventario.",
      )
      return

    for item in self.carrito:
      if item["producto_id"] == p_id:
        if (item["cantidad"] + cantidad) > stock_disp:
          messagebox.showerror(
              "Error", "La cantidad total supera el stock disponible."
          )
          return
        item["cantidad"] += cantidad
        self.actualizar_vista_carrito()
        return

    self.carrito.append({
        "producto_id": p_id,
        "nombre": nombre,
        "unidad": unidad,
        "cantidad": cantidad,
        "precio_unitario": precio,
    })
    self.actualizar_vista_carrito()

  def quitar_del_carrito(self):
    selected_item = self.tree_carrito.selection()
    if not selected_item:
      messagebox.showwarning("Aviso", "Seleccione un ítem del carrito a quitar.")
      return

    index = self.tree_carrito.index(selected_item[0])
    self.carrito.pop(index)
    self.actualizar_vista_carrito()

  def actualizar_vista_carrito(self):
    for row in self.tree_carrito.get_children():
      self.tree_carrito.delete(row)

    subtotal_general = 0.0

    for item in self.carrito:
      subtotal_linea = item["cantidad"] * item["precio_unitario"]
      subtotal_general += subtotal_linea
      self.tree_carrito.insert(
          "",
          tk.END,
          values=(
              item["producto_id"],
              item["nombre"],
              item["unidad"],
              f"{item['cantidad']}",
              f"${item['precio_unitario']:.2f}",
              f"${subtotal_linea:.2f}",
          ),
      )

    iva = subtotal_general * 0.13
    total = subtotal_general + iva

    self.lbl_subtotal.configure(text=f"Subtotal: ${subtotal_general:.2f}")
    self.lbl_iva.configure(text=f"IVA (13%): ${iva:.2f}")
    self.lbl_total.configure(text=f"TOTAL: ${total:.2f}")

  def buscar_cliente(self):
    doc = self.entry_cli_doc.get().strip()
    if not doc:
      messagebox.showwarning("Aviso", "Ingrese un número de documento a buscar.")
      return

    conn = conectar()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT id, nombre, numero_documento FROM clientes WHERE numero_documento = ?",
        (doc,),
    )
    cli = cursor.fetchone()
    conn.close()

    if cli:
      self.cliente_id_seleccionado = cli[0]
      self.lbl_cli_info.configure(
          text=f"Cliente: {cli[1]} (Doc: {cli[2]})", text_color="green"
      )
      messagebox.showinfo(
          "Encontrado", f"Cliente '{cli[1]}' seleccionado correctamente."
      )
    else:
      self.cliente_id_seleccionado = None
      self.lbl_cli_info.configure(
          text="Cliente no encontrado (Se registrará como Consumidor Final)",
          text_color="orange",
      )
      messagebox.showwarning(
          "No Encontrado",
          "No existe un cliente con ese documento. Puede registrarlo abajo.",
      )

  def abrir_ventana_nuevo_cliente(self):
    top = ctk.CTkToplevel(self)
    top.title("Registro Rápido de Cliente")
    top.geometry("400x450")

    ctk.CTkLabel(top, text="Registrar Nuevo Cliente", font=("Arial", 14, "bold")).pack(pady=10)

    ctk.CTkLabel(top, text="Nombre Completo / Razón Social:").pack(anchor="w", padx=20)
    e_nombre = ctk.CTkEntry(top, width=350)
    e_nombre.pack(padx=20, pady=5)

    ctk.CTkLabel(top, text="Tipo Documento (DUI/NIT):").pack(anchor="w", padx=20)
    e_tipo = ctk.CTkEntry(top, width=350)
    e_tipo.insert(0, "DUI")
    e_tipo.pack(padx=20, pady=5)

    ctk.CTkLabel(top, text="Número de Documento:").pack(anchor="w", padx=20)
    e_doc = ctk.CTkEntry(top, width=350)
    e_doc.pack(padx=20, pady=5)

    ctk.CTkLabel(top, text="NRC (Para Crédito Fiscal opcional):").pack(anchor="w", padx=20)
    e_nrc = ctk.CTkEntry(top, width=350)
    e_nrc.pack(padx=20, pady=5)

    ctk.CTkLabel(top, text="Teléfono:").pack(anchor="w", padx=20)
    e_tel = ctk.CTkEntry(top, width=350)
    e_tel.pack(padx=20, pady=5)

    def guardar_y_seleccionar():
      nom = e_nombre.get().strip()
      t_doc = e_tipo.get().strip()
      num_doc = e_doc.get().strip()
      nrc = e_nrc.get().strip()
      tel = e_tel.get().strip()

      if not nom or not num_doc:
        messagebox.showerror("Error", "Nombre y Número de Documento son obligatorios.")
        return

      try:
        conn = conectar()
        cursor = conn.cursor()
        cursor.execute(
            """
                    INSERT INTO clientes (nombre, tipo_documento, numero_documento, nrc, telefono)
                    VALUES (?, ?, ?, ?, ?)
                """,
            (nom, t_doc, num_doc, nrc, tel),
        )
        conn.commit()
        nuevo_id = cursor.lastrowid
        conn.close()

        self.cliente_id_seleccionado = nuevo_id
        self.lbl_cli_info.configure(
            text=f"Cliente: {nom} (Doc: {num_doc})", text_color="green"
        )
        messagebox.showinfo("Éxito", "Cliente registrado y seleccionado con éxito.")
        top.destroy()
      except Exception as e:
        messagebox.showerror("Error", f"No se pudo guardar el cliente (Documento duplicado?): {e}")

    btn_save = ctk.CTkButton(top, text="Guardar y Seleccionar", fg_color="green", command=guardar_y_seleccionar)
    btn_save.pack(pady=15)

  def procesar_cobro(self):
    if not self.carrito:
      messagebox.showwarning("Aviso", "El carrito de compras está vacío.")
      return

    tipo_comp = self.combo_comprobante.get()
    forma_pago = self.combo_pago.get()

    try:
      venta_id, num_factura = logic.procesar_venta_fifo(
          cliente_id=self.cliente_id_seleccionado,
          tipo_comprobante=tipo_comp,
          forma_pago=forma_pago,
          carrito_items=self.carrito,
          usuario="Mostrador",
      )

      nombre_pdf = f"Factura_{num_factura}.pdf"
      logic.generar_factura_pdf(venta_id, ruta_salida=nombre_pdf)

      messagebox.showinfo(
          "¡Venta Exitosa!",
          f"Venta procesada correctamente.\nFactura N°: {num_factura}\nPDF generado:"
          f" {nombre_pdf}",
      )

      self.carrito = []
      self.actualizar_vista_carrito()
      self.cargar_productos_catalogo()

    except Exception as e:
      messagebox.showerror("Error al Procesar Venta", f"Detalles del error: {e}")


if __name__ == "__main__":
  app = AppDespacho()
  app.mainloop()