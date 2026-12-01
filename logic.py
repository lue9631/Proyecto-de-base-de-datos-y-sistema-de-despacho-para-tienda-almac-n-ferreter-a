"""Lógica de negocio de la ferretería.

Todas las operaciones que modifican datos corren dentro de UNA transacción:
o se guarda todo, o no se guarda nada (nunca queda stock a medias).
"""

from contextlib import contextmanager
import csv
from datetime import datetime, timedelta
import hashlib
import math
import os
import re
import secrets
import shutil
import sqlite3

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from database import BASE_DIR, DIR_IMAGENES_PROD, ahora, conectar

# ==========================================
# CONFIGURACIÓN FISCAL Y ROLES
# ==========================================
IVA_TASA = 0.13
# False = el precio de venta NO incluye IVA: se le suma 13 % (comportamiento original).
# True  = en CONSUMIDOR_FINAL el precio ya incluye IVA (el IVA se desglosa del total).
# En CREDITO_FISCAL siempre se suma el IVA al precio.
PRECIOS_INCLUYEN_IVA_EN_CONSUMIDOR_FINAL = False

TIPOS_COMPROBANTE = ("CONSUMIDOR_FINAL", "CREDITO_FISCAL")
FORMAS_PAGO = ("EFECTIVO", "TARJETA", "TRANSFERENCIA", "CREDITO")
ROLES_SISTEMA = ("PROGRAMADOR", "ADMINISTRADOR", "VENDEDOR", "VISITANTE")
ROLES_REGISTRO_PUBLICO = ("ADMINISTRADOR", "VENDEDOR", "VISITANTE")
EPS = 1e-9

DIR_FACTURAS = os.path.join(BASE_DIR, "facturas")


class ErrorNegocio(ValueError):
  """Error 'esperado' (dato inválido, stock insuficiente...). Su mensaje se puede
  mostrar tal cual al usuario."""


# ==========================================
# UTILIDADES
# ==========================================
@contextmanager
def transaccion():
  """Abre una transacción con bloqueo de escritura. Hace commit al salir sin error,
  rollback si hay cualquier excepción, y siempre cierra la conexión."""
  conn = conectar()
  try:
    conn.execute("BEGIN IMMEDIATE")
    yield conn
    conn.commit()
  except sqlite3.IntegrityError as e:
    conn.rollback()
    raise ErrorNegocio(_traducir_integridad(e)) from e
  except Exception:
    conn.rollback()
    raise
  finally:
    conn.close()


def _traducir_integridad(e):
  msg = str(e)
  if "productos.sku" in msg:
    return "Ya existe un producto con ese SKU."
  if "clientes.numero_documento" in msg:
    return "Ya existe un cliente con ese número de documento."
  if "usuarios.username" in msg:
    return "Ya existe un usuario con ese nombre de inicio de sesión."
  if "FOREIGN KEY" in msg:
    return "El registro hace referencia a un dato que no existe (producto, proveedor o cliente)."
  return f"No se pudo guardar por una restricción de la base de datos: {msg}"


def _num(valor, campo, minimo=0.0, estricto=False, vacio=None):
  """Convierte a float validando. 'estricto' exige > minimo; si no, >= minimo."""
  txt = "" if valor is None else str(valor).strip().replace(",", ".")
  if txt == "":
    if vacio is not None:
      return vacio
    raise ErrorNegocio(f"'{campo}' es obligatorio.")
  try:
    n = float(txt)
  except ValueError:
    raise ErrorNegocio(f"'{campo}' debe ser un número válido.") from None
  if not math.isfinite(n):
    raise ErrorNegocio(f"'{campo}' debe ser un número válido.")
  if estricto and n <= minimo:
    raise ErrorNegocio(f"'{campo}' debe ser mayor que {minimo:g}.")
  if not estricricto and n < minimo:
    raise ErrorNegocio(f"'{campo}' no puede ser menor que {minimo:g}.")
  return n


def _fecha(texto, campo):
  texto = (texto or "").strip()
  if not texto:
    return None
  try:
    datetime.strptime(texto, "%Y-%m-%d")
  except ValueError:
    raise ErrorNegocio(f"'{campo}' debe tener el formato AAAA-MM-DD.") from None
  return texto


def _texto(valor):
  return (valor or "").strip()


def ubicacion_texto(pasillo, estante):
  partes = [p for p in (_texto(pasillo), _texto(estante)) if p]
  return " / ".join(partes) if partes else "N/A"


def calcular_totales(bruto, tipo_comprobante):
  """Devuelve (subtotal, iva, total) a partir de la suma de líneas ('bruto').
  Se usa tanto en pantalla como al guardar, para que siempre coincidan."""
  bruto = round(bruto, 2)
  if PRECIOS_INCLUYEN_IVA_EN_CONSUMIDOR_FINAL and tipo_comprobante == "CONSUMIDOR_FINAL":
    total = bruto
    subtotal = round(total / (1 + IVA_TASA), 2)
    iva = round(total - subtotal, 2)
  else:
    subtotal = bruto
    iva = round(subtotal * IVA_TASA, 2)
    total = round(subtotal + iva, 2)
  return subtotal, iva, total


def resolver_ruta_imagen_producto(imagen_path):
  """Resuelve rutas relativas guardadas en la BD (ej. 'media/productos/prod_1.png')
  o rutas absolutas existentes."""
  ruta = _texto(imagen_path)
  if not ruta:
    return ""
  if os.path.isabs(ruta) and os.path.isfile(ruta):
    return ruta
  candidata = os.path.join(BASE_DIR, ruta)
  if os.path.isfile(candidata):
    return candidata
  if os.path.isfile(ruta):
    return ruta
  return ""


def _guardar_foto_producto(ruta_origen, sku):
  """Copia la imagen de referencia del producto a media/productos/ y devuelve
  la ruta relativa respecto a BASE_DIR."""
  origen = _texto(ruta_origen)
  if not origen:
    return ""
  ruta_resuelta = resolver_ruta_imagen_producto(origen) or origen
  if not os.path.isfile(ruta_resuelta):
    raise ErrorNegocio("La imagen de referencia seleccionada no existe en el disco.")
  os.makedirs(DIR_IMAGENES_PROD, exist_ok=True)
  ext = os.path.splitext(ruta_resuelta)[1].lower()
  if ext not in (".png", ".jpg", ".jpeg", ".webp", ".bmp"):
    ext = ".png"
  sku_limpio = re.sub(r"[^A-Za-z0-9_-]", "_", _texto(sku) or "prod")
  nombre_archivo = f"prod_{sku_limpio}_{secrets.token_hex(3)}{ext}"
  destino = os.path.join(DIR_IMAGENES_PROD, nombre_archivo)
  if os.path.abspath(ruta_resuelta) != os.path.abspath(destino):
    shutil.copy2(ruta_resuelta, destino)
  return os.path.relpath(destino, BASE_DIR).replace(os.sep, "/")


def _registrar_movimiento(cur, producto_id, lote_id, tipo, cantidad, costo, precio,
                          referencia_id, usuario, fecha, nota=None):
  cur.execute(
      """
      INSERT INTO movimientos (producto_id, lote_id, tipo_movimiento, cantidad, costo_unitario,
                               precio_venta, referencia_id, usuario, nota, fecha)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
      """,
      (producto_id, lote_id, tipo, cantidad, costo, precio, referencia_id, usuario, nota, fecha),
  )


def _consumir_fifo(cur, producto_id, cantidad):
  """Descuenta `cantidad` de los lotes más antiguos primero (FIFO).
  Devuelve [(lote_id, cantidad_tomada, costo_unitario), ...]."""
  cur.execute(
      """
      SELECT id, cantidad_actual, costo_unitario FROM lotes
      WHERE producto_id = ? AND cantidad_actual > 0
      ORDER BY fecha_ingreso ASC, id ASC
      """,
      (producto_id,),
  )
  restante = cantidad
  plan = []
  for lote_id, disponible, costo in cur.fetchall():
    if restante <= EPS:
      break
    tomar = min(disponible, restante)
    plan.append((lote_id, tomar, costo))
    restante -= tomar
  if restante > EPS:
    raise ErrorNegocio(
        "Inconsistencia de inventario: el stock del producto no coincide con la suma de sus"
        " lotes. Use 'Reparar stock' en la pestaña Alertas y Reportes."
    )
  for lote_id, tomar, _ in plan:
    cur.execute(
        "UPDATE lotes SET cantidad_actual = MAX(cantidad_actual - ?, 0) WHERE id = ?",
        (tomar, lote_id),
    )
  return plan


# ==========================================
# USUARIOS Y AUTENTICACIÓN
# ==========================================
def _hashear_password(password, salt_hex=None):
  if not salt_hex:
    salt_hex = secrets.token_hex(16)
  dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_hex.encode("utf-8"), 120_000)
  return f"{salt_hex}${dk.hex()}"


def _verificar_password(password, almacenado):
  if not almacenado or "$" not in almacenado:
    return False
  salt_hex, hash_hex = almacenado.split("$", 1)
  calculado = _hashear_password(password, salt_hex).split("$", 1)[1]
  return secrets.compare_digest(calculado, hash_hex)


def hay_usuarios_registrados():
  conn = conectar()
  total = conn.execute("SELECT COUNT(*) FROM usuarios WHERE activo = 1").fetchone()[0]
  conn.close()
  return total > 0


def registrar_usuario(username, nombre_completo, password, rol=None):
  """Registra un usuario. Si aún no existe ningún usuario activo en el sistema,
  el primer registro queda como PROGRAMADOR (acceso completo del desarrollador)
  a menos que se especifique otro rol válido."""
  user = _texto(username).lower()
  nombre = _texto(nombre_completo)
  clave = password or ""

  if not user or not nombre:
    raise ErrorNegocio("Usuario y Nombre Completo son obligatorios.")
  if len(clave) < 4:
    raise ErrorNegocio("La contraseña debe tener al menos 4 caracteres.")

  primer_usuario = not hay_usuarios_registrados()
  rol_final = (rol or "").strip().upper()
  if not rol_final:
    rol_final = "PROGRAMADOR" if primer_usuario else "VENDEDOR"
  if rol_final not in ROLES_SISTEMA:
    raise ErrorNegocio("Rol de usuario no válido.")

  pw_hash = _hashear_password(clave)
  fecha = ahora()
  with transaccion() as conn:
    cur = conn.execute(
        """
        INSERT INTO usuarios (username, nombre_completo, password_hash, rol, activo, fecha_creacion)
        VALUES (?, ?, ?, ?, 1, ?)
        """,
        (user, nombre, pw_hash, rol_final, fecha),
    )
    uid = cur.lastrowid
  return {
      "id": uid,
      "username": user,
      "nombre_completo": nombre,
      "rol": rol_final,
  }


def autenticar_usuario(username, password):
  """Valida credenciales y devuelve un diccionario de sesión o lanza ErrorNegocio."""
  user = _texto(username).lower()
  clave = password or ""
  if not user or not clave:
    raise ErrorNegocio("Ingrese su usuario y contraseña.")

  conn = conectar()
  fila = conn.execute(
      """
      SELECT id, username, nombre_completo, password_hash, rol, activo
      FROM usuarios WHERE username = ?
      """,
      (user,),
  ).fetchone()
  conn.close()

  if not fila or not fila[5]:
    raise ErrorNegocio("Usuario o contraseña incorrectos.")
  if not _verificar_password(clave, fila[3]):
    raise ErrorNegocio("Usuario o contraseña incorrectos.")

  return {
      "id": fila[0],
      "username": fila[1],
      "nombre_completo": fila[2],
      "rol": (fila[4] or "VISITANTE").upper(),
  }


def listar_usuarios():
  conn = conectar()
  filas = conn.execute(
      """
      SELECT id, username, nombre_completo, rol, activo, fecha_creacion
      FROM usuarios ORDER BY id ASC
      """
  ).fetchall()
  conn.close()
  return filas


def cambiar_rol_usuario(usuario_id, nuevo_rol):
  rol_limpio = (nuevo_rol or "").strip().upper()
  if rol_limpio not in ROLES_SISTEMA:
    raise ErrorNegocio("Rol no válido.")
  with transaccion() as conn:
    cur = conn.execute("UPDATE usuarios SET rol = ? WHERE id = ?", (rol_limpio, usuario_id))
    if cur.rowcount == 0:
      raise ErrorNegocio("Usuario no encontrado.")


def cambiar_estado_usuario(usuario_id, activo):
  estado = 1 if activo else 0
  with transaccion() as conn:
    cur = conn.execute("UPDATE usuarios SET activo = ? WHERE id = ?", (estado, usuario_id))
    if cur.rowcount == 0:
      raise ErrorNegocio("Usuario no encontrado.")


def resetear_password_usuario(usuario_id, nueva_password):
  if not nueva_password or len(nueva_password) < 4:
    raise ErrorNegocio("La nueva contraseña debe tener al menos 4 caracteres.")
  pw_hash = _hashear_password(nueva_password)
  with transaccion() as conn:
    cur = conn.execute(
        "UPDATE usuarios SET password_hash = ? WHERE id = ?", (pw_hash, usuario_id)
    )
    if cur.rowcount == 0:
      raise ErrorNegocio("Usuario no encontrado.")


# ==========================================
# PRODUCTOS
# ==========================================
def crear_producto(sku, nombre, descripcion, unidad, precio_venta, costo, stock_inicial,
                   stock_minimo=0, pasillo="", estante="", proveedor_id=None,
                   encargado=None, usuario="Administrador", imagen_path=""):
  sku, nombre = _texto(sku), _texto(nombre)
  if not sku or not nombre:
    raise ErrorNegocio("SKU y Nombre son obligatorios.")
  precio = _num(precio_venta, "Precio de venta", 0)
  costo = _num(costo, "Precio de compra", 0, vacio=0.0)
  stock = _num(stock_inicial, "Stock inicial", 0, vacio=0.0)
  minimo = _num(stock_minimo, "Stock mínimo", 0, vacio=0.0)
  ruta_img_rel = _guardar_foto_producto(imagen_path, sku)
  enc = encargado or {}
  fecha = ahora()

  with transaccion() as conn:
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO productos (sku, codigo_sku, nombre, descripcion, imagen_path, unidad_medida,
                               stock_actual, stock_minimo, precio_venta, pasillo, estante,
                               proveedor_id, encargado_nombre, encargado_doc, encargado_correo,
                               encargado_tel, activo, fecha_creacion)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (sku, sku, nombre, _texto(descripcion), ruta_img_rel, unidad, stock, minimo, precio,
         _texto(pasillo), _texto(estante), proveedor_id, _texto(enc.get("nombre")),
         _texto(enc.get("doc")), _texto(enc.get("correo")), _texto(enc.get("tel")), fecha),
    )
    prod_id = cur.lastrowid
    if stock > 0:
      cur.execute(
          """
          INSERT INTO lotes (producto_id, proveedor_id, codigo_lote, id_recepcion, costo_unitario,
                             precio_venta, costo_total, cantidad_inicial, cantidad_actual, pasillo,
                             estante, usuario_responsable, encargado_nombre, encargado_doc,
                             encargado_correo, encargado_tel, fecha_ingreso)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
          """,
          (prod_id, proveedor_id, f"LOT-INIT-{sku}", f"INIT-{sku}", costo, precio,
           round(stock * costo, 2), stock, stock, _texto(pasillo), _texto(estante),
           _texto(enc.get("nombre")) or usuario, _texto(enc.get("nombre")),
           _texto(enc.get("doc")), _texto(enc.get("correo")), _texto(enc.get("tel")), fecha),
      )
      lote_id = cur.lastrowid
      _registrar_movimiento(cur, prod_id, lote_id, "COMPRA_INICIAL", stock, costo, precio,
                            prod_id, usuario, fecha)
  return prod_id


def actualizar_producto(producto_id, sku, nombre, descripcion, unidad, precio_venta,
                        stock_minimo, pasillo, estante, proveedor_id, encargado=None,
                        imagen_path=None):
  """Edita datos del producto. El stock NO se edita aquí (se mueve con lotes, ventas,
  mermas o devoluciones para no perder trazabilidad)."""
  sku, nombre = _texto(sku), _texto(nombre)
  if not sku or not nombre:
    raise ErrorNegocio("SKU y Nombre son obligatorios.")
  precio = _num(precio_venta, "Precio de venta", 0)
  minimo = _num(stock_minimo, "Stock mínimo", 0, vacio=0.0)
  enc = encargado or {}
  with transaccion() as conn:
    cur = conn.cursor()
    cur.execute("SELECT imagen_path FROM productos WHERE id=?", (producto_id,))
    actual = cur.fetchone()
    if not actual:
      raise ErrorNegocio("El producto no existe.")
    if imagen_path is None:
      ruta_img = actual[0] or ""
    else:
      ruta_img = _guardar_foto_producto(imagen_path, sku)

    cur.execute(
        """
        UPDATE productos SET sku=?, codigo_sku=?, nombre=?, descripcion=?, imagen_path=?,
               unidad_medida=?, precio_venta=?, stock_minimo=?, pasillo=?, estante=?,
               proveedor_id=?, encargado_nombre=?, encargado_doc=?, encargado_correo=?,
               encargado_tel=?
        WHERE id=?
        """,
        (sku, sku, nombre, _texto(descripcion), ruta_img, unidad, precio, minimo,
         _texto(pasillo), _texto(estante), proveedor_id, _texto(enc.get("nombre")),
         _texto(enc.get("doc")), _texto(enc.get("correo")), _texto(enc.get("tel")), producto_id),
    )


def eliminar_producto(producto_id):
  """Elimina el producto si nunca tuvo movimientos; si tiene historial lo desactiva
  (para no romper el kardex ni las facturas). Devuelve 'eliminado' o 'desactivado'."""
  with transaccion() as conn:
    cur = conn.cursor()
    cur.execute("SELECT stock_actual FROM productos WHERE id=?", (producto_id,))
    fila = cur.fetchone()
    if not fila:
      raise ErrorNegocio("El producto no existe.")
    if fila[0] > EPS:
      raise ErrorNegocio(
          "El producto todavía tiene stock. Registre una merma o véndalo antes de eliminarlo."
      )
    cur.execute("SELECT (SELECT COUNT(*) FROM movimientos WHERE producto_id=?)"
                " + (SELECT COUNT(*) FROM detalle_ventas WHERE producto_id=?)"
                " + (SELECT COUNT(*) FROM lotes WHERE producto_id=?)",
                (producto_id, producto_id, producto_id))
    if cur.fetchone()[0] == 0:
      cur.execute("DELETE FROM productos WHERE id=?", (producto_id,))
      return "eliminado"
    cur.execute("UPDATE productos SET activo=0 WHERE id=?", (producto_id,))
    return "desactivado"


def obtener_producto(producto_id):
  conn = conectar()
  cur = conn.execute(
      """
      SELECT id, COALESCE(sku, codigo_sku), nombre, descripcion, unidad_medida, stock_actual,
             stock_minimo, precio_venta, pasillo, estante, proveedor_id, encargado_nombre,
             encargado_doc, encargado_correo, encargado_tel, COALESCE(imagen_path, '')
      FROM productos WHERE id=?
      """,
      (producto_id,),
  )
  fila = cur.fetchone()
  conn.close()
  return fila


def listar_productos(filtro=""):
  """Inventario general: (id, sku, nombre, unidad, stock, ultimo_costo, precio_venta,
  pasillo, estante, proveedor, encargado, fecha, stock_minimo, imagen_path)."""
  conn = conectar()
  sql = """
      SELECT p.id, COALESCE(p.sku, p.codigo_sku), p.nombre, p.unidad_medida, p.stock_actual,
             COALESCE((SELECT costo_unitario FROM lotes WHERE producto_id = p.id
                       ORDER BY id DESC LIMIT 1), 0.0),
             p.precio_venta, p.pasillo, p.estante, COALESCE(pr.nombre_empresa, 'Sin proveedor'),
             COALESCE(p.encargado_nombre, 'N/A'), p.fecha_creacion, COALESCE(p.stock_minimo, 0),
             COALESCE(p.imagen_path, '')
      FROM productos p LEFT JOIN proveedores pr ON p.proveedor_id = pr.id
      WHERE p.activo = 1
  """
  params = []
  if filtro:
    sql += " AND (p.nombre LIKE ? OR p.sku LIKE ? OR p.codigo_sku LIKE ?)"
    params = [f"%{filtro}%"] * 3
  sql += " ORDER BY p.nombre COLLATE NOCASE"
  filas = conn.execute(sql, params).fetchall()
  conn.close()
  return filas


def listar_catalogo(filtro=""):
  """Catálogo del mostrador: (id, sku, nombre, unidad, stock, precio, ubicacion, imagen_path)."""
  conn = conectar()
  sql = """
      SELECT id, COALESCE(sku, codigo_sku), nombre, unidad_medida, stock_actual, precio_venta,
             pasillo, estante, COALESCE(imagen_path, '')
      FROM productos WHERE activo = 1
  """
  params = []
  if filtro:
    sql += " AND (nombre LIKE ? OR sku LIKE ? OR codigo_sku LIKE ?)"
    params = [f"%{filtro}%"] * 3
  sql += " ORDER BY nombre COLLATE NOCASE"
  filas = conn.execute(sql, params).fetchall()
  conn.close()
  return [
      (f[0], f[1], f[2], f[3], f[4], f[5], ubicacion_texto(f[6], f[7]), f[8]) for f in filas
  ]


def registrar_merma(producto_id, cantidad, motivo, usuario="Administrador"):
  """Baja de inventario (daño, pérdida, vencimiento, conteo físico). Sale por FIFO."""
  cantidad = _num(cantidad, "Cantidad", 0, estricto=True)
  motivo = _texto(motivo)
  if not motivo:
    raise ErrorNegocio("Indique el motivo de la merma.")
  fecha = ahora()
  with transaccion() as conn:
    cur = conn.cursor()
    cur.execute("SELECT stock_actual FROM productos WHERE id=?", (producto_id,))
    fila = cur.fetchone()
    if not fila:
      raise ErrorNegocio("El producto no existe.")
    if fila[0] + EPS < cantidad:
      raise ErrorNegocio(f"Solo hay {fila[0]:g} en stock; no se pueden dar de baja {cantidad:g}.")
    for lote_id, tomar, costo in _consumir_fifo(cur, producto_id, cantidad):
      _registrar_movimiento(cur, producto_id, lote_id, "MERMA", tomar, costo, None,
                            None, usuario, fecha, motivo)
    cur.execute("UPDATE productos SET stock_actual = stock_actual - ? WHERE id=?",
                (cantidad, producto_id))


# ==========================================
# LOTES / COMPRAS
# ==========================================
def registrar_compra_lote(producto_id, proveedor_id, id_recepcion, codigo_lote, cantidad,
                          costo_unitario, precio_venta, fecha_fab="", fecha_cad="",
                          pasillo="", estante="", encargado=None, usuario="Administrador"):
  """Entrada de mercancía por lote: crea el lote, suma stock y deja el movimiento en el
  kardex. Actualiza el precio de venta vigente del producto."""
  id_recepcion, codigo_lote = _texto(id_recepcion), _texto(codigo_lote)
  if not id_recepcion or not codigo_lote:
    raise ErrorNegocio("El ID de recepción y el código de lote son obligatorios.")
  cantidad = _num(cantidad, "Cantidad", 0, estricto=True)
  costo = _num(costo_unitario, "Precio de compra", 0)
  precio = _num(precio_venta, "Precio de venta", 0)
  f_fab, f_cad = _fecha(fecha_fab, "Fecha de fabricación"), _fecha(fecha_cad, "Fecha de caducidad")
  if f_fab and f_cad and f_cad < f_fab:
    raise ErrorNegocio("La fecha de caducidad no puede ser anterior a la de fabricación.")
  enc = encargado or {}
  fecha = ahora()

  with transaccion() as conn:
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM productos WHERE id=? AND activo=1", (producto_id,))
    if not cur.fetchone():
      raise ErrorNegocio(f"El producto con ID {producto_id} no existe.")
    if proveedor_id is not None:
      cur.execute("SELECT 1 FROM proveedores WHERE id=?", (proveedor_id,))
      if not cur.fetchone():
        raise ErrorNegocio(f"El proveedor con ID {proveedor_id} no existe.")
    cur.execute(
        """
        INSERT INTO lotes (producto_id, proveedor_id, id_recepcion, codigo_lote, costo_unitario,
                           precio_venta, costo_total, cantidad_inicial, cantidad_actual,
                           fecha_fabricacion, fecha_caducidad, pasillo, estante,
                           usuario_responsable, encargado_nombre, encargado_doc, encargado_correo,
                           encargado_tel, fecha_ingreso)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (producto_id, proveedor_id, id_recepcion, codigo_lote, costo, precio,
         round(cantidad * costo, 2), cantidad, cantidad, f_fab, f_cad, _texto(pasillo),
         _texto(estante), _texto(enc.get("nombre")) or usuario, _texto(enc.get("nombre")),
         _texto(enc.get("doc")), _texto(enc.get("correo")), _texto(enc.get("tel")), fecha),
    )
    lote_id = cur.lastrowid
    cur.execute(
        """
        UPDATE productos
        SET stock_actual = stock_actual + ?, precio_venta = ?,
            pasillo = CASE WHEN ? <> '' THEN ? ELSE pasillo END,
            estante = CASE WHEN ? <> '' THEN ? ELSE estante END
        WHERE id = ?
        """,
        (cantidad, precio, _texto(pasillo), _texto(pasillo), _texto(estante), _texto(estante),
         producto_id),
    )
    _registrar_movimiento(cur, producto_id, lote_id, "COMPRA_LOTE", cantidad, costo, precio,
                          producto_id, _texto(enc.get("nombre")) or usuario, fecha,
                          f"Recepción {id_recepcion}")
  return lote_id, round(cantidad * costo, 2)


# ==========================================
# PROVEEDORES
# ==========================================
def _datos_proveedor(d):
  if not _texto(d.get("empresa")):
    raise ErrorNegocio("El nombre de la empresa proveedora es obligatorio.")
  return (_texto(d.get("empresa")), _texto(d.get("id_fiscal")), _texto(d.get("direccion")),
          _texto(d.get("contacto")), _texto(d.get("tel")), _texto(d.get("correo")),
          _texto(d.get("plazos")), _texto(d.get("tiempos")))


def crear_proveedor(d):
  vals = _datos_proveedor(d)
  with transaccion() as conn:
    cur = conn.execute(
        """
        INSERT INTO proveedores (nombre_empresa, id_fiscal, direccion, nombre_contacto, telefono,
                                 correo, plazos_pago, tiempos_entrega, activo)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
        """, vals)
    return cur.lastrowid


def actualizar_proveedor(proveedor_id, d):
  vals = _datos_proveedor(d)
  with transaccion() as conn:
    cur = conn.execute(
        """
        UPDATE proveedores SET nombre_empresa=?, id_fiscal=?, direccion=?, nombre_contacto=?,
               telefono=?, correo=?, plazos_pago=?, tiempos_entrega=? WHERE id=?
        """, vals + (proveedor_id,))
    if cur.rowcount == 0:
      raise ErrorNegocio("El proveedor no existe.")


def eliminar_proveedor(proveedor_id):
  with transaccion() as conn:
    cur = conn.cursor()
    cur.execute("SELECT (SELECT COUNT(*) FROM productos WHERE proveedor_id=?)"
                " + (SELECT COUNT(*) FROM lotes WHERE proveedor_id=?)",
                (proveedor_id, proveedor_id))
    if cur.fetchone()[0] == 0:
      cur.execute("DELETE FROM proveedores WHERE id=?", (proveedor_id,))
      return "eliminado"
    cur.execute("UPDATE proveedores SET activo=0 WHERE id=?", (proveedor_id,))
    return "desactivado"


def listar_proveedores(filtro=""):
  conn = conectar()
  sql = ("SELECT id, nombre_empresa, id_fiscal, direccion, nombre_contacto, telefono, correo,"
         " plazos_pago, tiempos_entrega FROM proveedores WHERE activo = 1")
  params = []
  if filtro:
    sql += " AND (nombre_empresa LIKE ? OR id_fiscal LIKE ? OR nombre_contacto LIKE ?)"
    params = [f"%{filtro}%"] * 3
  filas = conn.execute(sql + " ORDER BY nombre_empresa COLLATE NOCASE", params).fetchall()
  conn.close()
  return filas


# ==========================================
# CLIENTES
# ==========================================
def _datos_cliente(d):
  nombre, doc = _texto(d.get("nombre")), _texto(d.get("documento"))
  if not nombre or not doc:
    raise ErrorNegocio("Nombre y Número de Documento son obligatorios.")
  return (nombre, _texto(d.get("tipo_documento")) or "DUI", doc, _texto(d.get("nrc")),
          _texto(d.get("telefono")), _texto(d.get("direccion")))


def crear_cliente(d):
  vals = _datos_cliente(d)
  with transaccion() as conn:
    cur = conn.execute(
        """
        INSERT INTO clientes (nombre, tipo_documento, numero_documento, nrc, telefono, direccion,
                              activo)
        VALUES (?, ?, ?, ?, ?, ?, 1)
        """, vals)
    return cur.lastrowid


def actualizar_cliente(cliente_id, d):
  vals = _datos_cliente(d)
  with transaccion() as conn:
    cur = conn.execute(
        """
        UPDATE clientes SET nombre=?, tipo_documento=?, numero_documento=?, nrc=?, telefono=?,
               direccion=? WHERE id=?
        """, vals + (cliente_id,))
    if cur.rowcount == 0:
      raise ErrorNegocio("El cliente no existe.")


def eliminar_cliente(cliente_id):
  with transaccion() as conn:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM ventas WHERE cliente_id=?", (cliente_id,))
    if cur.fetchone()[0] == 0:
      cur.execute("DELETE FROM clientes WHERE id=?", (cliente_id,))
      return "eliminado"
    cur.execute("UPDATE clientes SET activo=0 WHERE id=?", (cliente_id,))
    return "desactivado"


def buscar_cliente_por_documento(doc):
  conn = conectar()
  fila = conn.execute(
      "SELECT id, nombre, numero_documento, nrc FROM clientes WHERE numero_documento = ?"
      " AND activo = 1", (_texto(doc),)).fetchone()
  conn.close()
  return fila


def buscar_clientes_mostrador(criterio):
  """Busca clientes activos por ID exacto (si es entero), documento, NRC o nombre parcial."""
  txt = _texto(criterio)
  if not txt:
    return []
  conn = conectar()
  if txt.isdigit():
    filas = conn.execute(
        """
        SELECT id, nombre, numero_documento, nrc, telefono
        FROM clientes
        WHERE activo = 1 AND (id = ? OR numero_documento LIKE ? OR nombre LIKE ? OR nrc LIKE ?)
        ORDER BY nombre COLLATE NOCASE LIMIT 30
        """,
        (int(txt), f"%{txt}%", f"%{txt}%", f"%{txt}%"),
    ).fetchall()
  else:
    filas = conn.execute(
        """
        SELECT id, nombre, numero_documento, nrc, telefono
        FROM clientes
        WHERE activo = 1 AND (nombre LIKE ? OR numero_documento LIKE ? OR nrc LIKE ?)
        ORDER BY nombre COLLATE NOCASE LIMIT 30
        """,
        (f"%{txt}%", f"%{txt}%", f"%{txt}%"),
    ).fetchall()
  conn.close()
  return filas


def listar_clientes(filtro=""):
  conn = conectar()
  sql = ("SELECT id, nombre, tipo_documento, numero_documento, nrc, telefono, direccion"
         " FROM clientes WHERE activo = 1")
  params = []
  if filtro:
    sql += " AND (nombre LIKE ? OR numero_documento LIKE ? OR nrc LIKE ?)"
    params = [f"%{filtro}%"] * 3
  filas = conn.execute(sql + " ORDER BY nombre COLLATE NOCASE", params).fetchall()
  conn.close()
  return filas


# ==========================================
# VENTAS (FIFO)
# ==========================================
def procesar_venta_fifo(cliente_id, tipo_comprobante, forma_pago, carrito_items,
                        usuario="Vendedor"):
  """Procesa una venta descontando de los lotes más antiguos primero (FIFO).

  carrito_items: lista de dicts con producto_id, cantidad y precio_unitario.
  Devuelve (venta_id, numero_factura). Si algo falla no se guarda nada.
  """
  if not carrito_items:
    raise ErrorNegocio("El carrito está vacío.")
  if tipo_comprobante not in TIPOS_COMPROBANTE:
    raise ErrorNegocio("Tipo de comprobante no válido.")
  if forma_pago not in FORMAS_PAGO:
    raise ErrorNegocio("Forma de pago no válida.")

  # Si el mismo producto viene en dos líneas, se suman.
  agrupado = {}
  for item in carrito_items:
    pid = int(item["producto_id"])
    cant = _num(item["cantidad"], "Cantidad", 0, estricto=True)
    precio = _num(item["precio_unitario"], "Precio", 0)
    if pid in agrupado:
      agrupado[pid][0] += cant
    else:
      agrupado[pid] = [cant, precio]

  fecha = ahora()
  with transaccion() as conn:
    cur = conn.cursor()

    if cliente_id:
      cur.execute("SELECT nrc FROM clientes WHERE id=? AND activo=1", (cliente_id,))
      cli = cur.fetchone()
      if not cli:
        raise ErrorNegocio("El cliente seleccionado no existe.")
      if tipo_comprobante == "CREDITO_FISCAL" and not _texto(cli[0]):
        raise ErrorNegocio("El cliente no tiene NRC; es necesario para Crédito Fiscal.")
    else:
      if tipo_comprobante == "CREDITO_FISCAL":
        raise ErrorNegocio("El Crédito Fiscal requiere un cliente registrado (con NRC).")
      if forma_pago == "CREDITO":
        raise ErrorNegocio("Una venta a crédito requiere un cliente registrado.")

    lineas = []  # (producto_id, lote_id, cantidad, precio, costo, subtotal_linea)
    bruto = 0.0
    for pid, (cant, precio) in agrupado.items():
      cur.execute("SELECT nombre, stock_actual, activo FROM productos WHERE id=?", (pid,))
      prod = cur.fetchone()
      if not prod or not prod[2]:
        raise ErrorNegocio(f"El producto con ID {pid} no existe o está desactivado.")
      nombre, stock, _ = prod
      if stock + EPS < cant:
        raise ErrorNegocio(
            f"Stock insuficiente para '{nombre}'. Disponible: {stock:g}, requerido: {cant:g}."
        )
      for lote_id, tomar, costo in _consumir_fifo(cur, pid, cant):
        sub = round(tomar * precio, 2)
        bruto += sub
        lineas.append((pid, lote_id, tomar, precio, costo, sub))

    subtotal, iva, total = calcular_totales(bruto, tipo_comprobante)

    cur.execute(
        """
        INSERT INTO ventas (numero_factura, cliente_id, tipo_comprobante, forma_pago, subtotal,
                            iva, total, estado, fecha, usuario)
        VALUES (NULL, ?, ?, ?, ?, ?, ?, 'COMPLETADA', ?, ?)
        """,
        (cliente_id, tipo_comprobante, forma_pago, subtotal, iva, total, fecha, usuario),
    )
    venta_id = cur.lastrowid
    # Correlativo basado en el id: único y sin saltos por colisión de segundos.
    prefijo = "CCF" if tipo_comprobante == "CREDITO_FISCAL" else "FAC"
    numero_factura = f"{prefijo}-{venta_id:08d}"
    cur.execute("UPDATE ventas SET numero_factura=? WHERE id=?", (numero_factura, venta_id))

    for pid, lote_id, cant, precio, costo, sub in lineas:
      cur.execute(
          """
          INSERT INTO detalle_ventas (venta_id, producto_id, lote_id, cantidad, precio_unitario,
                                      subtotal)
          VALUES (?, ?, ?, ?, ?, ?)
          """, (venta_id, pid, lote_id, cant, precio, sub))
      _registrar_movimiento(cur, pid, lote_id, "VENTA", cant, costo, precio, venta_id,
                            usuario, fecha)
    for pid, (cant, _) in agrupado.items():
      cur.execute("UPDATE productos SET stock_actual = stock_actual - ? WHERE id=?", (cant, pid))

  return venta_id, numero_factura


def anular_venta(venta_id, motivo, usuario="Administrador"):
  """Anula una venta completa y devuelve todo el stock a sus lotes de origen."""
  motivo = _texto(motivo)
  if not motivo:
    raise ErrorNegocio("Indique el motivo de la anulación.")
  fecha = ahora()
  with transaccion() as conn:
    cur = conn.cursor()
    cur.execute("SELECT estado FROM ventas WHERE id=?", (venta_id,))
    fila = cur.fetchone()
    if not fila:
      raise ErrorNegocio("La venta no existe.")
    if fila[0] != "COMPLETADA":
      raise ErrorNegocio("La venta ya está anulada.")
    cur.execute("SELECT COUNT(*) FROM devoluciones WHERE venta_id=?", (venta_id,))
    if cur.fetchone()[0] > 0:
      raise ErrorNegocio("La venta ya tiene devoluciones/garantías; no se puede anular completa.")

    cur.execute(
        "SELECT dv.producto_id, dv.lote_id, dv.cantidad, dv.precio_unitario, l.costo_unitario"
        " FROM detalle_ventas dv LEFT JOIN lotes l ON l.id = dv.lote_id WHERE dv.venta_id=?",
        (venta_id,))
    for pid, lote_id, cant, precio, costo in cur.fetchall():
      cur.execute("UPDATE lotes SET cantidad_actual = cantidad_actual + ? WHERE id=?",
                  (cant, lote_id))
      cur.execute("UPDATE productos SET stock_actual = stock_actual + ? WHERE id=?", (cant, pid))
      _registrar_movimiento(cur, pid, lote_id, "ANULACION", cant, costo, precio, venta_id,
                            usuario, fecha, motivo)
    cur.execute(
        "UPDATE ventas SET estado='ANULADA', motivo_anulacion=?, fecha_anulacion=? WHERE id=?",
        (motivo, fecha, venta_id))


def items_devolvibles(venta_id):
  """Productos de la venta con lo que todavía se puede devolver:
  (producto_id, sku, nombre, vendida, devuelta, disponible, precio_unitario)."""
  conn = conectar()
  filas = conn.execute(
      """
      SELECT dv.producto_id, COALESCE(p.sku, p.codigo_sku), p.nombre, SUM(dv.cantidad),
             SUM(dv.cantidad_devuelta), SUM(dv.cantidad - dv.cantidad_devuelta), dv.precio_unitario
      FROM detalle_ventas dv JOIN productos p ON p.id = dv.producto_id
      WHERE dv.venta_id = ?
      GROUP BY dv.producto_id, dv.precio_unitario
      """, (venta_id,)).fetchall()
  conn.close()
  return filas


def registrar_devolucion(venta_id, producto_id, cantidad, tipo, motivo, reingresa_stock,
                         usuario="Administrador"):
  """Devolución o garantía sobre una venta.
  tipo: 'DEVOLUCION' o 'GARANTIA'. Si reingresa_stock, la mercancía vuelve a su lote de
  origen (usar para producto en buen estado). Devuelve el monto a reembolsar (con IVA)."""
  if tipo not in ("DEVOLUCION", "GARANTIA"):
    raise ErrorNegocio("Tipo no válido.")
  cantidad = _num(cantidad, "Cantidad", 0, estricto=True)
  motivo = _texto(motivo)
  if not motivo:
    raise ErrorNegocio("Indique el motivo.")
  fecha = ahora()

  with transaccion() as conn:
    cur = conn.cursor()
    cur.execute("SELECT estado, total FROM ventas WHERE id=?", (venta_id,))
    venta = cur.fetchone()
    if not venta:
      raise ErrorNegocio("La venta no existe.")
    if venta[0] != "COMPLETADA":
      raise ErrorNegocio("No se puede devolver sobre una venta anulada.")
    cur.execute("SELECT SUM(subtotal) FROM detalle_ventas WHERE venta_id=?", (venta_id,))
    bruto = cur.fetchone()[0] or 0
    factor = (venta[1] / bruto) if bruto else 1.0  # incluye el IVA proporcional

    cur.execute(
        """
        SELECT id, lote_id, cantidad - cantidad_devuelta, precio_unitario FROM detalle_ventas
        WHERE venta_id=? AND producto_id=? AND cantidad - cantidad_devuelta > ?
        ORDER BY id
        """, (venta_id, producto_id, EPS))
    filas = cur.fetchall()
    disponible = sum(f[2] for f in filas)
    if cantidad > disponible + EPS:
      raise ErrorNegocio(f"Solo se pueden devolver {disponible:g} de este producto en esta venta.")

    restante, monto_total = cantidad, 0.0
    for det_id, lote_id, libre, precio in filas:
      if restante <= EPS:
        break
      tomar = min(libre, restante)
      restante -= tomar
      monto = round(tomar * precio * factor, 2)
      monto_total += monto
      cur.execute("UPDATE detalle_ventas SET cantidad_devuelta = cantidad_devuelta + ? WHERE id=?",
                  (tomar, det_id))
      cur.execute(
          """
          INSERT INTO devoluciones (venta_id, detalle_id, producto_id, lote_id, tipo, cantidad,
                                    monto, motivo, reingresa_stock, usuario, fecha)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
          """,
          (venta_id, det_id, producto_id, lote_id, tipo, tomar, monto, motivo,
           1 if reingresa_stock else 0, usuario, fecha))
      cur.execute("SELECT costo_unitario FROM lotes WHERE id=?", (lote_id,))
      costo = (cur.fetchone() or (None,))[0]
      if reingresa_stock:
        cur.execute("UPDATE lotes SET cantidad_actual = cantidad_actual + ? WHERE id=?",
                    (tomar, lote_id))
        cur.execute("UPDATE productos SET stock_actual = stock_actual + ? WHERE id=?",
                    (tomar, producto_id))
      _registrar_movimiento(cur, producto_id, lote_id, tipo, tomar, costo, precio, venta_id,
                            usuario, fecha,
                            motivo + ("" if reingresa_stock else " (no reingresa al stock)"))
  return round(monto_total, 2)


def listar_ventas(desde="", hasta="", texto="", incluir_anuladas=True):
  """(id, numero_factura, fecha, cliente, comprobante, pago, subtotal, iva, total, estado)."""
  sql = """
      SELECT v.id, v.numero_factura, v.fecha, COALESCE(c.nombre, 'Consumidor Final'),
             v.tipo_comprobante, v.forma_pago, v.subtotal, v.iva, v.total, v.estado
      FROM ventas v LEFT JOIN clientes c ON c.id = v.cliente_id WHERE 1=1
  """
  params = []
  if _fecha(desde, "Desde"):
    sql += " AND v.fecha >= ?"
    params.append(desde.strip() + " 00:00:00")
  if _fecha(hasta, "Hasta"):
    sql += " AND v.fecha <= ?"
    params.append(hasta.strip() + " 23:59:59")
  if texto:
    sql += " AND (v.numero_factura LIKE ? OR c.nombre LIKE ? OR c.numero_documento LIKE ?)"
    params += [f"%{texto}%"] * 3
  if not incluir_anuladas:
    sql += " AND v.estado = 'COMPLETADA'"
  sql += " ORDER BY v.id DESC LIMIT 500"
  conn = conectar()
  filas = conn.execute(sql, params).fetchall()
  conn.close()
  return filas


def detalle_venta(venta_id):
  """Líneas agrupadas por producto: (nombre, unidad, cantidad, precio, subtotal, devuelta)."""
  conn = conectar()
  filas = conn.execute(
      """
      SELECT p.nombre, p.unidad_medida, SUM(dv.cantidad), dv.precio_unitario, SUM(dv.subtotal),
             SUM(dv.cantidad_devuelta)
      FROM detalle_ventas dv JOIN productos p ON p.id = dv.producto_id
      WHERE dv.venta_id = ? GROUP BY dv.producto_id, dv.precio_unitario ORDER BY MIN(dv.id)
      """, (venta_id,)).fetchall()
  conn.close()
  return filas


def listar_devoluciones(limite=300):
  conn = conectar()
  filas = conn.execute(
      """
      SELECT d.id, d.fecha, d.tipo, v.numero_factura, p.nombre, d.cantidad, d.monto, d.motivo,
             CASE d.reingresa_stock WHEN 1 THEN 'Sí' ELSE 'No' END, d.usuario
      FROM devoluciones d JOIN ventas v ON v.id = d.venta_id JOIN productos p ON p.id = d.producto_id
      ORDER BY d.id DESC LIMIT ?
      """, (limite,)).fetchall()
  conn.close()
  return filas


# ==========================================
# KARDEX / ALERTAS / REPORTES
# ==========================================
TIPOS_MOVIMIENTO = ("COMPRA_INICIAL", "COMPRA_LOTE", "VENTA", "ANULACION", "DEVOLUCION",
                    "GARANTIA", "MERMA")


def listar_movimientos(tipo="TODOS", busqueda="", limite=300):
  sql = """
      SELECT m.id, m.fecha, m.tipo_movimiento, COALESCE(p.sku, p.codigo_sku) || ' - ' || p.nombre,
             m.cantidad, m.costo_unitario, m.precio_venta,
             COALESCE(l.id_recepcion, l.codigo_lote, 'N/A'),
             COALESCE(m.usuario, l.encargado_nombre, l.usuario_responsable, 'Sistema'),
             m.referencia_id
      FROM movimientos m
      JOIN productos p ON m.producto_id = p.id
      LEFT JOIN lotes l ON m.lote_id = l.id
      WHERE 1=1
  """
  params = []
  if tipo and tipo != "TODOS":
    sql += " AND m.tipo_movimiento = ?"
    params.append(tipo)
  if busqueda:
    sql += (" AND (p.sku LIKE ? OR p.codigo_sku LIKE ? OR p.nombre LIKE ? OR m.fecha LIKE ?"
            " OR l.id_recepcion LIKE ?)")
    params += [f"%{busqueda}%"] * 5
  sql += " ORDER BY m.fecha DESC, m.id DESC LIMIT ?"
  params.append(limite)
  conn = conectar()
  filas = conn.execute(sql, params).fetchall()
  conn.close()
  return filas


def alertas_stock_bajo():
  """Productos con stock <= stock mínimo (con mínimo 0 = agotados):
  (sku, nombre, stock, minimo, unidad, proveedor)."""
  conn = conectar()
  filas = conn.execute(
      """
      SELECT COALESCE(p.sku, p.codigo_sku), p.nombre, p.stock_actual, COALESCE(p.stock_minimo, 0),
             p.unidad_medida, COALESCE(pr.nombre_empresa, 'Sin proveedor')
      FROM productos p LEFT JOIN proveedores pr ON pr.id = p.proveedor_id
      WHERE p.activo = 1 AND p.stock_actual <= COALESCE(p.stock_minimo, 0)
      ORDER BY p.stock_actual, p.nombre
      """).fetchall()
  conn.close()
  return filas


def lotes_por_vencer(dias=30):
  """Lotes con existencias que vencen en <= `dias` días (o ya vencidos):
  (sku, producto, lote, caducidad, dias_restantes, cantidad)."""
  limite = (datetime.now() + timedelta(days=dias)).strftime("%Y-%m-%d")
  hoy = datetime.now().date()
  conn = conectar()
  filas = conn.execute(
      """
      SELECT COALESCE(p.sku, p.codigo_sku), p.nombre, COALESCE(l.codigo_lote, l.id_recepcion),
             l.fecha_caducidad, l.cantidad_actual
      FROM lotes l JOIN productos p ON p.id = l.producto_id
      WHERE l.cantidad_actual > 0 AND l.fecha_caducidad IS NOT NULL AND l.fecha_caducidad <> ''
            AND l.fecha_caducidad <= ?
      ORDER BY l.fecha_caducidad
      """, (limite,)).fetchall()
  conn.close()
  salida = []
  for sku, nombre, lote, cad, cant in filas:
    try:
      restan = (datetime.strptime(cad, "%Y-%m-%d").date() - hoy).days
    except ValueError:
      continue
    salida.append((sku, nombre, lote, cad, restan, cant))
  return salida


def resumen_ventas(desde, hasta):
  """Ventas por día en el rango (ventas anuladas excluidas):
  (fecha, num_ventas, subtotal, iva, total, utilidad_bruta)."""
  d, h = _fecha(desde, "Desde"), _fecha(hasta, "Hasta")
  if not d or not h:
    raise ErrorNegocio("Indique las fechas Desde y Hasta (AAAA-MM-DD).")
  conn = conectar()
  filas = conn.execute(
      """
      SELECT substr(v.fecha, 1, 10), COUNT(*), SUM(v.subtotal), SUM(v.iva), SUM(v.total),
             COALESCE((SELECT SUM((dv.precio_unitario - COALESCE(l.costo_unitario, 0))
                                  * (dv.cantidad - dv.cantidad_devuelta))
                       FROM detalle_ventas dv LEFT JOIN lotes l ON l.id = dv.lote_id
                       JOIN ventas v2 ON v2.id = dv.venta_id
                       WHERE v2.estado = 'COMPLETADA'
                         AND substr(v2.fecha, 1, 10) = substr(v.fecha, 1, 10)), 0)
      FROM ventas v
      WHERE v.estado = 'COMPLETADA' AND v.fecha >= ? AND v.fecha <= ?
      GROUP BY substr(v.fecha, 1, 10) ORDER BY 1
      """, (d + " 00:00:00", h + " 23:59:59")).fetchall()
  conn.close()
  return filas


def valor_inventario():
  """(valor_a_costo, valor_a_precio_de_venta) del stock existente."""
  conn = conectar()
  costo = conn.execute(
      "SELECT COALESCE(SUM(l.cantidad_actual * l.costo_unitario), 0) FROM lotes l"
      " JOIN productos p ON p.id = l.producto_id WHERE p.activo = 1").fetchone()[0]
  venta = conn.execute(
      "SELECT COALESCE(SUM(stock_actual * precio_venta), 0) FROM productos WHERE activo = 1"
  ).fetchone()[0]
  conn.close()
  return round(costo, 2), round(venta, 2)


def verificar_consistencia():
  """Productos cuyo stock_actual no coincide con la suma de sus lotes:
  (id, nombre, stock_producto, suma_lotes)."""
  conn = conectar()
  filas = conn.execute(
      """
      SELECT p.id, p.nombre, p.stock_actual,
             COALESCE((SELECT SUM(cantidad_actual) FROM lotes WHERE producto_id = p.id), 0) AS s
      FROM productos p WHERE ABS(p.stock_actual - s) > 0.000001
      """).fetchall()
  conn.close()
  return filas


def reparar_stock():
  """Iguala stock_actual de cada producto a la suma de sus lotes (los lotes son la
  fuente de verdad). Devuelve cuántos productos se corrigieron."""
  with transaccion() as conn:
    n = len(conn.execute(
        "SELECT p.id FROM productos p WHERE ABS(p.stock_actual - COALESCE("
        "(SELECT SUM(cantidad_actual) FROM lotes WHERE producto_id = p.id), 0)) > 0.000001"
    ).fetchall())
    conn.execute(
        "UPDATE productos SET stock_actual = COALESCE("
        "(SELECT SUM(cantidad_actual) FROM lotes WHERE producto_id = productos.id), 0)")
  return n


def exportar_csv(ruta, encabezados, filas):
  """CSV con BOM para que Excel respete los acentos."""
  with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(encabezados)
    w.writerows(filas)
  return ruta


# ==========================================
# CONFIGURACIÓN DE LA EMPRESA
# ==========================================
def obtener_config():
  conn = conectar()
  fila = conn.execute(
      "SELECT nombre_empresa, nit_nrc, telefono, direccion, logo_path FROM configuracion_empresa"
      " ORDER BY id LIMIT 1").fetchone()
  conn.close()
  return fila or ("", "", "", "", "")


def guardar_config(nombre, nit, tel, direccion, logo_path):
  with transaccion() as conn:
    cur = conn.execute(
        "UPDATE configuracion_empresa SET nombre_empresa=?, nit_nrc=?, telefono=?, direccion=?,"
        " logo_path=? WHERE id = (SELECT MIN(id) FROM configuracion_empresa)",
        (_texto(nombre), _texto(nit), _texto(tel), _texto(direccion), _texto(logo_path)))
    if cur.rowcount == 0:
      conn.execute(
          "INSERT INTO configuracion_empresa (nombre_empresa, nit_nrc, telefono, direccion,"
          " logo_path) VALUES (?, ?, ?, ?, ?)",
          (_texto(nombre), _texto(nit), _texto(tel), _texto(direccion), _texto(logo_path)))


# ==========================================
# FACTURA PDF
# ==========================================
def generar_factura_pdf(venta_id, ruta_salida=None):
  """Genera el PDF de la factura/crédito fiscal. Si no se indica ruta, lo guarda en la
  carpeta 'facturas' junto al programa. Devuelve la ruta del archivo."""
  conn = conectar()
  empresa = conn.execute(
      "SELECT nombre_empresa, nit_nrc, telefono, direccion, logo_path FROM configuracion_empresa"
      " ORDER BY id LIMIT 1").fetchone() or ("Ferretería", "", "", "", "")
  venta = conn.execute(
      """
      SELECT v.numero_factura, v.fecha, v.tipo_comprobante, v.forma_pago, v.subtotal, v.iva,
             v.total, v.estado, c.nombre, c.numero_documento, c.nrc, c.direccion, c.telefono
      FROM ventas v LEFT JOIN clientes c ON v.cliente_id = c.id WHERE v.id = ?
      """, (venta_id,)).fetchone()
  if not venta:
    conn.close()
    raise ErrorNegocio("Venta no encontrada para generar el PDF.")
  detalles = conn.execute(
      """
      SELECT p.nombre, p.unidad_medida, SUM(dv.cantidad), dv.precio_unitario, SUM(dv.subtotal)
      FROM detalle_ventas dv JOIN productos p ON dv.producto_id = p.id
      WHERE dv.venta_id = ? GROUP BY dv.producto_id, dv.precio_unitario ORDER BY MIN(dv.id)
      """, (venta_id,)).fetchall()
  conn.close()

  nombre_emp, nit_emp, tel_emp, dir_emp, logo = [x or "" for x in empresa]
  (num_fact, fecha_vta, tipo_comp, forma_pago, subtotal, iva, total, estado, cli_nombre, cli_doc,
   cli_nrc, cli_dir, cli_tel) = venta

  if ruta_salida is None:
    os.makedirs(DIR_FACTURAS, exist_ok=True)
    ruta_salida = os.path.join(DIR_FACTURAS, f"Factura_{num_fact}.pdf")

  c = canvas.Canvas(ruta_salida, pagesize=letter)
  width, height = letter
  titulo = ("COMPROBANTE DE CRÉDITO FISCAL" if tipo_comp == "CREDITO_FISCAL"
            else "FACTURA CONSUMIDOR FINAL")
  pagina = [1]

  def encabezado():
    x_texto = 50
    logo_resuelto = resolver_ruta_imagen_producto(logo) if logo else ""
    if logo_resuelto and os.path.isfile(logo_resuelto):
      try:
        c.drawImage(logo_resuelto, 50, height - 90, width=70, height=50, preserveAspectRatio=True,
                    mask="auto")
        x_texto = 130
      except Exception:
        pass  # un logo dañado no debe impedir emitir la factura
    c.setFont("Helvetica-Bold", 16)
    c.drawString(x_texto, height - 50, nombre_emp)
    c.setFont("Helvetica", 10)
    c.drawString(x_texto, height - 65, f"NIT/NRC: {nit_emp} | Tel: {tel_emp}")
    c.drawString(x_texto, height - 80, f"Dirección: {dir_emp}")
    c.setFont("Helvetica-Bold", 12)
    c.drawRightString(width - 50, height - 50, titulo)
    c.setFont("Helvetica", 10)
    c.drawRightString(width - 50, height - 65, f"N° {num_fact}")
    c.drawRightString(width - 50, height - 80, f"Fecha: {fecha_vta}")
    c.line(50, height - 95, width - 50, height - 95)

  def cabecera_tabla(y):
    c.setFont("Helvetica-Bold", 10)
    c.drawString(50, y, "Cant.")
    c.drawString(100, y, "Unidad")
    c.drawString(160, y, "Descripción del Producto")
    c.drawRightString(450, y, "Precio Unit.")
    c.drawRightString(width - 50, y, "Subtotal")
    c.line(50, y - 5, width - 50, y - 5)
    return y - 22

  def marca_anulada():
    if estado == "ANULADA":
      c.saveState()
      c.setFillColorRGB(0.85, 0.1, 0.1, alpha=0.25)
      c.setFont("Helvetica-Bold", 90)
      c.translate(width / 2, height / 2)
      c.rotate(35)
      c.drawCentredString(0, 0, "ANULADA")
      c.restoreState()

  def pie():
    c.setFont("Helvetica", 8)
    c.drawCentredString(width / 2, 30, f"Página {pagina[0]}")

  encabezado()
  c.setFont("Helvetica-Bold", 10)
  c.drawString(50, height - 115, "DATOS DEL CLIENTE:")
  c.setFont("Helvetica", 10)
  c.drawString(50, height - 130, f"Nombre: {cli_nombre or 'Consumidor Final'}")
  c.drawString(50, height - 145, f"Documento (DUI/NIT): {cli_doc or 'N/A'} | NRC: {cli_nrc or 'N/A'}")
  c.drawString(50, height - 160, f"Dirección / Tel: {cli_dir or 'N/A'} - {cli_tel or 'N/A'}")
  c.drawString(50, height - 175, f"Forma de pago: {forma_pago}")
  c.line(50, height - 188, width - 50, height - 188)

  y = cabecera_tabla(height - 208)
  c.setFont("Helvetica", 10)
  for nombre_p, unidad_m, cant, p_unit, sub_lin in detalles:
    if y < 130:  # salto de página con encabezado repetido
      marca_anulada()
      pie()
      c.showPage()
      pagina[0] += 1
      encabezado()
      y = cabecera_tabla(height - 120)
      c.setFont("Helvetica", 10)
    c.drawString(50, y, f"{cant:g}")
    c.drawString(100, y, f"{unidad_m}")
    c.drawString(160, y, f"{nombre_p[:45]}")
    c.drawRightString(450, y, f"${p_unit:.2f}")
    c.drawRightString(width - 50, y, f"${sub_lin:.2f}")
    y -= 18

  if y < 110:
    marca_anulada()
    pie()
    c.showPage()
    pagina[0] += 1
    encabezado()
    y = height - 120
  c.line(50, y, width - 50, y)
  y -= 22
  c.setFont("Helvetica", 10)
  c.drawRightString(width - 50, y, f"Subtotal: ${subtotal:.2f}")
  y -= 15
  c.drawRightString(width - 50, y, f"IVA ({IVA_TASA * 100:g}%): ${iva:.2f}")
  y -= 20
  c.setFont("Helvetica-Bold", 12)
  c.drawRightString(width - 50, y, f"TOTAL A PAGAR: ${total:.2f}")
  marca_anulada()
  pie()
  c.save()
  return ruta_salida
