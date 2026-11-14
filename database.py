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
            direccion TEXT
        )
    """)

  cursor.execute("SELECT COUNT(*) FROM configuracion_empresa")
  if cursor.fetchone()[0] == 0:
    cursor.execute(
        """
            INSERT INTO configuracion_empresa (nombre_empresa, nit_nrc, telefono, direccion)
            VALUES ('Ferretería El Tornillo', '0614-000000-000-0', '2222-2222', 'San Salvador, El Salvador')
        """
    )

  # 2. Tabla Proveedores
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS proveedores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre_empresa TEXT NOT NULL,
            nombre_contacto TEXT,
            telefono TEXT,
            correo TEXT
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

  # 4. Tabla Productos (con fecha_creacion automática)
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sku TEXT UNIQUE,
            codigo_sku TEXT,
            nombre TEXT NOT NULL,
            unidad_medida TEXT NOT NULL,
            stock_actual REAL DEFAULT 0,
            precio_venta REAL NOT NULL,
            ubicacion TEXT,
            proveedor_id INTEGER,
            fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(proveedor_id) REFERENCES proveedores(id)
        )
    """)

  # 5. Tabla Lotes
  cursor.execute("""
        CREATE TABLE IF NOT EXISTS lotes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER,
            proveedor_id INTEGER,
            codigo_lote TEXT,
            costo_unitario REAL NOT NULL,
            cantidad_inicial REAL NOT NULL,
            cantidad_actual REAL NOT NULL,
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

  # --- MIGRACIÓN SEGURA PARA COLUMNAS FALTANTES ---
  columnas_a_verificar = [
      ("sku", "TEXT"),
      ("codigo_sku", "TEXT"),
      ("ubicacion", "TEXT"),
      ("stock_actual", "REAL DEFAULT 0"),
      ("precio_venta", "REAL"),
      ("unidad_medida", "TEXT"),
      ("proveedor_id", "INTEGER"),
      ("fecha_creacion", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP"),
  ]

  for col_nombre, col_tipo in columnas_a_verificar:
    try:
      cursor.execute(
          f"ALTER TABLE productos ADD COLUMN {col_nombre} {col_tipo};"
      )
    except sqlite3.OperationalError:
      pass

  conn.commit()
  conn.close()


if __name__ == "__main__":
  inicializar_base_datos()
  print("Base de datos inicializada y migrada exitosamente en modo WAL.")