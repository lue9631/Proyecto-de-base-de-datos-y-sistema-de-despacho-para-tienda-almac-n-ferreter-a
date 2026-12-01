import os
import sqlite3
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# La BD vive junto al código (se puede cambiar con la variable FERRETERIA_DB).
DB_NAME = os.environ.get("FERRETERIA_DB", os.path.join(BASE_DIR, "ferreteria.db"))
DIR_MEDIA = os.path.join(BASE_DIR, "media")
DIR_IMAGENES_PROD = os.path.join(DIR_MEDIA, "productos")


def ahora():
  """Fecha/hora LOCAL como texto. Se usa SIEMPRE en lugar de CURRENT_TIMESTAMP (UTC)
  para que todo el kardex tenga la misma zona horaria."""
  return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def conectar():
  conn = sqlite3.connect(DB_NAME, timeout=10.0)
  # SQLite NO aplica las llaves foráneas si no se activa en cada conexión.
  conn.execute("PRAGMA foreign_keys = ON;")
  return conn


def inicializar_base_datos():
  conn = conectar()
  cursor = conn.cursor()

  cursor.execute("PRAGMA journal_mode=WAL;")

  # 1. Configuración de la empresa
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS configuracion_empresa (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_empresa TEXT,
            nit_nrc TEXT,
            telefono TEXT,
            direccion TEXT,
            logo_path TEXT
        )
    """)
  cursor.execute("SELECT COUNT(*) FROM configuracion_empresa")
  if cursor.fetchone()[0] == 0:
    cursor.execute("""
            INSERT INTO configuracion_empresa (nombre_empresa, nit_nrc, telefono, direccion, logo_path)
            VALUES ('Ferretería El Tornillo', '0614-000000-000-0', '2222-2222', 'San Salvador, El Salvador', '')
        """)

  # 2. Proveedores
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS proveedores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_empresa TEXT NOT NULL,
            id_fiscal TEXT,
            direccion TEXT,
            nombre_contacto TEXT,
            telefono TEXT,
            correo TEXT,
            plazos_pago TEXT,
            tiempos_entrega TEXT,
            activo INTEGER DEFAULT 1
        )
    """)

  # 3. Clientes
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            tipo_documento TEXT,
            numero_documento TEXT UNIQUE,
            nrc TEXT,
            telefono TEXT,
            direccion TEXT,
            activo INTEGER DEFAULT 1
        )
    """)

  # 4. Productos
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT UNIQUE,
            codigo_sku TEXT,
            nombre TEXT NOT NULL,
            descripcion TEXT,
            unidad_medida TEXT NOT NULL,
            stock_actual REAL DEFAULT 0,
            stock_minimo REAL DEFAULT 0,
            precio_venta REAL NOT NULL,
            pasillo TEXT,
            estante TEXT,
            proveedor_id INTEGER,
            encargado_nombre TEXT,
            encargado_doc TEXT,
            encargado_correo TEXT,
            encargado_tel TEXT,
            activo INTEGER DEFAULT 1,
            fecha_creacion TIMESTAMP,
            FOREIGN KEY(proveedor_id) REFERENCES proveedores(id)
        )
    """)

  # 5. Lotes
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS lotes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER,
            proveedor_id INTEGER,
            id_recepcion TEXT,
            codigo_lote TEXT,
            costo_unitario REAL NOT NULL,
            precio_venta REAL,
            costo_total REAL,
            cantidad_inicial REAL NOT NULL,
            cantidad_actual REAL NOT NULL,
            fecha_fabricacion TEXT,
            fecha_caducidad TEXT,
            pasillo TEXT,
            estante TEXT,
            usuario_responsable TEXT,
            encargado_nombre TEXT,
            encargado_doc TEXT,
            encargado_correo TEXT,
            encargado_tel TEXT,
            fecha_ingreso TIMESTAMP,
            FOREIGN KEY(producto_id) REFERENCES productos(id),
            FOREIGN KEY(proveedor_id) REFERENCES proveedores(id)
        )
    """)

  # 6. Movimientos (Kardex)
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS movimientos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER,
            lote_id INTEGER,
            tipo_movimiento TEXT,
            cantidad REAL,
            costo_unitario REAL,
            precio_venta REAL,
            referencia_id INTEGER,
            usuario TEXT,
            nota TEXT,
            fecha TIMESTAMP,
            FOREIGN KEY(producto_id) REFERENCES productos(id),
            FOREIGN KEY(lote_id) REFERENCES lotes(id)
        )
    """)

  # 7. Ventas
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            numero_factura TEXT UNIQUE,
            cliente_id INTEGER,
            tipo_comprobante TEXT,
            forma_pago TEXT,
            subtotal REAL,
            iva REAL,
            total REAL,
            estado TEXT DEFAULT 'COMPLETADA',
            motivo_anulacion TEXT,
            fecha_anulacion TIMESTAMP,
            fecha TIMESTAMP,
            usuario TEXT,
            FOREIGN KEY(cliente_id) REFERENCES clientes(id)
        )
    """)

  # 8. Detalle de ventas (una fila por lote consumido: así se sabe de qué lote salió)
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS detalle_ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            venta_id INTEGER,
            producto_id INTEGER,
            lote_id INTEGER,
            cantidad REAL,
            cantidad_devuelta REAL DEFAULT 0,
            precio_unitario REAL,
            subtotal REAL,
            FOREIGN KEY(venta_id) REFERENCES ventas(id),
            FOREIGN KEY(producto_id) REFERENCES productos(id),
            FOREIGN KEY(lote_id) REFERENCES lotes(id)
        )
    """)

  # 9. Devoluciones y garantías
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS devoluciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            venta_id INTEGER,
            detalle_id INTEGER,
            producto_id INTEGER,
            lote_id INTEGER,
            tipo TEXT,
            cantidad REAL,
            monto REAL,
            motivo TEXT,
            reingresa_stock INTEGER DEFAULT 0,
            usuario TEXT,
            fecha TIMESTAMP,
            FOREIGN KEY(venta_id) REFERENCES ventas(id),
            FOREIGN KEY(detalle_id) REFERENCES detalle_ventas(id),
            FOREIGN KEY(producto_id) REFERENCES productos(id),
            FOREIGN KEY(lote_id) REFERENCES lotes(id)
        )
    """)

  # --- MIGRACIÓN SEGURA PARA BASES DE DATOS ANTERIORES ---
  migraciones = [
      ("proveedores", "id_fiscal", "TEXT"),
      ("proveedores", "direccion", "TEXT"),
      ("proveedores", "plazos_pago", "TEXT"),
      ("proveedores", "tiempos_entrega", "TEXT"),
      ("proveedores", "activo", "INTEGER DEFAULT 1"),
      ("clientes", "direccion", "TEXT"),
      ("clientes", "activo", "INTEGER DEFAULT 1"),
      ("productos", "descripcion", "TEXT"),
      ("productos", "imagen_path", "TEXT"),
      ("productos", "pasillo", "TEXT"),
      ("productos", "estante", "TEXT"),
      ("productos", "encargado_nombre", "TEXT"),
      ("productos", "encargado_doc", "TEXT"),
      ("productos", "encargado_correo", "TEXT"),
      ("productos", "encargado_tel", "TEXT"),
      ("productos", "stock_minimo", "REAL DEFAULT 0"),
      ("productos", "activo", "INTEGER DEFAULT 1"),
      ("lotes", "pasillo", "TEXT"),
      ("lotes", "estante", "TEXT"),
      ("lotes", "id_recepcion", "TEXT"),
      ("lotes", "costo_total", "REAL"),
      ("lotes", "precio_venta", "REAL"),
      ("lotes", "encargado_nombre", "TEXT"),
      ("lotes", "encargado_doc", "TEXT"),
      ("lotes", "encargado_correo", "TEXT"),
      ("lotes", "encargado_tel", "TEXT"),
      ("lotes", "fecha_fabricacion", "TEXT"),
      ("lotes", "fecha_caducidad", "TEXT"),
      ("lotes", "usuario_responsable", "TEXT"),
      ("movimientos", "precio_venta", "REAL"),
      ("movimientos", "usuario", "TEXT"),
      ("movimientos", "nota", "TEXT"),
      ("ventas", "estado", "TEXT DEFAULT 'COMPLETADA'"),
      ("ventas", "motivo_anulacion", "TEXT"),
      ("ventas", "fecha_anulacion", "TIMESTAMP"),
      ("detalle_ventas", "lote_id", "INTEGER"),
      ("detalle_ventas", "cantidad_devuelta", "REAL DEFAULT 0"),
      ("configuracion_empresa", "logo_path", "TEXT"),
  ]
  for tabla, col_nombre, col_tipo in migraciones:
    try:
      cursor.execute(f"ALTER TABLE {tabla} ADD COLUMN {col_nombre} {col_tipo};")
    except sqlite3.OperationalError:
      pass  # La columna ya existe

  # Datos antiguos: que 'activo' y 'estado' nunca queden en NULL
  cursor.execute("UPDATE productos SET activo = 1 WHERE activo IS NULL")
  cursor.execute("UPDATE proveedores SET activo = 1 WHERE activo IS NULL")
  cursor.execute("UPDATE clientes SET activo = 1 WHERE activo IS NULL")
  cursor.execute("UPDATE ventas SET estado = 'COMPLETADA' WHERE estado IS NULL")
  cursor.execute("UPDATE productos SET stock_minimo = 0 WHERE stock_minimo IS NULL")

  # Índices para que las búsquedas sigan rápidas con miles de registros
  indices = [
      "CREATE INDEX IF NOT EXISTS idx_lotes_prod ON lotes(producto_id, cantidad_actual)",
      "CREATE INDEX IF NOT EXISTS idx_mov_prod ON movimientos(producto_id)",
      "CREATE INDEX IF NOT EXISTS idx_mov_fecha ON movimientos(fecha)",
      "CREATE INDEX IF NOT EXISTS idx_det_venta ON detalle_ventas(venta_id)",
      "CREATE INDEX IF NOT EXISTS idx_ventas_fecha ON ventas(fecha)",
  ]
  for sql in indices:
    cursor.execute(sql)

  conn.commit()
  conn.close()


if __name__ == "__main__":
  inicializar_base_datos()
  print("Base de datos inicializada y migrada exitosamente.")
