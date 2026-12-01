import os
import tkinter as tk
from tkinter import messagebox, ttk

import customtkinter as ctk
from PIL import Image, ImageDraw

from database import inicializar_base_datos
import logic
from logic import ErrorNegocio

# Configuración inicial
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


def crear_icono_despacho(color_fondo="#1f6aa5", size=(36, 36)):
  img = Image.new("RGBA", size, (0, 0, 0, 0))
  draw = ImageDraw.Draw(img)
  w, h = size
  draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=8, fill=color_fondo)
  pad = max(7, w // 4)
  draw.ellipse([pad, pad, w - pad, h - pad], outline="white", width=2)
  return ctk.CTkImage(light_image=img, dark_image=img, size=size)


def cargar_logo_despacho(ruta_logo, size=(42, 42)):
  ruta_resuelta = logic.resolver_ruta_imagen_producto(ruta_logo) if ruta_logo else ""
  if ruta_resuelta and os.path.isfile(ruta_resuelta):
    try:
      img = Image.open(ruta_resuelta).convert("RGBA")
      return ctk.CTkImage(light_image=img, dark_image=img, size=size)
    except Exception:
      pass
  return crear_icono_despacho("#1f6aa5", size=size)


def cargar_foto_referencia(ruta_imagen, size=(125, 125)):
  ruta_resuelta = logic.resolver_ruta_imagen_producto(ruta_imagen) if ruta_imagen else ""
  if ruta_resuelta and os.path.isfile(ruta_resuelta):
    try:
      img = Image.open(ruta_resuelta).convert("RGBA")
      img.thumbnail(size, Image.Resampling.LANCZOS)
      lienzo = Image.new("RGBA", size, (40, 44, 52, 255))
      offset = ((size[0] - img.width) // 2, (size[1] - img.height) // 2)
      lienzo.paste(img, offset, img)
      return ctk.CTkImage(light_image=lienzo, dark_image=lienzo, size=size)
    except Exception:
      pass
  img = Image.new("RGBA", size, (55, 65, 75, 255))
  draw = ImageDraw.Draw(img)
  w, h = size
  draw.rectangle([6, 6, w - 7, h - 7], outline="#90a4ae", width=2)
  return ctk.CTkImage(light_image=img, dark_image=img, size=size)


class AppDespacho(ctk.CTk):

  def __init__(self):
    super().__init__()

    # Asegurar base de datos inicializada antes de cargar la interfaz
    inicializar_base_datos()

    self.title("Ferretería - Módulo de Mostrador y Despacho")
    self.geometry("1240x800")

    self.carrito = []  # Lista de dicts
    self.clientes_encontrados = []
    self._mapa_fotos = {}
    self.foto_ref_img = None

    # Layout Principal
    self.grid_columnconfigure(0, weight=3)
    self.grid_columnconfigure(1, weight=2)
    self.grid_rowconfigure(0, weight=0)
    self.grid_rowconfigure(1, weight=1)

    self.setup_header_despacho()
    self.setup_panel_izquierdo()
    self.setup_panel_derecho()
    self.cargar_productos_catalogo()

  def setup_header_despacho(self):
    res = logic.obtener_config()
    nombre_emp = (res[0] or "Ferretería") if res else "Ferretería"
    nit_emp = (res[1] or "N/A") if res else "N/A"
    logo_path = (res[4] or "") if res else ""

    header = ctk.CTkFrame(self, height=58, corner_radius=10)
    header.grid(
        row=0, column=0, columnspan=2, sticky="ew", padx=10, pady=(10, 4)
    )

    logo_img = cargar_logo_despacho(logo_path, size=(42, 42))
    ctk.CTkLabel(header, text="", image=logo_img).pack(
        side="left", padx=(12, 10), pady=6
    )

    box = ctk.CTkFrame(header, fg_color="transparent")
    box.pack(side="left", pady=4)
    ctk.CTkLabel(
        box,
        text=f"{nombre_emp}  —  Mostrador y Despacho",
        font=("Arial", 16, "bold"),
    ).pack(anchor="w")
    ctk.CTkLabel(
        box,
        text=f"NIT/NRC: {nit_emp}  |  Descuento FIFO automático y facturación PDF",
        font=("Arial", 11),
        text_color="gray",
    ).pack(anchor="w")

  # ==========================================
  # PANEL IZQUIERDO: PRODUCTOS, FOTO Y CARRITO
  # ==========================================
  def setup_panel_izquierdo(self):
    frame_izq = ctk.CTkFrame(self)
    frame_izq.grid(row=1, column=0, sticky="nsew", padx=10, pady=(4, 10))
    frame_izq.grid_rowconfigure(1, weight=1)
    frame_izq.grid_rowconfigure(3, weight=1)
    frame_izq.grid_columnconfigure(0, weight=1)

    # 1. Buscador rápido
    search_frame = ctk.CTkFrame(frame_izq, fg_color="transparent")
    search_frame.grid(row=0, column=0, sticky="ew", padx=10, pady=8)

    ctk.CTkLabel(
        search_frame, text="🔎 Buscar Producto:", font=("Arial", 12, "bold")
    ).pack(side="left", padx=5)
    self.entry_buscar = ctk.CTkEntry(
        search_frame, placeholder_text="SKU o Nombre...", width=250
    )
    self.entry_buscar.pack(side="left", padx=5)
    self.entry_buscar.bind("<KeyRelease>", self.filtrar_productos)

    # 2. Catálogo de Productos Disponibles + Foto de Referencia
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

    self.tree_catalogo.bind("<<TreeviewSelect>>", self._mostrar_foto_seleccionada)
    self.tree_catalogo.pack(side="left", fill="both", expand=True, padx=5, pady=5)

    foto_panel = ctk.CTkFrame(cat_frame, width=180)
    foto_panel.pack(side="right", fill="y", padx=(4, 8), pady=5)
    ctk.CTkLabel(
        foto_panel, text="📷 Foto Referencia", font=("Arial", 11, "bold")
    ).pack(pady=(8, 4))
    self.foto_ref_img = cargar_foto_referencia("", size=(125, 125))
    self.lbl_foto_ref = ctk.CTkLabel(foto_panel, text="", image=self.foto_ref_img)
    self.lbl_foto_ref.pack(padx=8, pady=4)
    self.lbl_foto_nombre = ctk.CTkLabel(
        foto_panel,
        text="Selecciona un producto",
        font=("Arial", 10),
        text_color="gray",
        wraplength=160,
    )
    self.lbl_foto_nombre.pack(padx=6, pady=(0, 8))

    # Botón agregar al carrito
    btn_agregar = ctk.CTkButton(
        frame_izq,
        text="🛒 Agregar al Carrito ➔",
        fg_color="green",
        command=self.agregar_al_carrito,
    )
    btn_agregar.grid(row=2, column=0, sticky="ew", padx=10, pady=5)

    # 3. Carrito de Ventas Actual
    cart_frame = ctk.CTkFrame(frame_izq)
    cart_frame.grid(row=3, column=0, sticky="nsew", padx=10, pady=10)

    ctk.CTkLabel(
        cart_frame,
        text="🧾 Carrito de Compras Actual",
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
        text="🗑️ Quitar Selección",
        fg_color="crimson",
        command=self.quitar_del_carrito,
    )
    btn_quitar.pack(side="bottom", padx=5, pady=5)

  # ==========================================
  # PANEL DERECHO: CLIENTES Y COBRO
  # ==========================================
  def setup_panel_derecho(self):
    frame_der = ctk.CTkFrame(self)
    frame_der.grid(row=1, column=1, sticky="nsew", padx=10, pady=(4, 10))

    ctk.CTkLabel(
        frame_der, text="👤 Datos del Cliente y Cobro", font=("Arial", 16, "bold")
    ).pack(pady=(12, 8))

    # Datos Cliente
    cli_frame = ctk.CTkFrame(frame_der)
    cli_frame.pack(fill="x", padx=10, pady=5)

    ctk.CTkLabel(
        cli_frame,
        text="Buscar Cliente por Nombre, Documento (DUI/NIT) o ID:",
        font=("Arial", 11),
    ).pack(anchor="w", padx=10, pady=2)

    self.entry_cli_doc = ctk.CTkEntry(
        cli_frame, placeholder_text="Ej: Juan Pérez, 01234567-8 o ID 5..."
    )
    self.entry_cli_doc.pack(fill="x", padx=10, pady=5)
    self.entry_cli_doc.bind("<Return>", lambda _e: self.buscar_cliente())

    btn_row = ctk.CTkFrame(cli_frame, fg_color="transparent")
    btn_row.pack(fill="x", padx=10, pady=4)

    btn_buscar_cli = ctk.CTkButton(
        btn_row, text="🔍 Buscar Cliente", command=self.buscar_cliente
    )
    btn_buscar_cli.pack(side="left", expand=True, padx=(0, 4))

    btn_limpiar_cli = ctk.CTkButton(
        btn_row,
        text="Consumidor Final",
        fg_color="gray",
        width=120,
        command=self.limpiar_cliente,
    )
    btn_limpiar_cli.pack(side="left", padx=(4, 0))

    self.combo_cli_resultados = ctk.CTkComboBox(
        cli_frame,
        values=["Sin coincidencias múltiples"],
        command=self.seleccionar_cliente_desde_combo,
    )

    self.lbl_cli_info = ctk.CTkLabel(
        cli_frame,
        text="Cliente: Consumidor Final (Sin registrar)",
        text_color="gray",
        font=("Arial", 11, "italic"),
        wraplength=360,
        justify="left",
    )
    self.lbl_cli_info.pack(anchor="w", padx=10, pady=5)
    self.cliente_id_seleccionado = None

    btn_nuevo_cli = ctk.CTkButton(
        cli_frame,
        text="➕ Registrar Cliente Rápido",
        fg_color="teal",
        command=self.abrir_ventana_nuevo_cliente,
    )
    btn_nuevo_cli.pack(padx=10, pady=(2, 8))

    # Opciones de Facturación
    fact_frame = ctk.CTkFrame(frame_der)
    fact_frame.pack(fill="x", padx=10, pady=8)

    ctk.CTkLabel(fact_frame, text="Tipo de Comprobante:").pack(
        anchor="w", padx=10, pady=2
    )
    self.combo_comprobante = ctk.CTkComboBox(
        fact_frame,
        values=list(logic.TIPOS_COMPROBANTE),
        command=lambda _: self.actualizar_vista_carrito(),
    )
    self.combo_comprobante.pack(fill="x", padx=10, pady=5)
    self.combo_comprobante.set("CONSUMIDOR_FINAL")

    ctk.CTkLabel(fact_frame, text="Forma de Pago:").pack(
        anchor="w", padx=10, pady=2
    )
    self.combo_pago = ctk.CTkComboBox(
        fact_frame, values=list(logic.FORMAS_PAGO)
    )
    self.combo_pago.pack(fill="x", padx=10, pady=5)
    self.combo_pago.set("EFECTIVO")

    # Resumen de Totales
    total_frame = ctk.CTkFrame(frame_der, fg_color="transparent")
    total_frame.pack(fill="x", padx=10, pady=12)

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
        text="💳 PROCESAR VENTA Y GENERAR PDF",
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
    self._mapa_fotos = {}

    try:
      productos = logic.listar_catalogo(filtro)
      for p in productos:
        ruta_img = p[7] if len(p) > 7 else ""
        self._mapa_fotos[str(p[0])] = ruta_img
        self.tree_catalogo.insert(
            "",
            tk.END,
            values=(p[0], p[1], p[2], p[3], f"{p[4]:.2f}", f"${p[5]:.2f}", p[6]),
        )
    except Exception as e:
      messagebox.showerror("Error", f"No se pudo cargar el catálogo: {e}")

  def _mostrar_foto_seleccionada(self, _event=None):
    sel = self.tree_catalogo.selection()
    if not sel:
      return
    vals = self.tree_catalogo.item(sel[0])["values"]
    ruta_img = self._mapa_fotos.get(str(vals[0]), "")
    self.foto_ref_img = cargar_foto_referencia(ruta_img, size=(125, 125))
    self.lbl_foto_ref.configure(image=self.foto_ref_img)
    self.lbl_foto_nombre.configure(text=f"[{vals[1]}] {vals[2]}")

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
    p_id = int(p_id)
    precio = float(str(precio_str).replace("$", ""))
    stock_disp = float(stock_disp)

    dialog = ctk.CTkInputDialog(
        text=(
            f"Ingrese cantidad para '{nombre}'\n(Disponible: {stock_disp:g}"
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
          f"Solo hay {stock_disp:g} {unidad}(s) disponibles en inventario.",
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
      messagebox.showwarning(
          "Aviso", "Seleccione un ítem del carrito a quitar."
      )
      return

    index = self.tree_carrito.index(selected_item[0])
    self.carrito.pop(index)
    self.actualizar_vista_carrito()

  def actualizar_vista_carrito(self):
    for row in self.tree_carrito.get_children():
      self.tree_carrito.delete(row)

    bruto = 0.0

    for item in self.carrito:
      subtotal_linea = round(item["cantidad"] * item["precio_unitario"], 2)
      bruto += subtotal_linea
      self.tree_carrito.insert(
          "",
          tk.END,
          values=(
              item["producto_id"],
              item["nombre"],
              item["unidad"],
              f"{item['cantidad']:g}",
              f"${item['precio_unitario']:.2f}",
              f"${subtotal_linea:.2f}",
          ),
      )

    tipo_comp = self.combo_comprobante.get()
    subtotal, iva, total = logic.calcular_totales(bruto, tipo_comp)

    self.lbl_subtotal.configure(text=f"Subtotal: ${subtotal:.2f}")
    self.lbl_iva.configure(text=f"IVA (13%): ${iva:.2f}")
    self.lbl_total.configure(text=f"TOTAL: ${total:.2f}")

  def _aplicar_cliente(self, cli):
    self.cliente_id_seleccionado = cli[0]
    nrc_txt = f" | NRC: {cli[3]}" if cli[3] else ""
    self.lbl_cli_info.configure(
        text=f"Cliente [ID {cli[0]}]: {cli[1]} (Doc: {cli[2]}{nrc_txt})",
        text_color="green",
    )

  def limpiar_cliente(self):
    self.cliente_id_seleccionado = None
    self.clientes_encontrados = []
    self.entry_cli_doc.delete(0, tk.END)
    self.combo_cli_resultados.pack_forget()
    self.lbl_cli_info.configure(
        text="Cliente: Consumidor Final (Sin registrar)",
        text_color="gray",
    )

  def seleccionar_cliente_desde_combo(self, etiqueta):
    for cli, texto in self.clientes_encontrados:
      if texto == etiqueta:
        self._aplicar_cliente(cli)
        return

  def buscar_cliente(self):
    criterio = self.entry_cli_doc.get().strip()
    if not criterio:
      messagebox.showwarning(
          "Aviso", "Ingrese el nombre, número de documento o ID del cliente."
      )
      return

    coincidencias = logic.buscar_clientes_mostrador(criterio)

    if len(coincidencias) == 1:
      self.combo_cli_resultados.pack_forget()
      cli = coincidencias[0]
      self._aplicar_cliente(cli)
      messagebox.showinfo(
          "Encontrado", f"Cliente '{cli[1]}' seleccionado correctamente."
      )
    elif len(coincidencias) > 1:
      self.clientes_encontrados = [
          (
              c,
              f"ID {c[0]} - {c[1]} | Doc: {c[2]}"
              + (f" | NRC: {c[3]}" if c[3] else ""),
          )
          for c in coincidencias
      ]
      opciones = [item[1] for item in self.clientes_encontrados]
      self.combo_cli_resultados.configure(values=opciones)
      self.combo_cli_resultados.set(opciones[0])
      self.combo_cli_resultados.pack(fill="x", padx=10, pady=(2, 5))
      self._aplicar_cliente(coincidencias[0])
    else:
      self.cliente_id_seleccionado = None
      self.combo_cli_resultados.pack_forget()
      self.lbl_cli_info.configure(
          text="Cliente no encontrado (Se registrará como Consumidor Final)",
          text_color="orange",
      )
      messagebox.showwarning(
          "No Encontrado",
          "No se encontraron clientes por ese nombre, documento o ID.",
      )

  def abrir_ventana_nuevo_cliente(self):
    top = ctk.CTkToplevel(self)
    top.title("Registro Rápido de Cliente")
    top.geometry("400x450")

    ctk.CTkLabel(
        top, text="Registrar Nuevo Cliente", font=("Arial", 14, "bold")
    ).pack(pady=10)

    ctk.CTkLabel(top, text="Nombre Completo / Razón Social:").pack(
        anchor="w", padx=20
    )
    e_nombre = ctk.CTkEntry(top, width=350, placeholder_text="Ej: Juan Pérez")
    e_nombre.pack(padx=20, pady=5)

    ctk.CTkLabel(top, text="Tipo Documento (DUI/NIT):").pack(
        anchor="w", padx=20
    )
    e_tipo = ctk.CTkEntry(top, width=350, placeholder_text="DUI o NIT")
    e_tipo.insert(0, "DUI")
    e_tipo.pack(padx=20, pady=5)

    ctk.CTkLabel(top, text="Número de Documento:").pack(anchor="w", padx=20)
    e_doc = ctk.CTkEntry(top, width=350, placeholder_text="Ej: 01234567-8")
    e_doc.pack(padx=20, pady=5)

    ctk.CTkLabel(top, text="NRC (Para Crédito Fiscal opcional):").pack(
        anchor="w", padx=20
    )
    e_nrc = ctk.CTkEntry(top, width=350, placeholder_text="Ej: 123456-7")
    e_nrc.pack(padx=20, pady=5)

    ctk.CTkLabel(top, text="Teléfono:").pack(anchor="w", padx=20)
    e_tel = ctk.CTkEntry(top, width=350, placeholder_text="Ej: 7000-0000")
    e_tel.pack(padx=20, pady=5)

    def guardar_y_seleccionar():
      nom = e_nombre.get().strip()
      num_doc = e_doc.get().strip()

      try:
        nuevo_id = logic.crear_cliente({
            "nombre": nom,
            "tipo_documento": e_tipo.get(),
            "documento": num_doc,
            "nrc": e_nrc.get(),
            "telefono": e_tel.get(),
        })

        self.cliente_id_seleccionado = nuevo_id
        self.lbl_cli_info.configure(
            text=f"Cliente [ID {nuevo_id}]: {nom} (Doc: {num_doc})",
            text_color="green",
        )
        messagebox.showinfo(
            "Éxito", "Cliente registrado y seleccionado con éxito."
        )
        top.destroy()
      except ErrorNegocio as e:
        messagebox.showerror("Validación", str(e))
      except Exception as e:
        messagebox.showerror("Error", f"No se pudo guardar el cliente: {e}")

    btn_save = ctk.CTkButton(
        top,
        text="Guardar y Seleccionar",
        fg_color="green",
        command=guardar_y_seleccionar,
    )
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

      ruta_pdf = logic.generar_factura_pdf(venta_id)

      messagebox.showinfo(
          "¡Venta Exitosa!",
          "Venta procesada correctamente.\nFactura N°: "
          + f"{num_factura}\nPDF generado en:\n{ruta_pdf}",
      )

      self.carrito = []
      self.actualizar_vista_carrito()
      self.cargar_productos_catalogo()

    except ErrorNegocio as e:
      messagebox.showerror("Validación de Venta", str(e))
    except Exception as e:
      messagebox.showerror(
          "Error al Procesar Venta", f"Detalles del error: {e}"
      )


if __name__ == "__main__":
  app = AppDespacho()
  app.mainloop()
