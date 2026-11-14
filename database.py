import sqlite3

DB_NAME = "ferreteria.db"


def conectar():
  return sqlite3.connect(DB_NAME, timeout=10.0)


def inicializar_base_datos():
  conn = conectar()
  cursor = conn.cursor()
  
  cursor.execute("PRAGMA journal_mode=WAL;")

  # 1. Tabla Configuración Empresa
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
    cursor.execute(
        """
            INSERT INTO configuracion_empresa (nombre_empresa, nit_nrc, telefono, direccion, logo_path)
            VALUES ('Ferretería El Tornillo', '0614-000000-000-0', '2222-2222', 'San Salvador, El Salvador', '')
        """
    )

  # 2. Tabla Proveedores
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
            tiempos_entrega TEXT
        )
    """)

  # 3. Tabla Clientes
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            tipo_documento TEXT,
            numero_documento TEXT UNIQUE,
            nrc TEXT,
            telefono TEXT
        )
    """)

  # 4. Tabla Productos
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT UNIQUE,
            codigo_sku TEXT,
            nombre TEXT NOT NULL,
            descripcion TEXT,
            unidad_medida TEXT NOT NULL,
            stock_actual REAL DEFAULT 0,
            precio_venta REAL NOT NULL,
            pasillo TEXT,
            estante TEXT,
            proveedor_id INTEGER,
            encargado_nombre TEXT,
            encargado_doc TEXT,
            encargado_correo TEXT,
            encargado_tel TEXT,
            fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(proveedor_id) REFERENCES proveedores(id)
        )
    """)

  # 5. Tabla Lotes (con precios, datos del encargado y ubicación por lote)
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
            fecha_ingreso TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(producto_id) REFERENCES productos(id),
            FOREIGN KEY(proveedor_id) REFERENCES proveedores(id)
        )
    """)

  # 6. Tabla Movimientos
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
            fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(producto_id) REFERENCES productos(id),
            FOREIGN KEY(lote_id) REFERENCES lotes(id)
        )
    """)

  # 7. Tabla Ventas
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
            fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            usuario TEXT,
            FOREIGN KEY(cliente_id) REFERENCES clientes(id)
        )
    """)

  # 8. Tabla Detalle de Ventas
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS detalle_ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            venta_id INTEGER,
            producto_id INTEGER,
            cantidad REAL,
            precio_unitario REAL,
            subtotal REAL,
            FOREIGN KEY(venta_id) REFERENCES ventas(id),
            FOREIGN KEY(producto_id) REFERENCES productos(id)
        )
    """)

  # --- MIGRACIÓN SEGURA PARA NUEVAS COLUMNAS ---
  migraciones = [
      ("proveedores", "id_fiscal", "TEXT"),
      ("proveedores", "direccion", "TEXT"),
      ("proveedores", "plazos_pago", "TEXT"),
      ("proveedores", "tiempos_entrega", "TEXT"),
      ("productos", "descripcion", "TEXT"),
      ("productos", "pasillo", "TEXT"),
      ("productos", "estante", "TEXT"),
      ("productos", "encargado_nombre", "TEXT"),
      ("productos", "encargado_doc", "TEXT"),
      ("productos", "encargado_correo", "TEXT"),
      ("productos", "encargado_tel", "TEXT"),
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
      ("configuracion_empresa", "logo_path", "TEXT"),
  ]

  for tabla, col_nombre, col_tipo in migraciones:
    try:
      cursor.execute(f"ALTER TABLE {tabla} ADD COLUMN {col_nombre} {col_tipo};")
    except sqlite3.OperationalError:
      pass

  conn.commit()
  conn.close()


if __name__ == "__main__":
  inicializar_base_datos()
  print("Base de datos inicializada y migrada exitosamente.")