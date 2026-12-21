import math
from io import BytesIO
from datetime import datetime
from fpdf import FPDF
from motor import calcular_producto

def es_hoja(nombre):
    return any(p in nombre.lower() for p in ["hoja", "papel", "fotográfico", "fotografico", "opalina", "autoadhesivo", "vinilo", "ilustración", "ilustracion", "kraft", "a4", "a3"])

def totalizar_pedido(datos, items, envio_nom, hoja_entera):
    cfg = datos.get("config", {})
    nafta = cfg.get("precio_nafta", 1200.0)
    tarifas = {
        "Retira en local": 0.0,
        "Menos de 5 cuadras": nafta * cfg.get("litros_cerca", 0.5),
        "Entre 1 km y 5 km": nafta * cfg.get("litros_medio", 1.2),
        "Zona Centro": nafta * cfg.get("litros_centro", 2.0),
    }
    env = tarifas.get(envio_nom, 0.0)
    insumos_map = {i["nombre"]: (i["precio"] / i["unidades"]) for i in datos.get("insumos", []) if i.get("unidades", 0) > 0}
    imps_map = {i["nombre"]: i for i in datos.get("impresoras", [])}

    sub = 0.0
    for prod, cant in items:
        if hoja_entera:
            base = 0.0
            for r in prod.get("receta", []):
                c_tot = math.ceil(r["cantidad"] * cant) if (0 < r["cantidad"] < 1 and es_hoja(r["insumo"])) else (r["cantidad"] * cant)
                base += insumos_map.get(r["insumo"], 0.0) * c_tot
            c_inf = base * (1 + prod.get("inflacion", 0.0) / 100.0)
            imp = imps_map.get(prod.get("impresora"))
            c_imp = c_inf * (imp["porcentaje"] / 100.0) if imp else 0.0
            if prod.get("modo_precio") == "fijo" and prod.get("precio_fijo", 0) > 0:
                sub += prod["precio_fijo"] * cant
            else:
                sub += (c_inf + c_imp) + (c_inf * (prod.get("ganancia", 0.0) / 100.0))
        else:
            sub += calcular_producto(prod, datos)[4] * cant

    cant_tot = sum(c for _, c in items)
    desc = cfg.get("desc_m2", 20.0) if cant_tot >= cfg.get("cant_m2", 100) else (cfg.get("desc_m1", 10.0) if cant_tot >= cfg.get("cant_m1", 50) else 0.0)
    norm = round(sub + env, 0)
    may = round((sub * (1 - desc / 100.0)) + env, 0)
    return norm, may, desc, env

def generar_texto_presupuesto(datos, items, envio_nom, hoja_entera, nota="", sena=0.0, fecha_entrega=""):
    norm, may, desc, env = totalizar_pedido(datos, items, envio_nom, hoja_entera)
    cobrar = may if desc > 0 else norm
    lineas = ["*PRESUPUESTO - PAPELERÍA CREATIVA N Y P*", f"Fecha: {datetime.now().strftime('%d/%m/%Y')}", "-" * 32]
    for p, c in items:
        pu = calcular_producto(p, datos)[4]
        lineas.append(f"• {c:g}x {p['nombre']} (${pu:,.0f} c/u)")
    if nota:
        lineas.append(f"Detalle: {nota}")
    if fecha_entrega:
        lineas.append(f"Fecha de entrega estimada: {fecha_entrega}")
    lineas.append("-" * 32)
    if desc > 0:
        lineas.append(f"Descuento mayorista ({desc:g}%): APLICADO")
    lineas.append(f"Envío ({envio_nom}): ${env:,.0f}")
    lineas.append(f"*TOTAL FINAL: ${cobrar:,.0f}*")
    if sena > 0:
        lineas.append(f"Seña abonada: ${sena:,.0f}")
        lineas.append(f"*Saldo pendiente al retirar: ${max(0.0, cobrar - sena):,.0f}*")
    lineas.append("\n¡Muchas gracias por tu consulta!")
    return "\n".join(lineas)

def limpiar_pdf(txt):
    return str(txt).encode("latin-1", "replace").decode("latin-1")

def crear_pdf_bytes(datos, tipo="catalogo", venta=None):
    pdf = FPDF()
    pdf.add_page()
    try:
        pdf.image("logo.png", x=10, y=8, w=22)
    except Exception:
        pass
    pdf.set_font("Arial", "B", 15)
    pdf.cell(28)
    titulos = {
        "catalogo": "CATÁLOGO DE PRODUCTOS",
        "stock": "INVENTARIO DE INSUMOS",
        "recibo": "COMPROBANTE DE PEDIDO",
        "compras": "LISTA DE COMPRAS (STOCK BAJO)"
    }
    pdf.cell(0, 10, limpiar_pdf(f"PAPELERÍA CREATIVA N Y P - {titulos.get(tipo, '')}"), ln=True)
    pdf.set_font("Arial", "", 10)
    pdf.cell(28)
    pdf.cell(0, 6, limpiar_pdf(f"Emitido: {datetime.now().strftime('%d/%m/%Y %H:%M')}"), ln=True)
    pdf.ln(10)

    if tipo == "catalogo":
        pdf.set_font("Arial", "B", 10)
        pdf.cell(135, 8, "Producto", 1)
        pdf.cell(45, 8, "Precio Unitario", 1, ln=True, align="R")
        pdf.set_font("Arial", "", 10)
        for p in datos.get("productos", []):
            pdf.cell(135, 7, limpiar_pdf(p["nombre"]), 1)
            pdf.cell(45, 7, f"${calcular_producto(p, datos)[4]:,.0f}", 1, ln=True, align="R")

    elif tipo == "stock":
        pdf.set_font("Arial", "B", 10)
        pdf.cell(105, 8, "Insumo", 1)
        pdf.cell(40, 8, "Stock Actual", 1, align="R")
        pdf.cell(45, 8, "Costo Unit.", 1, ln=True, align="R")
        pdf.set_font("Arial", "", 10)
        for i in datos.get("insumos", []):
            cu = i["precio"] / i["unidades"] if i.get("unidades", 0) > 0 else 0
            pdf.cell(105, 7, limpiar_pdf(i["nombre"]), 1)
            pdf.cell(40, 7, f"{i.get('stock', i['unidades']):.1f} u.", 1, align="R")
            pdf.cell(45, 7, f"${cu:,.2f}", 1, ln=True, align="R")

    elif tipo == "compras":
        pdf.set_font("Arial", "B", 10)
        pdf.cell(85, 8, "Insumo Faltante", 1)
        pdf.cell(35, 8, "Stock / Mín.", 1, align="C")
        pdf.cell(35, 8, "Paquete", 1, align="C")
        pdf.cell(35, 8, "Costo Paq.", 1, ln=True, align="R")
        pdf.set_font("Arial", "", 9)
        total_est = 0.0
        criticos = [i for i in datos.get("insumos", []) if i.get("stock", i.get("unidades", 0)) <= i.get("minimo", 0)]
        for i in criticos:
            stk = i.get("stock", i.get("unidades", 0))
            total_est += float(i.get("precio", 0.0))
            pdf.cell(85, 7, limpiar_pdf(i["nombre"]), 1)
            pdf.cell(35, 7, f"{stk:g} / {i.get('minimo', 0):g} u.", 1, align="C")
            pdf.cell(35, 7, f"{i.get('unidades', 0):g} u.", 1, align="C")
            pdf.cell(35, 7, f"${i.get('precio', 0):,.0f}", 1, ln=True, align="R")
        pdf.ln(4)
        pdf.set_font("Arial", "B", 11)
        pdf.cell(0, 8, limpiar_pdf(f"Estimado reponiendo 1 paquete de cada faltante: ${total_est:,.0f}"), ln=True, align="R")

    elif tipo == "recibo" and venta:
        pdf.set_font("Arial", "", 11)
        pdf.cell(0, 7, limpiar_pdf(f"Cliente: {venta.get('cliente', 'Consumidor Final')}"), ln=True)
        pdf.cell(0, 7, limpiar_pdf(f"Fecha de Pedido: {venta.get('fecha', '')}"), ln=True)
        if venta.get("fecha_entrega"):
            pdf.cell(0, 7, limpiar_pdf(f"Fecha de Entrega: {venta.get('fecha_entrega')}"), ln=True)
        pdf.cell(0, 7, limpiar_pdf(f"Detalle: {venta.get('producto', '')}"), ln=True)
        pdf.cell(0, 7, limpiar_pdf(f"Envío: {venta.get('envio', 'Retira en local')}"), ln=True)
        pdf.ln(4)
        tot = venta.get("total", 0.0)
        pag = venta.get("pagado", tot)
        pdf.set_font("Arial", "B", 12)
        pdf.cell(0, 8, f"TOTAL: ${tot:,.0f}   |   ABONADO: ${pag:,.0f}   |   SALDO: ${max(0.0, tot - pag):,.0f}", ln=True)

    return bytes(pdf.output(dest="S"))

def crear_pdf_ventas_lista(ventas_lista, titulo_filtro="Todas"):
    pdf = FPDF()
    pdf.add_page()
    try:
        pdf.image("logo.png", x=10, y=8, w=20)
    except Exception:
        pass
    pdf.set_font("Arial", "B", 14)
    pdf.cell(25)
    pdf.cell(0, 9, limpiar_pdf(f"PAPELERÍA CREATIVA N Y P - LISTADO DE VENTAS ({titulo_filtro})"), ln=True)
    pdf.set_font("Arial", "", 9)
    pdf.cell(25)
    pdf.cell(0, 5, limpiar_pdf(f"Emitido: {datetime.now().strftime('%d/%m/%Y %H:%M')} | Cantidad de pedidos: {len(ventas_lista)}"), ln=True)
    pdf.ln(8)

    pdf.set_font("Arial", "B", 9)
    pdf.cell(26, 7, "Fecha", 1)
    pdf.cell(38, 7, "Cliente", 1)
    pdf.cell(66, 7, "Detalle", 1)
    pdf.cell(22, 7, "Estado", 1, align="C")
    pdf.cell(38, 7, "Total / Saldo", 1, ln=True, align="R")

    pdf.set_font("Arial", "", 8)
    suma_tot, suma_pag = 0.0, 0.0
    for v in ventas_lista:
        tot = float(v.get("total", 0.0))
        pag = float(v.get("pagado", tot))
        sal = max(0.0, tot - pag)
        suma_tot += tot
        suma_pag += pag
        fec_corta = str(v.get("fecha", ""))[:10]
        cli_c = str(v.get("cliente", ""))[:20]
        prod_c = str(v.get("producto", ""))[:36]
        est_c = str(v.get("estado", "Entregado"))[:12]
        monto_txt = f"${tot:,.0f}" if sal <= 0 else f"${tot:,.0f} (S:${sal:,.0f})"

        pdf.cell(26, 6, limpiar_pdf(fec_corta), 1)
        pdf.cell(38, 6, limpiar_pdf(cli_c), 1)
        pdf.cell(66, 6, limpiar_pdf(prod_c), 1)
        pdf.cell(22, 6, limpiar_pdf(est_c), 1, align="C")
        pdf.cell(38, 6, limpiar_pdf(monto_txt), 1, ln=True, align="R")

    pdf.ln(4)
    pdf.set_font("Arial", "B", 10)
    pdf.cell(0, 7, limpiar_pdf(f"TOTAL FACTURADO: ${suma_tot:,.0f}   |   COBRADO: ${suma_pag:,.0f}   |   SALDO PENDIENTE: ${max(0.0, suma_tot - suma_pag):,.0f}"), ln=True, align="R")
    return bytes(pdf.output(dest="S"))
