from datetime import datetime
import os
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from database import conectar


def registrar_compra_lote(
    producto_id, proveedor_id, codigo_lote, costo_unitario, cantidad, fecha=None
):
  """Registra la entrada de nuevo stock por lote, actualizando el stock global del producto."""
  if fecha is None:
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

  conn = conectar()
  cursor = conn.cursor()

  # 1. Insertar el lote nuevo
  cursor.execute(
      """
        INSERT INTO lotes (producto_id, proveedor_id, codigo_lote, costo_unitario, cantidad_inicial, cantidad_actual, fecha_ingreso)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """,
      (
          producto_id,
          proveedor_id,
          codigo_lote,
          costo_unitario,
          cantidad,
          cantidad,
          fecha,
      ),
  )
  lote_id = cursor.lastrowid

  # 2. Actualizar el stock actual del producto (sumando)
  cursor.execute(
      """
        UPDATE productos 
        SET stock_actual = stock_actual + ? 
        WHERE id = ?
    """,
      (cantidad, producto_id),
  )

  # 3. Registrar el movimiento de entrada
  cursor.execute(
      """
        INSERT INTO movimientos (producto_id, lote_id, tipo, cantidad, fecha, usuario)
        VALUES (?, ?, 'ENTRADA', ?, ?, 'Administrador')
    """,
      (producto_id, lote_id, cantidad, fecha),
  )

  conn.commit()
  conn.close()
  return True


def procesar_venta_fifo(
    cliente_id, tipo_comprobante, forma_pago, carrito_items, usuario="Vendedor"
):
  """Procesa una venta aplicando estrictamente la lógica FIFO sobre los lotes disponibles.

  carrito_items es una lista de diccionarios o tuplas: [(producto_id, cantidad_a_vender,
  precio_unitario), ...]
  """
  conn = conectar()
  cursor = conn.cursor()

  fecha_venta = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
  numero_factura = (
      f"FAC-{datetime.now().strftime('%Y%m%d%H%M%S')}"  # Generador correlativo simple
  )

  subtotal_general = 0.0
  detalles_procesar = []

  # 1. Validar stock y calcular FIFO por cada ítem antes de alterar la base de datos
  for item in carrito_items:
    producto_id = item["producto_id"]
    cantidad_requerida = float(item["cantidad"])
    precio_unitario = float(item["precio_unitario"])

    # Verificar stock total disponible
    cursor.execute(
        "SELECT stock_actual, nombre FROM productos WHERE id = ?",
        (producto_id,),
    )
    prod = cursor.fetchone()
    if not prod:
      conn.close()
      raise ValueError(f"El producto con ID {producto_id} no existe.")

    stock_disponible, nombre_prod = prod
    if stock_disponible < cantidad_requerida:
      conn.close()
      raise ValueError(
          f"Stock insuficiente para '{nombre_prod}'. Disponible: {stock_disponible},"
          f" Requerido: {cantidad_requerida}"
      )

    # Buscar lotes activos con stock ordenados por fecha de ingreso (FIFO)
    cursor.execute(
        """
            SELECT id, cantidad_actual FROM lotes 
            WHERE producto_id = ? AND cantidad_actual > 0 
            ORDER BY fecha_ingreso ASC
        """,
        (producto_id,),
    )
    lotes = cursor.fetchall()

    cantidad_restante_por_descontar = cantidad_requerida

    for lote in lotes:
      if cantidad_restante_por_descontar <= 0:
        break

      lote_id, stock_lote = lote

      if stock_lote >= cantidad_restante_por_descontar:
        # El lote cubre toda la cantidad que falta
        cantidad_a_sacar = cantidad_restante_por_descontar
        cantidad_restante_por_descontar = 0.0
      else:
        # El lote se consume por completo y pasamos al siguiente
        cantidad_a_sacar = stock_lote
        cantidad_restante_por_descontar -= stock_lote

      detalles_procesar.append({
          "producto_id": producto_id,
          "lote_id": lote_id,
          "cantidad": cantidad_a_sacar,
          "precio_unitario": precio_unitario,
          "subtotal": cantidad_a_sacar * precio_unitario,
      })

    subtotal_general += cantidad_requerida * precio_unitario

  # Cálculo de impuestos (Ej: 13% de IVA estándar, ajustable según región)
  iva = subtotal_general * 0.13
  total_general = subtotal_general + iva

  # 2. Insertar Encabezado de Venta
  cursor.execute(
      """
        INSERT INTO ventas (cliente_id, tipo_comprobante, numero_factura, fecha_venta, subtotal, iva, total, forma_pago, estado)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'COMPLETADA')
    """,
      (
          cliente_id,
          tipo_comprobante,
          numero_factura,
          fecha_venta,
          subtotal_general,
          iva,
          total_general,
          forma_pago,
      ),
  )
  venta_id = cursor.lastrowid

  # 3. Aplicar descuentos en lotes, actualizar stock y registrar detalle y movimientos
  for det in detalles_procesar:
    # Descontar del lote específico
    cursor.execute(
        """
            UPDATE lotes SET cantidad_actual = cantidad_actual - ? WHERE id = ?
        """,
        (det["cantidad"], det["lote_id"]),
    )

    # Registrar detalle de venta
    cursor.execute(
        """
            INSERT INTO detalle_ventas (venta_id, producto_id, lote_id, cantidad, precio_unitario, subtotal_linea)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            venta_id,
            det["producto_id"],
            det["lote_id"],
            det["cantidad"],
            det["precio_unitario"],
            det["subtotal"],
        ),
    )

    # Registrar movimiento de salida
    cursor.execute(
        """
            INSERT INTO movimientos (producto_id, lote_id, tipo, cantidad, fecha, usuario)
            VALUES (?, ?, 'SALIDA', ?, ?, ?)
        """,
        (
            det["producto_id"],
            det["lote_id"],
            det["cantidad"],
            fecha_venta,
            usuario,
        ),
    )

  # 4. Actualizar stock global del producto
  for item in carrito_items:
    cursor.execute(
        """
            UPDATE productos SET stock_actual = stock_actual - ? WHERE id = ?
        """,
        (item["cantidad"], item["producto_id"]),
    )

  conn.commit()
  conn.close()
  return venta_id, numero_factura


def generar_factura_pdf(venta_id, ruta_salida="factura.pdf"):
  """Genera un archivo PDF formal de la factura o ticket de venta utilizando ReportLab."""
  conn = conectar()
  cursor = conn.cursor()

  # Obtener datos de la empresa
  cursor.execute("SELECT nombre_empresa, nit_nrc, telefono, direccion FROM configuracion_empresa LIMIT 1")
  empresa = cursor.fetchone()
  nombre_empresa, nit_empresa, tel_empresa, dir_empresa = empresa if empresa else ("Ferretería", "", "", "")

  # Obtener datos de la venta y cliente
  cursor.execute(
      """
        SELECT v.numero_factura, v.fecha_venta, v.tipo_comprobante, v.forma_pago, v.subtotal, v.iva, v.total,
               c.nombre, c.numero_documento, c.nrc, c.direccion, c.telefono
        FROM ventas v
        LEFT JOIN clientes c ON v.cliente_id = c.id
        WHERE v.id = ?
    """,
      (venta_id,),
  )
  venta = cursor.fetchone()
  if not venta:
    conn.close()
    raise ValueError("Venta no encontrada para generar PDF.")

  (
      num_fact,
      fecha_vta,
      tipo_comp,
      forma_pago,
      subtotal,
      iva,
      total,
      cli_nombre,
      cli_doc,
      cli_nrc,
      cli_dir,
      cli_tel,
  ) = venta

  # Obtener detalle de productos vendidos
  cursor.execute(
      """
        SELECT p.nombre, p.unidad_medida, dv.cantidad, dv.precio_unitario, dv.subtotal_linea
        FROM detalle_ventas dv
        JOIN productos p ON dv.producto_id = p.id
        WHERE dv.venta_id = ?
    """,
      (venta_id,),
  )
  detalles = cursor.fetchall()
  conn.close()

  # Construcción del PDF
  c = canvas.Canvas(ruta_salida, pagesize=letter)
  width, height = letter

  # Encabezado Empresa
  c.setFont("Helvetica-Bold", 16)
  c.drawString(50, height - 50, nombre_empresa)
  c.setFont("Helvetica", 10)
  c.drawString(50, height - 65, f"NIT/NRC: {nit_empresa} | Tel: {tel_empresa}")
  c.drawString(50, height - 80, f"Dirección: {dir_empresa}")

  # Datos Factura
  c.setFont("Helvetica-Bold", 12)
  c.drawRightString(width - 50, height - 50, f"COMPROBANTE: {tipo_comp}")
  c.setFont("Helvetica", 10)
  c.drawRightString(width - 50, height - 65, f"N° Factura: {num_fact}")
  c.drawRightString(width - 50, height - 80, f"Fecha: {fecha_vta}")

  c.line(50, height - 95, width - 50, height - 95)

  # Datos Cliente
  c.setFont("Helvetica-Bold", 10)
  c.drawString(50, height - 115, "DATOS DEL CLIENTE:")
  c.setFont("Helvetica", 10)
  c.drawString(50, height - 130, f"Nombre: {cli_nombre or 'Consumidor Final'}")
  c.drawString(50, height - 145, f"Documento (DUI/NIT): {cli_doc or 'N/A'} | NRC: {cli_nrc or 'N/A'}")
  c.drawString(50, height - 160, f"Dirección / Tel: {cli_dir or 'N/A'} - {cli_tel or 'N/A'}")

  c.line(50, height - 175, width - 50, height - 175)

  # Tabla de Productos (Encabezados)
  y = height - 200
  c.setFont("Helvetica-Bold", 10)
  c.drawString(50, y, "Cant.")
  c.drawString(100, y, "Unidad")
  c.drawString(160, y, "Descripción del Producto")
  c.drawString(380, y, "Precio Unit.")
  c.drawString(480, y, "Subtotal")

  y -= 15
  c.line(50, y, width - 50, y)
  y -= 20

  # Detalle de ítems
  c.setFont("Helvetica", 10)
  for item in detalles:
    nombre_p, unidad_m, cant, p_unit, sub_lin = item
    c.drawString(50, y, f"{cant}")
    c.drawString(100, y, f"{unidad_m}")
    c.drawString(160, y, f"{nombre_p[:35]}")
    c.drawString(380, y, f"${p_unit:.2f}")
    c.drawString(480, y, f"${sub_lin:.2f}")
    y -= 18

    if y < 150:  # Salto de página si es muy largo
      c.showPage()
      y = height - 50

  c.line(50, y, width - 50, y)
  y -= 25

  # Totales
  c.setFont("Helvetica", 10)
  c.drawRightString(width - 50, y, f"Subtotal: ${subtotal:.2f}")
  y -= 15
  c.drawRightString(width - 50, y, f"IVA (13%): ${iva:.2f}")
  y -= 18
  c.setFont("Helvetica-Bold", 12)
  c.drawRightString(width - 50, y, f"TOTAL A PAGAR: ${total:.2f}")

  c.save()
  return ruta_salida