from datetime import datetime, timezone
import email.utils
import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import urllib.request

import customtkinter as ctk
from PIL import Image, ImageDraw

from auth_ui import VentanaAuth
from database import inicializar_base_datos
import logic
from logic import ErrorNegocio

# Configuración inicial de CustomTkinter
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


# ==========================================
# UTILIDADES VISUALES (ICONOS, FOTOS Y LOGO)
# ==========================================
def crear_badge_icono(color_fondo, figura="cuadro", size=(34, 34)):
  """Genera un icono limpio en memoria con Pillow para encabezados y banners."""
  img = Image.new("RGBA", size, (0, 0, 0, 0))
  draw = ImageDraw.Draw(img)
  w, h = size
  draw.rounded_rectangle([0, 0, w - 1, h - 1], radius=8, fill=color_fondo)

  pad = max(7, w // 4)
  if figura == "circulo":
    draw.ellipse([pad, pad, w - pad, h - pad], outline="white", width=2)
  elif figura == "rombo":
    cx, cy = w // 2, h // 2
    r = max(6, (w - pad * 2) // 2)
    draw.polygon(
        [(cx, cy - r), (w - pad, cy), (cx, cy + r), (pad, cy)],
        outline="white",
    )
  elif figura == "lineas":
    for frac in (0.32, 0.50, 0.68):
      y = int(h * frac)
      draw.line([(pad, y), (w - pad, y)], fill="white", width=2)
  else:
    draw.rectangle([pad, pad, w - pad, h - pad], outline="white", width=2)

  return ctk.CTkImage(light_image=img, dark_image=img, size=size)


def cargar_logo_empresa(ruta_logo, size=(46, 46)):
  """Carga el logotipo configurado en Ajustes de Empresa o devuelve un emblema por defecto."""
  ruta_resuelta = logic.resolver_ruta_imagen_producto(ruta_logo) if ruta_logo else ""
  if ruta_resuelta and os.path.isfile(ruta_resuelta):
    try:
      img = Image.open(ruta_resuelta).convert("RGBA")
      return ctk.CTkImage(light_image=img, dark_image=img, size=size)
    except Exception:
      pass
  return crear_badge_icono("#1f6aa5", figura="rombo", size=size)


def cargar_foto_producto(ruta_imagen, size=(120, 120)):
  """Carga la foto de referencia de un producto o devuelve un marcador visual."""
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
  draw.line([(12, 12), (w - 13, h - 13)], fill="#607d8b", width=1)
  return ctk.CTkImage(light_image=img, dark_image=img, size=size)


# ==========================================
# FUNCIONES DE VERIFICACIÓN DE HORA / RELOJ
# ==========================================
def obtener_hora_global_confiable():
  """Consulta la hora UTC real a través del encabezado HTTP de un servidor
  público sin requerir librerías externas."""
  try:
    conn = urllib.request.urlopen("https://www.google.com", timeout=3)
    date_header = conn.headers.get("Date")
    if date_header:
      parsed_date = email.utils.parsedate_to_datetime(date_header)
      return parsed_date.astimezone(timezone.utc)
  except Exception:
    return None
  return None


def verificar_sincronizacion_reloj():
  """Compara la hora local (en UTC) con la hora global de internet."""
  hora_global = obtener_hora_global_confiable()
  if hora_global:
    hora_local = datetime.now(timezone.utc)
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

    self.title("ERP Ferretería - Administración, Despacho y Control")
    self.geometry("1320x880")

    self.usuario_actual = {
        "id": None,
        "username": "visitante",
        "nombre_completo": "Visitante",
        "rol": "VISITANTE",
    }
    self.carrito_despacho = []
    self.clientes_encontrados = []
    self.cliente_id_seleccionado = None
    self.foto_prod_preview_img = None
    self.foto_inv_preview_img = None
    self.foto_despacho_preview_img = None

    self.iconos = {
        "prod": crear_badge_icono("#2e7d32", "cuadro"),
        "inv": crear_badge_icono("#00695c", "lineas"),
        "lotes": crear_badge_icono("#1565c0", "rombo"),
        "desp": crear_badge_icono("#ef6c00", "circulo"),
        "prov": crear_badge_icono("#455a64", "cuadro"),
        "dir_prov": crear_badge_icono("#0277bd", "lineas"),
        "mov": crear_badge_icono("#6a1b9a", "lineas"),
        "usr": crear_badge_icono("#00838f", "circulo"),
        "cfg": crear_badge_icono("#37474f", "circulo"),
    }

    # Verificar sincronización del reloj del sistema al arrancar
    ok, mensaje_reloj = verificar_sincronizacion_reloj()
    if not ok:
      messagebox.showwarning("Advertencia de Reloj del Sistema", mensaje_reloj)

    self.setup_header_empresa()

    # Contenedor de Pestañas Principal
    self.tabview = ctk.CTkTabview(self)
    self.tabview.pack(fill="both", expand=True, padx=15, pady=(5, 15))

    # Definir Pestañas con iconos
    self.tab_inventario = self.tabview.add("📦 Registrar Productos")
    self.tab_ver_inventario = self.tabview.add("📋 Ver Inventario General")
    self.tab_compras = self.tabview.add("🚚 Ingreso por Lotes")
    self.tab_despacho = self.tabview.add("🛒 Ventas / Despacho")
    self.tab_proveedores = self.tabview.add("🏭 Registrar Proveedor")
    self.tab_ver_proveedores = self.tabview.add("📇 Ver Proveedores")
    self.tab_movimientos = self.tabview.add("📊 Historial y Movimientos")
    self.tab_usuarios = self.tabview.add("👥 Usuarios y Roles")
    self.tab_config = self.tabview.add("⚙️ Ajustes de Empresa")

    # Inicializar vistas en cada pestaña
    self.setup_inventario_tab()
    self.setup_ver_inventario_tab()
    self.setup_compras_tab()
    self.setup_despacho_tab()
    self.setup_proveedores_tab()
    self.setup_ver_proveedores_tab()
    self.setup_movimientos_tab()
    self.setup_usuarios_tab()
    self.setup_config_tab()

    # Ocultar ventana principal hasta iniciar sesión
    self.withdraw()
    self.after(80, self.abrir_ventana_login)

  def _nombre_responsable_actual(self):
    return (
        self.usuario_actual.get("nombre_completo")
        or self.usuario_actual.get("username")
        or "Usuario"
    )

  def _rol_actual(self):
    return (self.usuario_actual.get("rol") or "VISITANTE").upper()

  def _puede_editar_operativo(self):
    return self._rol_actual() in ("PROGRAMADOR", "ADMINISTRADOR", "VENDEDOR")

  def _puede_administrar_inventario(self):
    return self._rol_actual() in ("PROGRAMADOR", "ADMINISTRADOR")

  def _puede_gestionar_usuarios(self):
    return self._rol_actual() in ("PROGRAMADOR", "ADMINISTRADOR")

  def _puede_configurar_empresa(self):
    return self._rol_actual() in ("PROGRAMADOR", "ADMINISTRADOR")

  def _es_programador(self):
    return self._rol_actual() == "PROGRAMADOR"

  def _aplicar_estado_controles(self, contenedor, habilitado):
    for hijo in contenedor.winfo_children():
      if isinstance(hijo, (ctk.CTkButton, ctk.CTkEntry, ctk.CTkComboBox, ctk.CTkTextbox)):
        try:
          hijo.configure(state="normal" if habilitado else "disabled")
        except Exception:
          pass
      self._aplicar_estado_controles(hijo, habilitado)

  def aplicar_permisos_por_rol(self):
    rol = self._rol_actual()
    puede_prod = self._puede_administrar_inventario()
    puede_op = self._puede_editar_operativo()
    puede_usr = self._puede_gestionar_usuarios()
    puede_cfg = self._puede_configurar_empresa()

    self._aplicar_estado_controles(self.tab_inventario, puede_prod)
    self._aplicar_estado_controles(self.tab_compras, puede_prod)
    self._aplicar_estado_controles(self.tab_proveedores, puede_prod)
    self._aplicar_estado_controles(self.tab_despacho, puede_op)
    self._aplicar_estado_controles(self.tab_usuarios, puede_usr)
    self._aplicar_estado_controles(self.tab_config, puede_cfg)

    # Los botones de actualizar / buscar en tablas se mantienen habilitados para consulta
    if hasattr(self, "btn_act_inv"):
      self.btn_act_inv.configure(state="normal")
    if hasattr(self, "btn_act_prov"):
      self.btn_act_prov.configure(state="normal")
    if hasattr(self, "btn_buscar_mov"):
      self.btn_buscar_mov.configure(state="normal")
    if hasattr(self, "btn_act_usr"):
      self.btn_act_usr.configure(state="normal" if puede_usr else "disabled")

    self.lbl_header_rol.configure(
        text=f"Usuario: {self._nombre_responsable_actual()}  |  Rol: {rol}"
    )

    if rol == "VISITANTE":
      self.tabview.set("📋 Ver Inventario General")
    elif rol == "VENDEDOR":
      self.tabview.set("🛒 Ventas / Despacho")
    elif rol in ("ADMINISTRADOR", "PROGRAMADOR"):
      self.cargar_tabla_usuarios()

  def abrir_ventana_login(self):
    VentanaAuth(self, self._al_iniciar_sesion)

  def _al_iniciar_sesion(self, usuario):
    self.usuario_actual = usuario
    self.carrito_despacho = []
    self.actualizar_vista_carrito_despacho()
    self.deiconify()
    self.aplicar_permisos_por_rol()
    self.cargar_inventario_general()
    self.cargar_catalogo_despacho()
    self.cargar_tabla_proveedores()
    self.cargar_movimientos()

  def setup_header_empresa(self):
    res = logic.obtener_config()
    nombre_emp = (res[0] or "Ferretería") if res else "Ferretería"
    nit_emp = (res[1] or "N/A") if res else "N/A"
    logo_path = (res[4] or "") if res else ""

    self.header_frame = ctk.CTkFrame(self, height=66, corner_radius=10)
    self.header_frame.pack(fill="x", padx=15, pady=(12, 4))

    self.logo_img = cargar_logo_empresa(logo_path, size=(46, 46))
    self.lbl_header_logo = ctk.CTkLabel(
        self.header_frame, text="", image=self.logo_img
    )
    self.lbl_header_logo.pack(side="left", padx=(14, 10), pady=8)

    info_box = ctk.CTkFrame(self.header_frame, fg_color="transparent")
    info_box.pack(side="left", pady=6)

    self.lbl_header_nombre = ctk.CTkLabel(
        info_box, text=nombre_emp, font=("Arial", 17, "bold")
    )
    self.lbl_header_nombre.pack(anchor="w")

    self.lbl_header_sub = ctk.CTkLabel(
        info_box,
        text=f"Panel de Administración, Inventario y Despacho  |  NIT/NRC: {nit_emp}",
        font=("Arial", 11),
        text_color="gray",
    )
    self.lbl_header_sub.pack(anchor="w")

    sesion_box = ctk.CTkFrame(self.header_frame, fg_color="transparent")
    sesion_box.pack(side="right", padx=14, pady=6)

    self.lbl_header_rol = ctk.CTkLabel(
        sesion_box,
        text="Usuario: Visitante  |  Rol: VISITANTE",
        font=("Arial", 11, "bold"),
    )
    self.lbl_header_rol.pack(anchor="e")

    ctk.CTkButton(
        sesion_box,
        text="Cambiar Sesión",
        width=125,
        height=28,
        fg_color="#455a64",
        command=self.abrir_ventana_login,
    ).pack(anchor="e", pady=(4, 0))

  def crear_banner_pestana(self, parent, icono_key, titulo_txt, subtitulo_txt):
    banner = ctk.CTkFrame(parent, corner_radius=8)
    banner.pack(fill="x", padx=20, pady=(10, 6))

    ctk.CTkLabel(banner, text="", image=self.iconos[icono_key]).pack(
        side="left", padx=(12, 10), pady=8
    )

    textos = ctk.CTkFrame(banner, fg_color="transparent")
    textos.pack(side="left", pady=6)

    ctk.CTkLabel(textos, text=titulo_txt, font=("Arial", 15, "bold")).pack(
        anchor="w"
    )
    ctk.CTkLabel(
        textos, text=subtitulo_txt, font=("Arial", 11), text_color="gray"
    ).pack(anchor="w")

  # ==========================================
  # 1. PESTAÑA INVENTARIO / PRODUCTOS
  # ==========================================
  def setup_inventario_tab(self):
    self.crear_banner_pestana(
        self.tab_inventario,
        "prod",
        "Gestión de Productos, Foto de Referencia, Stock y Precios",
        "Alta de artículos con foto de referencia, lote inicial y ubicación en bodega.",
    )

    form_frame = ctk.CTkFrame(self.tab_inventario)
    form_frame.pack(fill="x", padx=20, pady=10)

    ctk.CTkLabel(form_frame, text="SKU / Código:").grid(
        row=0, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_sku = ctk.CTkEntry(
        form_frame, width=150, placeholder_text="Ej: FER-001"
    )
    self.entry_sku.grid(row=0, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Nombre del Producto:").grid(
        row=0, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prod_nombre = ctk.CTkEntry(
        form_frame, width=220, placeholder_text="Ej: Martillo de uña 16oz"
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

    # Foto de referencia del producto
    foto_box = ctk.CTkFrame(form_frame)
    foto_box.grid(row=0, column=4, rowspan=3, padx=10, pady=5, sticky="ns")

    ctk.CTkLabel(
        foto_box, text="Foto de Referencia:", font=("Arial", 12, "bold")
    ).pack(pady=(8, 4))

    self.foto_prod_preview_img = cargar_foto_producto("", size=(115, 115))
    self.lbl_foto_prod_preview = ctk.CTkLabel(
        foto_box, text="", image=self.foto_prod_preview_img
    )
    self.lbl_foto_prod_preview.pack(padx=10, pady=4)

    self.entry_prod_foto = ctk.CTkEntry(
        foto_box, width=165, placeholder_text="Ruta de imagen..."
    )
    self.entry_prod_foto.pack(padx=8, pady=3)

    btn_sel_foto = ctk.CTkButton(
        foto_box,
        text="🖼️ Elegir Foto",
        width=130,
        fg_color="#455a64",
        command=self.explorar_foto_producto,
    )
    btn_sel_foto.pack(pady=(2, 8))

    # Ubicación y Precios
    loc_frame = ctk.CTkFrame(form_frame)
    loc_frame.grid(row=2, column=0, columnspan=4, sticky="ew", padx=10, pady=5)

    ctk.CTkLabel(loc_frame, text="Pasillo:").grid(
        row=0, column=0, padx=5, pady=5, sticky="w"
    )
    self.entry_pasillo = ctk.CTkEntry(
        loc_frame, width=110, placeholder_text="Ej: A-1"
    )
    self.entry_pasillo.grid(row=0, column=1, padx=5, pady=5)

    ctk.CTkLabel(loc_frame, text="Estante:").grid(
        row=0, column=2, padx=5, pady=5, sticky="w"
    )
    self.entry_estante = ctk.CTkEntry(
        loc_frame, width=110, placeholder_text="Ej: E-03"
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
    enc_frame.grid(row=3, column=0, columnspan=5, sticky="ew", padx=10, pady=5)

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
        enc_frame, width=105, placeholder_text="0000-0000"
    )
    self.entry_enc_tel.grid(row=0, column=7, padx=5, pady=5)

    # Stock Inicial y Mínimo
    stock_frame = ctk.CTkFrame(form_frame, fg_color="transparent")
    stock_frame.grid(row=4, column=0, columnspan=5, sticky="ew", padx=10, pady=5)

    ctk.CTkLabel(stock_frame, text="Stock Inicial:").pack(side="left", padx=5)
    self.entry_stock_ini = ctk.CTkEntry(
        stock_frame, width=100, placeholder_text="0.00"
    )
    self.entry_stock_ini.pack(side="left", padx=5)

    ctk.CTkLabel(stock_frame, text="Stock Mínimo:").pack(side="left", padx=5)
    self.entry_stock_min = ctk.CTkEntry(
        stock_frame, width=100, placeholder_text="0.00"
    )
    self.entry_stock_min.pack(side="left", padx=5)

    btn_guardar_prod = ctk.CTkButton(
        stock_frame,
        text="Guardar Producto y Lote Inicial",
        fg_color="green",
        command=self.guardar_producto,
    )
    btn_guardar_prod.pack(side="right", padx=10)

  def explorar_foto_producto(self):
    if not self._puede_administrar_inventario():
      messagebox.showwarning("Permiso denegado", "Solo Administrador o Programador puede asignar fotos.")
      return
    archivo = filedialog.askopenfilename(
        title="Seleccionar Foto de Referencia del Producto",
        filetypes=[
            ("Imágenes", "*.png *.jpg *.jpeg *.webp *.bmp"),
            ("Todos los archivos", "*.*"),
        ],
    )
    if archivo:
      self.entry_prod_foto.delete(0, tk.END)
      self.entry_prod_foto.insert(0, archivo)
      self.foto_prod_preview_img = cargar_foto_producto(archivo, size=(115, 115))
      self.lbl_foto_prod_preview.configure(image=self.foto_prod_preview_img)

  def actualizar_combos_proveedores(self):
    try:
      provs = logic.listar_proveedores()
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
      pass

  def guardar_producto(self):
    if not self._puede_administrar_inventario():
      messagebox.showerror("Acceso denegado", "Tu rol actual no permite registrar productos.")
      return

    prov_nombre = self.combo_proveedor_prod.get()
    proveedor_id = (
        self.proveedores_dict.get(prov_nombre, None)
        if (
            hasattr(self, "proveedores_dict") and prov_nombre != "Sin proveedor"
        )
        else None
    )

    encargado = {
        "nombre": self.entry_enc_nombre.get(),
        "doc": self.entry_enc_doc.get(),
        "correo": self.entry_enc_correo.get(),
        "tel": self.entry_enc_tel.get(),
    }

    try:
      logic.crear_producto(
          sku=self.entry_sku.get(),
          nombre=self.entry_prod_nombre.get(),
          descripcion=self.text_prod_desc.get("1.0", tk.END),
          unidad=self.combo_unidad.get(),
          precio_venta=self.entry_precio.get(),
          costo=self.entry_costo_ini.get(),
          stock_inicial=self.entry_stock_ini.get(),
          stock_minimo=self.entry_stock_min.get(),
          pasillo=self.entry_pasillo.get(),
          estante=self.entry_estante.get(),
          proveedor_id=proveedor_id,
          encargado=encargado,
          usuario=encargado["nombre"].strip() or self._nombre_responsable_actual(),
          imagen_path=self.entry_prod_foto.get(),
      )

      messagebox.showinfo(
          "Éxito", "Producto registrado correctamente."
      )
      self.entry_sku.delete(0, tk.END)
      self.entry_prod_nombre.delete(0, tk.END)
      self.text_prod_desc.delete("1.0", tk.END)
      self.entry_prod_foto.delete(0, tk.END)
      self.foto_prod_preview_img = cargar_foto_producto("", size=(115, 115))
      self.lbl_foto_prod_preview.configure(image=self.foto_prod_preview_img)
      self.entry_pasillo.delete(0, tk.END)
      self.entry_estante.delete(0, tk.END)
      self.entry_precio.delete(0, tk.END)
      self.entry_costo_ini.delete(0, tk.END)
      self.entry_stock_ini.delete(0, tk.END)
      self.entry_stock_min.delete(0, tk.END)
      self.entry_enc_nombre.delete(0, tk.END)
      self.entry_enc_doc.delete(0, tk.END)
      self.entry_enc_correo.delete(0, tk.END)
      self.entry_enc_tel.delete(0, tk.END)
      self.combo_proveedor_prod.set("Sin proveedor")

      self.cargar_inventario_general()
      self.cargar_catalogo_despacho()

    except ErrorNegocio as e:
      messagebox.showerror("Validación", str(e))
    except Exception as e:
      messagebox.showerror(
          "Error de Base de Datos",
          f"No se pudo registrar el producto: {e}",
      )

  # ==========================================
  # 2. PESTAÑA VER INVENTARIO GENERAL
  # ==========================================
  def setup_ver_inventario_tab(self):
    self.crear_banner_pestana(
        self.tab_ver_inventario,
        "inv",
        "Auditoría General de Inventario, Fotos de Referencia y Costos",
        "Existencias actuales, foto de referencia, último costo, precio de venta y ubicación.",
    )

    top_frame = ctk.CTkFrame(self.tab_ver_inventario, fg_color="transparent")
    top_frame.pack(fill="x", padx=20, pady=5)

    self.btn_act_inv = ctk.CTkButton(
        top_frame,
        text="🔄 Actualizar Tabla",
        fg_color="teal",
        command=self.cargar_inventario_general,
    )
    self.btn_act_inv.pack(side="left", padx=5)

    cuerpo = ctk.CTkFrame(self.tab_ver_inventario, fg_color="transparent")
    cuerpo.pack(fill="both", expand=True, padx=20, pady=10)

    tabla_frame = ctk.CTkFrame(cuerpo)
    tabla_frame.pack(side="left", fill="both", expand=True)

    panel_foto = ctk.CTkFrame(cuerpo, width=230)
    panel_foto.pack(side="right", fill="y", padx=(12, 0))

    ctk.CTkLabel(
        panel_foto, text="📷 Foto del Producto", font=("Arial", 13, "bold")
    ).pack(pady=(14, 6))

    self.foto_inv_preview_img = cargar_foto_producto("", size=(160, 160))
    self.lbl_inv_foto = ctk.CTkLabel(
        panel_foto, text="", image=self.foto_inv_preview_img
    )
    self.lbl_inv_foto.pack(padx=12, pady=6)

    self.lbl_inv_detalle_foto = ctk.CTkLabel(
        panel_foto,
        text="Selecciona un producto para ver su foto de referencia.",
        font=("Arial", 11),
        text_color="gray",
        wraplength=200,
    )
    self.lbl_inv_detalle_foto.pack(padx=10, pady=6)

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
        "foto",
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
    self.tree_inventario.heading("foto", text="Foto")

    self.tree_inventario.column("id", width=35, anchor="center")
    self.tree_inventario.column("sku", width=75, anchor="center")
    self.tree_inventario.column("nombre", width=150, anchor="w")
    self.tree_inventario.column("unidad", width=60, anchor="center")
    self.tree_inventario.column("stock", width=60, anchor="center")
    self.tree_inventario.column("costo_compra", width=85, anchor="e")
    self.tree_inventario.column("precio_venta", width=85, anchor="e")
    self.tree_inventario.column("pasillo", width=65, anchor="center")
    self.tree_inventario.column("estante", width=65, anchor="center")
    self.tree_inventario.column("proveedor", width=110, anchor="w")
    self.tree_inventario.column("encargado", width=120, anchor="w")
    self.tree_inventario.column("fecha", width=105, anchor="center")
    self.tree_inventario.column("foto", width=55, anchor="center")

    self.tree_inventario.bind("<<TreeviewSelect>>", self._on_seleccion_inventario)
    self.tree_inventario.pack(
        side="left", fill="both", expand=True, padx=5, pady=5
    )

    scrollbar = ttk.Scrollbar(
        tabla_frame, orient="vertical", command=self.tree_inventario.yview
    )
    scrollbar.pack(side="right", fill="y")
    self.tree_inventario.configure(yscrollcommand=scrollbar.set)

    self._mapa_fotos_inv = {}
    self.cargar_inventario_general()

  def _on_seleccion_inventario(self, _event=None):
    sel = self.tree_inventario.selection()
    if not sel:
      return
    vals = self.tree_inventario.item(sel[0])["values"]
    pid = str(vals[0])
    nombre = vals[2]
    sku = vals[1]
    ruta_img = self._mapa_fotos_inv.get(pid, "")
    self.foto_inv_preview_img = cargar_foto_producto(ruta_img, size=(160, 160))
    self.lbl_inv_foto.configure(image=self.foto_inv_preview_img)
    estado_foto = "Foto cargada" if logic.resolver_ruta_imagen_producto(ruta_img) else "Sin foto asignada"
    self.lbl_inv_detalle_foto.configure(text=f"[{sku}] {nombre}\n({estado_foto})")

  def cargar_inventario_general(self):
    for row in self.tree_inventario.get_children():
      self.tree_inventario.delete(row)
    self._mapa_fotos_inv = {}

    try:
      productos = logic.listar_productos()
      for p in productos:
        ruta_foto = p[13] if len(p) > 13 else ""
        self._mapa_fotos_inv[str(p[0])] = ruta_foto
        tiene_foto = "Sí" if logic.resolver_ruta_imagen_producto(ruta_foto) else "No"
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
                tiene_foto,
            ),
        )
    except Exception as e:
      messagebox.showerror("Error", f"No se pudo cargar el inventario: {e}")

  # ==========================================
  # 3. PESTAÑA INGRESOS POR LOTES
  # ==========================================
  def setup_compras_tab(self):
    self.crear_banner_pestana(
        self.tab_compras,
        "lotes",
        "Entrada de Mercancía por Lotes y Control Trazable",
        "Registra lotes FIFO, costos unitarios, fechas de vencimiento y encargado.",
    )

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
        form_frame, placeholder_text="ID Proveedor (opcional)"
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
        form_frame, placeholder_text="Nombre completo"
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
        form_frame, placeholder_text="correo@ferreteria.com"
    )
    self.entry_lote_enc_correo.grid(row=7, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Teléfono Encargado:").grid(
        row=7, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_lote_enc_tel = ctk.CTkEntry(
        form_frame, placeholder_text="0000-0000"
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
    if not self._puede_administrar_inventario():
      messagebox.showerror("Acceso denegado", "Tu rol actual no permite registrar lotes.")
      return
    try:
      p_id_txt = self.entry_lote_prod_id.get().strip()
      if not p_id_txt:
        raise ErrorNegocio("El ID de Producto es obligatorio.")
      try:
        p_id = int(p_id_txt)
      except ValueError:
        raise ErrorNegocio("El ID de Producto debe ser un número entero.")

      prov_id_txt = self.entry_lote_prov_id.get().strip()
      if prov_id_txt:
        try:
          prov_id = int(prov_id_txt)
        except ValueError:
          raise ErrorNegocio("El ID de Proveedor debe ser un número entero.")
      else:
        prov_id = None

      encargado = {
          "nombre": self.entry_lote_enc_nombre.get(),
          "doc": self.entry_lote_enc_doc.get(),
          "correo": self.entry_lote_enc_correo.get(),
          "tel": self.entry_lote_enc_tel.get(),
      }

      _, costo_total = logic.registrar_compra_lote(
          producto_id=p_id,
          proveedor_id=prov_id,
          id_recepcion=self.entry_lote_recepcion.get(),
          codigo_lote=self.entry_codigo_lote.get(),
          cantidad=self.entry_cant_lote.get(),
          costo_unitario=self.entry_costo_unit.get(),
          precio_venta=self.entry_lote_precio_venta.get(),
          fecha_fab=self.entry_fecha_fab.get(),
          fecha_cad=self.entry_fecha_cad.get(),
          pasillo=self.entry_lote_pasillo.get(),
          estante=self.entry_lote_estante.get(),
          encargado=encargado,
          usuario=encargado["nombre"].strip() or self._nombre_responsable_actual(),
      )

      messagebox.showinfo(
          "Éxito",
          "Lote registrado correctamente.\nCosto Total: $" + f"{costo_total:.2f}",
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
      self.cargar_catalogo_despacho()
      self.cargar_movimientos()

    except ErrorNegocio as e:
      messagebox.showerror("Validación", str(e))
    except Exception as e:
      messagebox.showerror(
          "Error", f"Verifique los datos ingresados. Detalles: {e}"
      )

  # ==========================================
  # 4. PESTAÑA VENTAS / DESPACHO (CON FOTO DE REFERENCIA)
  # ==========================================
  def setup_despacho_tab(self):
    self.crear_banner_pestana(
        self.tab_despacho,
        "desp",
        "Mostrador, Foto de Referencia y Despacho FIFO",
        "Verifica visualmente el producto antes de despachar, descuenta por FIFO y genera PDF.",
    )

    contenedor = ctk.CTkFrame(self.tab_despacho, fg_color="transparent")
    contenedor.pack(fill="both", expand=True, padx=15, pady=6)
    contenedor.grid_columnconfigure(0, weight=3)
    contenedor.grid_columnconfigure(1, weight=2)
    contenedor.grid_rowconfigure(0, weight=1)

    # Izquierda: Catálogo con foto + Carrito
    izq = ctk.CTkFrame(contenedor)
    izq.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=4)
    izq.grid_rowconfigure(1, weight=1)
    izq.grid_rowconfigure(3, weight=1)
    izq.grid_columnconfigure(0, weight=1)

    busq_row = ctk.CTkFrame(izq, fg_color="transparent")
    busq_row.grid(row=0, column=0, sticky="ew", padx=10, pady=(8, 4))
    ctk.CTkLabel(busq_row, text="🔎 Buscar:", font=("Arial", 12, "bold")).pack(
        side="left", padx=4
    )
    self.entry_buscar_desp = ctk.CTkEntry(
        busq_row, width=230, placeholder_text="SKU o Nombre..."
    )
    self.entry_buscar_desp.pack(side="left", padx=4)
    self.entry_buscar_desp.bind("<KeyRelease>", lambda _e: self.cargar_catalogo_despacho())

    cat_sup = ctk.CTkFrame(izq, fg_color="transparent")
    cat_sup.grid(row=1, column=0, sticky="nsew", padx=10, pady=4)

    cols_cat = ("id", "sku", "nombre", "unidad", "stock", "precio", "ubicacion")
    self.tree_cat_desp = ttk.Treeview(
        cat_sup, columns=cols_cat, show="headings", height=7
    )
    for col, txt, w, anc in [
        ("id", "ID", 35, "center"),
        ("sku", "SKU", 75, "center"),
        ("nombre", "Producto", 180, "w"),
        ("unidad", "Unidad", 65, "center"),
        ("stock", "Stock", 65, "center"),
        ("precio", "Precio ($)", 75, "e"),
        ("ubicacion", "Ubicación", 90, "center"),
    ]:
      self.tree_cat_desp.heading(col, text=txt)
      self.tree_cat_desp.column(col, width=w, anchor=anc)
    self.tree_cat_desp.bind("<<TreeviewSelect>>", self._on_seleccion_catalogo_despacho)
    self.tree_cat_desp.pack(side="left", fill="both", expand=True)

    ref_box = ctk.CTkFrame(cat_sup, width=175)
    ref_box.pack(side="right", fill="y", padx=(8, 0))
    ctk.CTkLabel(
        ref_box, text="Referencia Visual", font=("Arial", 11, "bold")
    ).pack(pady=(6, 2))
    self.foto_despacho_preview_img = cargar_foto_producto("", size=(115, 115))
    self.lbl_despacho_foto = ctk.CTkLabel(
        ref_box, text="", image=self.foto_despacho_preview_img
    )
    self.lbl_despacho_foto.pack(padx=6, pady=4)
    self.lbl_despacho_foto_txt = ctk.CTkLabel(
        ref_box,
        text="Sin selección",
        font=("Arial", 10),
        text_color="gray",
        wraplength=155,
    )
    self.lbl_despacho_foto_txt.pack(padx=6, pady=(0, 6))

    ctk.CTkButton(
        izq,
        text="🛒 Agregar al Carrito de Despacho",
        fg_color="green",
        command=self.agregar_carrito_despacho,
    ).grid(row=2, column=0, sticky="ew", padx=10, pady=4)

    cart_box = ctk.CTkFrame(izq)
    cart_box.grid(row=3, column=0, sticky="nsew", padx=10, pady=(4, 8))
    ctk.CTkLabel(
        cart_box, text="🧾 Carrito de Despacho", font=("Arial", 13, "bold")
    ).pack(anchor="w", padx=10, pady=(6, 2))

    cols_cart = ("id", "nombre", "unidad", "cantidad", "precio", "subtotal")
    self.tree_cart_desp = ttk.Treeview(
        cart_box, columns=cols_cart, show="headings", height=6
    )
    for col, txt, w, anc in [
        ("id", "ID", 35, "center"),
        ("nombre", "Producto", 180, "w"),
        ("unidad", "Unidad", 65, "center"),
        ("cantidad", "Cant.", 65, "center"),
        ("precio", "P. Unit", 75, "e"),
        ("subtotal", "Subtotal", 80, "e"),
    ]:
      self.tree_cart_desp.heading(col, text=txt)
      self.tree_cart_desp.column(col, width=w, anchor=anc)
    self.tree_cart_desp.pack(fill="both", expand=True, padx=6, pady=4)

    ctk.CTkButton(
        cart_box,
        text="🗑️ Quitar Ítem",
        fg_color="crimson",
        command=self.quitar_carrito_despacho,
    ).pack(pady=(0, 6))

    # Derecha: Cliente, Comprobante, Pago y Cobro
    der = ctk.CTkFrame(contenedor)
    der.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=4)

    ctk.CTkLabel(
        der, text="👤 Cliente y Facturación", font=("Arial", 15, "bold")
    ).pack(pady=(10, 6))

    self.entry_desp_cli = ctk.CTkEntry(
        der, placeholder_text="Nombre, DUI/NIT o ID cliente..."
    )
    self.entry_desp_cli.pack(fill="x", padx=12, pady=4)

    row_cli_btns = ctk.CTkFrame(der, fg_color="transparent")
    row_cli_btns.pack(fill="x", padx=12, pady=3)
    ctk.CTkButton(
        row_cli_btns, text="🔍 Buscar", command=self.buscar_cliente_despacho
    ).pack(side="left", expand=True, padx=(0, 3))
    ctk.CTkButton(
        row_cli_btns,
        text="Cons. Final",
        fg_color="gray",
        width=105,
        command=self.limpiar_cliente_despacho,
    ).pack(side="left", padx=(3, 0))

    self.combo_desp_cli = ctk.CTkComboBox(
        der,
        values=["Sin coincidencias múltiples"],
        command=self.seleccionar_cliente_despacho_combo,
    )

    self.lbl_desp_cli = ctk.CTkLabel(
        der,
        text="Cliente: Consumidor Final",
        font=("Arial", 11, "italic"),
        text_color="gray",
        wraplength=340,
        justify="left",
    )
    self.lbl_desp_cli.pack(anchor="w", padx=12, pady=4)

    ctk.CTkButton(
        der,
        text="➕ Nuevo Cliente Rápido",
        fg_color="teal",
        command=self.ventana_nuevo_cliente_despacho,
    ).pack(padx=12, pady=(2, 8))

    ctk.CTkLabel(der, text="Tipo de Comprobante:").pack(anchor="w", padx=12)
    self.combo_desp_comp = ctk.CTkComboBox(
        der,
        values=list(logic.TIPOS_COMPROBANTE),
        command=lambda _v: self.actualizar_vista_carrito_despacho(),
    )
    self.combo_desp_comp.pack(fill="x", padx=12, pady=4)
    self.combo_desp_comp.set("CONSUMIDOR_FINAL")

    ctk.CTkLabel(der, text="Forma de Pago:").pack(anchor="w", padx=12)
    self.combo_desp_pago = ctk.CTkComboBox(der, values=list(logic.FORMAS_PAGO))
    self.combo_desp_pago.pack(fill="x", padx=12, pady=4)
    self.combo_desp_pago.set("EFECTIVO")

    self.lbl_desp_sub = ctk.CTkLabel(der, text="Subtotal: $0.00", font=("Arial", 13))
    self.lbl_desp_sub.pack(anchor="e", padx=14, pady=(10, 0))
    self.lbl_desp_iva = ctk.CTkLabel(der, text="IVA (13%): $0.00", font=("Arial", 13))
    self.lbl_desp_iva.pack(anchor="e", padx=14)
    self.lbl_desp_tot = ctk.CTkLabel(
        der, text="TOTAL: $0.00", font=("Arial", 17, "bold")
    )
    self.lbl_desp_tot.pack(anchor="e", padx=14, pady=(2, 8))

    ctk.CTkButton(
        der,
        text="💳 PROCESAR VENTA Y GENERAR PDF",
        fg_color="green",
        height=42,
        font=("Arial", 13, "bold"),
        command=self.procesar_venta_despacho,
    ).pack(fill="x", padx=12, pady=6)

    self._mapa_fotos_desp = {}
    self.cargar_catalogo_despacho()

  def cargar_catalogo_despacho(self):
    for row in self.tree_cat_desp.get_children():
      self.tree_cat_desp.delete(row)
    self._mapa_fotos_desp = {}
    filtro = self.entry_buscar_desp.get().strip() if hasattr(self, "entry_buscar_desp") else ""
    try:
      for p in logic.listar_catalogo(filtro):
        ruta_img = p[7] if len(p) > 7 else ""
        self._mapa_fotos_desp[str(p[0])] = ruta_img
        self.tree_cat_desp.insert(
            "",
            tk.END,
            values=(p[0], p[1], p[2], p[3], f"{p[4]:.2f}", f"${p[5]:.2f}", p[6]),
        )
    except Exception as e:
      messagebox.showerror("Error", f"No se pudo cargar el catálogo de despacho: {e}")

  def _on_seleccion_catalogo_despacho(self, _event=None):
    sel = self.tree_cat_desp.selection()
    if not sel:
      return
    vals = self.tree_cat_desp.item(sel[0])["values"]
    pid = str(vals[0])
    ruta_img = self._mapa_fotos_desp.get(pid, "")
    self.foto_despacho_preview_img = cargar_foto_producto(ruta_img, size=(115, 115))
    self.lbl_despacho_foto.configure(image=self.foto_despacho_preview_img)
    self.lbl_despacho_foto_txt.configure(text=f"[{vals[1]}] {vals[2]}")

  def agregar_carrito_despacho(self):
    if not self._puede_editar_operativo():
      messagebox.showerror("Acceso denegado", "El modo Visitante es de solo lectura.")
      return
    sel = self.tree_cat_desp.selection()
    if not sel:
      messagebox.showwarning("Aviso", "Seleccione un producto del catálogo.")
      return
    p_id, sku, nombre, unidad, stock_disp, precio_str, _ubic = self.tree_cat_desp.item(sel[0])["values"]
    p_id = int(p_id)
    precio = float(str(precio_str).replace("$", ""))
    stock_disp = float(stock_disp)

    dialog = ctk.CTkInputDialog(
        text=f"Cantidad a despachar de '{nombre}'\n(Disponible: {stock_disp:g} {unidad}):",
        title="Cantidad",
    )
    cant_str = dialog.get_input()
    if not cant_str:
      return
    try:
      cant = float(cant_str.replace(",", "."))
      if cant <= 0:
        raise ValueError()
    except ValueError:
      messagebox.showerror("Error", "Ingrese una cantidad válida mayor a 0.")
      return
    if cant > stock_disp:
      messagebox.showerror("Stock insuficiente", f"Disponible: {stock_disp:g} {unidad}.")
      return

    for item in self.carrito_despacho:
      if item["producto_id"] == p_id:
        if item["cantidad"] + cant > stock_disp:
          messagebox.showerror("Stock insuficiente", "Supera el stock disponible.")
          return
        item["cantidad"] += cant
        self.actualizar_vista_carrito_despacho()
        return

    self.carrito_despacho.append({
        "producto_id": p_id,
        "nombre": nombre,
        "unidad": unidad,
        "cantidad": cant,
        "precio_unitario": precio,
    })
    self.actualizar_vista_carrito_despacho()

  def quitar_carrito_despacho(self):
    if not self._puede_editar_operativo():
      messagebox.showerror("Acceso denegado", "El modo Visitante es de solo lectura.")
      return
    sel = self.tree_cart_desp.selection()
    if not sel:
      messagebox.showwarning("Aviso", "Seleccione un ítem del carrito.")
      return
    idx = self.tree_cart_desp.index(sel[0])
    self.carrito_despacho.pop(idx)
    self.actualizar_vista_carrito_despacho()

  def actualizar_vista_carrito_despacho(self):
    for row in self.tree_cart_desp.get_children():
      self.tree_cart_desp.delete(row)
    bruto = 0.0
    for item in self.carrito_despacho:
      sub = round(item["cantidad"] * item["precio_unitario"], 2)
      bruto += sub
      self.tree_cart_desp.insert(
          "",
          tk.END,
          values=(
              item["producto_id"],
              item["nombre"],
              item["unidad"],
              f"{item['cantidad']:g}",
              f"${item['precio_unitario']:.2f}",
              f"${sub:.2f}",
          ),
      )
    subtotal, iva, total = logic.calcular_totales(bruto, self.combo_desp_comp.get())
    self.lbl_desp_sub.configure(text=f"Subtotal: ${subtotal:.2f}")
    self.lbl_desp_iva.configure(text=f"IVA (13%): ${iva:.2f}")
    self.lbl_desp_tot.configure(text=f"TOTAL: ${total:.2f}")

  def _aplicar_cliente_despacho(self, cli):
    self.cliente_id_seleccionado = cli[0]
    nrc_txt = f" | NRC: {cli[3]}" if cli[3] else ""
    self.lbl_desp_cli.configure(
        text=f"Cliente [ID {cli[0]}]: {cli[1]} (Doc: {cli[2]}{nrc_txt})",
        text_color="green",
    )

  def limpiar_cliente_despacho(self):
    self.cliente_id_seleccionado = None
    self.clientes_encontrados = []
    self.entry_desp_cli.delete(0, tk.END)
    self.combo_desp_cli.pack_forget()
    self.lbl_desp_cli.configure(text="Cliente: Consumidor Final", text_color="gray")

  def seleccionar_cliente_despacho_combo(self, etiqueta):
    for cli, texto in self.clientes_encontrados:
      if texto == etiqueta:
        self._aplicar_cliente_despacho(cli)
        return

  def buscar_cliente_despacho(self):
    criterio = self.entry_desp_cli.get().strip()
    if not criterio:
      messagebox.showwarning("Aviso", "Ingrese nombre, documento o ID del cliente.")
      return
    coincidencias = logic.buscar_clientes_mostrador(criterio)
    if len(coincidencias) == 1:
      self.combo_desp_cli.pack_forget()
      self._aplicar_cliente_despacho(coincidencias[0])
    elif len(coincidencias) > 1:
      self.clientes_encontrados = [
          (c, f"ID {c[0]} - {c[1]} | Doc: {c[2]}" + (f" | NRC: {c[3]}" if c[3] else ""))
          for c in coincidencias
      ]
      ops = [x[1] for x in self.clientes_encontrados]
      self.combo_desp_cli.configure(values=ops)
      self.combo_desp_cli.set(ops[0])
      self.combo_desp_cli.pack(fill="x", padx=12, pady=3)
      self._aplicar_cliente_despacho(coincidencias[0])
    else:
      self.cliente_id_seleccionado = None
      self.combo_desp_cli.pack_forget()
      self.lbl_desp_cli.configure(
          text="Cliente no encontrado (Consumidor Final)", text_color="orange"
      )

  def ventana_nuevo_cliente_despacho(self):
    if not self._puede_editar_operativo():
      messagebox.showerror("Acceso denegado", "El modo Visitante es de solo lectura.")
      return
    top = ctk.CTkToplevel(self)
    top.title("Registro Rápido de Cliente")
    top.geometry("390x420")

    ctk.CTkLabel(top, text="Nombre Completo:").pack(anchor="w", padx=20, pady=(14, 2))
    e_nom = ctk.CTkEntry(top, width=340)
    e_nom.pack(padx=20, pady=4)

    ctk.CTkLabel(top, text="Tipo Documento:").pack(anchor="w", padx=20, pady=(6, 2))
    e_tipo = ctk.CTkEntry(top, width=340)
    e_tipo.insert(0, "DUI")
    e_tipo.pack(padx=20, pady=4)

    ctk.CTkLabel(top, text="Número Documento:").pack(anchor="w", padx=20, pady=(6, 2))
    e_doc = ctk.CTkEntry(top, width=340)
    e_doc.pack(padx=20, pady=4)

    ctk.CTkLabel(top, text="NRC (opcional):").pack(anchor="w", padx=20, pady=(6, 2))
    e_nrc = ctk.CTkEntry(top, width=340)
    e_nrc.pack(padx=20, pady=4)

    ctk.CTkLabel(top, text="Teléfono:").pack(anchor="w", padx=20, pady=(6, 2))
    e_tel = ctk.CTkEntry(top, width=340)
    e_tel.pack(padx=20, pady=4)

    def _guardar():
      try:
        nid = logic.crear_cliente({
            "nombre": e_nom.get(),
            "tipo_documento": e_tipo.get(),
            "documento": e_doc.get(),
            "nrc": e_nrc.get(),
            "telefono": e_tel.get(),
        })
        self._aplicar_cliente_despacho((nid, e_nom.get().strip(), e_doc.get().strip(), e_nrc.get().strip()))
        messagebox.showinfo("Éxito", "Cliente registrado y seleccionado.", parent=top)
        top.destroy()
      except ErrorNegocio as e:
        messagebox.showerror("Validación", str(e), parent=top)

    ctk.CTkButton(
        top, text="Guardar y Seleccionar", fg_color="green", command=_guardar
    ).pack(pady=14)

  def procesar_venta_despacho(self):
    if not self._puede_editar_operativo():
      messagebox.showerror("Acceso denegado", "El modo Visitante es de solo lectura.")
      return
    if not self.carrito_despacho:
      messagebox.showwarning("Aviso", "El carrito de despacho está vacío.")
      return
    try:
      venta_id, num_fact = logic.procesar_venta_fifo(
          cliente_id=self.cliente_id_seleccionado,
          tipo_comprobante=self.combo_desp_comp.get(),
          forma_pago=self.combo_desp_pago.get(),
          carrito_items=self.carrito_despacho,
          usuario=self._nombre_responsable_actual(),
      )
      ruta_pdf = logic.generar_factura_pdf(venta_id)
      messagebox.showinfo(
          "Venta completada",
          f"Factura N° {num_fact} generada.\nPDF: {ruta_pdf}",
      )
      self.carrito_despacho = []
      self.actualizar_vista_carrito_despacho()
      self.cargar_catalogo_despacho()
      self.cargar_inventario_general()
      self.cargar_movimientos()
    except ErrorNegocio as e:
      messagebox.showerror("Validación de venta", str(e))
    except Exception as e:
      messagebox.showerror("Error", f"No se pudo procesar la venta: {e}")

  # ==========================================
  # 5. PESTAÑA REGISTRAR PROVEEDOR
  # ==========================================
  def setup_proveedores_tab(self):
    self.crear_banner_pestana(
        self.tab_proveedores,
        "prov",
        "Registro Completo de Proveedores",
        "Datos fiscales, contacto comercial, plazos de crédito y tiempos de entrega.",
    )

    form_frame = ctk.CTkFrame(self.tab_proveedores)
    form_frame.pack(fill="x", padx=20, pady=10)

    ctk.CTkLabel(form_frame, text="Empresa Proveedora:").grid(
        row=0, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_empresa = ctk.CTkEntry(
        form_frame, width=220, placeholder_text="Ej: Distribuidora Industrial S.A."
    )
    self.entry_prov_empresa.grid(row=0, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="ID Fiscal (NIT/NRC):").grid(
        row=0, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_idfiscal = ctk.CTkEntry(
        form_frame, width=220, placeholder_text="Ej: 0614-120590-101-2"
    )
    self.entry_prov_idfiscal.grid(row=0, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Dirección Física:").grid(
        row=1, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_dir = ctk.CTkEntry(
        form_frame, width=220, placeholder_text="Ej: Blvd. del Ejército, Km 5, San Salvador"
    )
    self.entry_prov_dir.grid(row=1, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Nombre Contacto:").grid(
        row=1, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_contacto = ctk.CTkEntry(
        form_frame, width=220, placeholder_text="Ej: Carlos Mendoza"
    )
    self.entry_prov_contacto.grid(row=1, column=3, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Teléfono:").grid(
        row=2, column=0, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_tel = ctk.CTkEntry(
        form_frame, width=220, placeholder_text="Ej: 2222-3333 / 7000-0000"
    )
    self.entry_prov_tel.grid(row=2, column=1, padx=10, pady=5)

    ctk.CTkLabel(form_frame, text="Correo Electrónico:").grid(
        row=2, column=2, padx=10, pady=5, sticky="w"
    )
    self.entry_prov_correo = ctk.CTkEntry(
        form_frame, width=220, placeholder_text="Ej: ventas@proveedor.com"
    )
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
    if not self._puede_administrar_inventario():
      messagebox.showerror("Acceso denegado", "Tu rol actual no permite registrar proveedores.")
      return
    datos = {
        "empresa": self.entry_prov_empresa.get(),
        "id_fiscal": self.entry_prov_idfiscal.get(),
        "direccion": self.entry_prov_dir.get(),
        "contacto": self.entry_prov_contacto.get(),
        "tel": self.entry_prov_tel.get(),
        "correo": self.entry_prov_correo.get(),
        "plazos": self.entry_prov_plazos.get(),
        "tiempos": self.entry_prov_tiempos.get(),
    }

    try:
      logic.crear_proveedor(datos)

      messagebox.showinfo(
          "Éxito", f"Proveedor '{datos['empresa'].strip()}' guardado con éxito."
      )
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

    except ErrorNegocio as e:
      messagebox.showerror("Validación", str(e))
    except Exception as e:
      messagebox.showerror("Error", f"No se pudo guardar el proveedor: {e}")

  # ==========================================
  # 6. PESTAÑA VER PROVEEDORES
  # ==========================================
  def setup_ver_proveedores_tab(self):
    self.crear_banner_pestana(
        self.tab_ver_proveedores,
        "dir_prov",
        "Directorio General de Proveedores y Condiciones Comerciales",
        "Consulta de proveedores activos, contactos, plazos de pago y entregas.",
    )

    top_frame = ctk.CTkFrame(self.tab_ver_proveedores, fg_color="transparent")
    top_frame.pack(fill="x", padx=20, pady=5)

    self.btn_act_prov = ctk.CTkButton(
        top_frame,
        text="🔄 Actualizar Directorio",
        fg_color="teal",
        command=self.cargar_tabla_proveedores,
    )
    self.btn_act_prov.pack(side="left", padx=5)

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

    try:
      proveedores = logic.listar_proveedores()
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
      messagebox.showerror("Error", f"No se pudo cargar el directorio: {e}")

  # ==========================================
  # 7. PESTAÑA HISTORIAL Y MOVIMIENTOS (KARDEX)
  # ==========================================
  def setup_movimientos_tab(self):
    self.crear_banner_pestana(
        self.tab_movimientos,
        "mov",
        "Historial Completo de Movimientos, Entradas, Ventas y Calendario",
        "Kardex trazable por fecha, tipo de operación, SKU o lote de recepción.",
    )

    filter_frame = ctk.CTkFrame(self.tab_movimientos)
    filter_frame.pack(fill="x", padx=20, pady=5)

    ctk.CTkLabel(filter_frame, text="Tipo de Movimiento:").grid(
        row=0, column=0, padx=10, pady=8, sticky="w"
    )
    self.combo_filtro_tipo = ctk.CTkComboBox(
        filter_frame,
        values=["TODOS"] + list(logic.TIPOS_MOVIMIENTO),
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

    self.btn_buscar_mov = ctk.CTkButton(
        filter_frame,
        text="🔍 Buscar en Registro",
        fg_color="teal",
        command=self.cargar_movimientos,
    )
    self.btn_buscar_mov.grid(row=0, column=4, padx=15, pady=8)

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

    try:
      movimientos = logic.listar_movimientos(
          tipo=tipo_sel, busqueda=busqueda, limite=150
      )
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
      messagebox.showerror("Error", f"No se pudo cargar el historial: {e}")

  # ==========================================
  # 8. PESTAÑA USUARIOS Y ROLES
  # ==========================================
  def setup_usuarios_tab(self):
    self.crear_banner_pestana(
        self.tab_usuarios,
        "usr",
        "Administración de Usuarios y Roles",
        "Roles: PROGRAMADOR (total), ADMINISTRADOR (jefe), VENDEDOR (empleados), VISITANTE (solo lectura).",
    )

    alta = ctk.CTkFrame(self.tab_usuarios)
    alta.pack(fill="x", padx=20, pady=8)

    self.entry_usr_user = ctk.CTkEntry(alta, width=150, placeholder_text="Usuario")
    self.entry_usr_user.pack(side="left", padx=6, pady=8)

    self.entry_usr_nombre = ctk.CTkEntry(alta, width=210, placeholder_text="Nombre completo")
    self.entry_usr_nombre.pack(side="left", padx=6, pady=8)

    self.entry_usr_pass = ctk.CTkEntry(alta, width=150, show="*", placeholder_text="Contraseña")
    self.entry_usr_pass.pack(side="left", padx=6, pady=8)

    self.combo_usr_rol = ctk.CTkComboBox(
        alta, values=list(logic.ROLES_REGISTRO_PUBLICO), width=165
    )
    self.combo_usr_rol.pack(side="left", padx=6, pady=8)
    self.combo_usr_rol.set("VENDEDOR")

    ctk.CTkButton(
        alta, text="Crear Usuario", fg_color="green", command=self.crear_usuario_panel
    ).pack(side="left", padx=8, pady=8)

    self.btn_act_usr = ctk.CTkButton(
        alta, text="🔄 Refrescar", fg_color="teal", command=self.cargar_tabla_usuarios
    )
    self.btn_act_usr.pack(side="right", padx=8, pady=8)

    tabla_usr = ctk.CTkFrame(self.tab_usuarios)
    tabla_usr.pack(fill="both", expand=True, padx=20, pady=8)

    cols_usr = ("id", "username", "nombre", "rol", "estado", "fecha")
    self.tree_usuarios = ttk.Treeview(
        tabla_usr, columns=cols_usr, show="headings", height=14
    )
    for col, txt, w, anc in [
        ("id", "ID", 45, "center"),
        ("username", "Usuario", 140, "w"),
        ("nombre", "Nombre Completo", 220, "w"),
        ("rol", "Rol", 140, "center"),
        ("estado", "Estado", 90, "center"),
        ("fecha", "Fecha Alta", 160, "center"),
    ]:
      self.tree_usuarios.heading(col, text=txt)
      self.tree_usuarios.column(col, width=w, anchor=anc)
    self.tree_usuarios.pack(fill="both", expand=True, padx=6, pady=6)

  def crear_usuario_panel(self):
    if not self._puede_gestionar_usuarios():
      messagebox.showerror("Acceso denegado", "Solo Administrador o Programador puede crear usuarios.")
      return
    try:
      logic.registrar_usuario(
          username=self.entry_usr_user.get(),
          nombre_completo=self.entry_usr_nombre.get(),
          password=self.entry_usr_pass.get(),
          rol=self.combo_usr_rol.get(),
      )
      messagebox.showinfo("Éxito", "Usuario creado correctamente.")
      self.entry_usr_user.delete(0, tk.END)
      self.entry_usr_nombre.delete(0, tk.END)
      self.entry_usr_pass.delete(0, tk.END)
      self.cargar_tabla_usuarios()
    except ErrorNegocio as e:
      messagebox.showerror("Validación", str(e))

  def cargar_tabla_usuarios(self):
    if not self._puede_gestionar_usuarios():
      return
    for row in self.tree_usuarios.get_children():
      self.tree_usuarios.delete(row)
    try:
      for u in logic.listar_usuarios():
        self.tree_usuarios.insert(
            "",
            tk.END,
            values=(
                u[0],
                u[1],
                u[2],
                u[3],
                "Activo" if u[4] else "Inactivo",
                u[5] or "N/A",
            ),
        )
    except Exception as e:
      messagebox.showerror("Error", f"No se pudieron cargar los usuarios: {e}")

  # ==========================================
  # 9. PESTAÑA AJUSTES DE EMPRESA
  # ==========================================
  def setup_config_tab(self):
    self.crear_banner_pestana(
        self.tab_config,
        "cfg",
        "Configuración de la Empresa, Datos Fiscales y Logotipo",
        "Estos datos y el logotipo aparecen en facturas PDF, encabezados y reportes.",
    )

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
    if not self._puede_configurar_empresa():
      messagebox.showerror("Acceso denegado", "Solo Administrador o Programador puede cambiar el logo.")
      return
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
    try:
      res = logic.obtener_config()
      if res:
        self.entry_cfg_nombre.delete(0, tk.END)
        self.entry_cfg_nit.delete(0, tk.END)
        self.entry_cfg_tel.delete(0, tk.END)
        self.entry_cfg_dir.delete(0, tk.END)
        self.entry_cfg_logo.delete(0, tk.END)

        self.entry_cfg_nombre.insert(0, res[0] or "")
        self.entry_cfg_nit.insert(0, res[1] or "")
        self.entry_cfg_tel.insert(0, res[2] or "")
        self.entry_cfg_dir.insert(0, res[3] or "")
        self.entry_cfg_logo.insert(0, res[4] or "")
    except Exception:
      pass

  def guardar_configuracion(self):
    if not self._puede_configurar_empresa():
      messagebox.showerror("Acceso denegado", "Solo Administrador o Programador puede modificar ajustes.")
      return
    try:
      nombre = self.entry_cfg_nombre.get().strip()
      nit = self.entry_cfg_nit.get().strip()
      logo_path = self.entry_cfg_logo.get().strip()

      logic.guardar_config(
          nombre=nombre,
          nit=nit,
          tel=self.entry_cfg_tel.get(),
          direccion=self.entry_cfg_dir.get(),
          logo_path=logo_path,
      )
      self.logo_img = cargar_logo_empresa(logo_path, size=(46, 46))
      self.lbl_header_logo.configure(image=self.logo_img)
      self.lbl_header_nombre.configure(text=nombre or "Ferretería")
      self.lbl_header_sub.configure(
          text=f"Panel de Administración, Inventario y Despacho  |  NIT/NRC: {nit or 'N/A'}"
      )
      messagebox.showinfo(
          "Éxito",
          "Configuración de la empresa y logotipo actualizados correctamente.",
      )
    except Exception as e:
      messagebox.showerror(
          "Error", f"No se pudo guardar la configuración: {e}"
      )


# ==========================================
# BLOQUE DE ARRANQUE
# ==========================================
if __name__ == "__main__":
  app = AppAdministracion()
  app.mainloop()
