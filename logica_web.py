import math, os
from datetime import datetime
from fpdf import FPDF
from motor import calcular_producto, calcular_envio

# ==================== CÁLCULOS DE HOJAS Y PRESUPUESTOS ====================
def es_hoja(nombre_insumo):
    # Detecta si un insumo corresponde a papel/hoja para cobrar hoja entera cuando corresponda
    nom = nombre_insumo.lower()
    return any(p in nom for p in ("hoja", "papel", "cartulina", "fotograf", "opalina", "sticker", "ilustracion", "ilustración", "vinilo"))

def subtotal_item(pr, cant, hoja_entera, datos):
    # Calcula el subtotal de un ítem sumando el sobrante de hoja si está marcada la opción
    _, _, _, _, final = calcular_producto(pr, datos)
    sub = final * cant
    if hoja_entera:
        for r in pr.get("receta", []):
            if 0 < r["cantidad"] < 1 and es_hoja(r["insumo"]):
                hojas_nec = math.ceil(r["cantidad"] * cant)
                sobrante = hojas_nec - (r["cantidad"] * cant)
                ins_obj = next((i for i in datos["insumos"] if i["nombre"] == r["insumo"]), None)
                if ins_obj and ins_obj.get("unidades", 0) > 0 and sobrante > 0:
                    sub += sobrante * (ins_obj["precio"] / ins_obj["unidades"])
    return round(sub, 0)

def totalizar_pedido(datos, items, envio_nom, hoja_entera):
    # Suma todos los ítems del pedido, aplica descuentos mayoristas por cantidad y suma el envío
    cfg = datos["config"]
    env = calcular_envio(envio_nom, datos)
    tot_norm, cant_total = 0.0, 0.0
    for pr, cant in items:
        tot_norm += subtotal_item(pr, cant, hoja_entera, datos)
        cant_total += cant
    desc = cfg["desc_m2"] if cant_total >= cfg["cant_m2"] else (cfg["desc_m1"] if cant_total >= cfg["cant_m1"] else 0.0)
    tot_desc = tot_norm * (1.0 - desc / 100.0)
    return round(tot_norm + env, 0), round(tot_desc + env, 0), desc, env

def generar_texto_presupuesto(datos, items, envio_nom, hoja_entera, nota="", sena=0.0, fecha_ent=""):
    # Arma el mensaje listo para copiar y enviar por WhatsApp al cliente
    norm, may, desc, env = totalizar_pedido(datos, items, envio_nom, hoja_entera)
    cobrar = may if desc > 0 else norm
    lineas = ["✨ *PRESUPUESTO - PAPELERÍA CREATIVA N y P* ✨"]
    if fecha_ent:
        lineas.append(f"📅 *Fecha de Entrega:* {fecha_ent}")
    if nota:
        lineas.append(f"🎨 *Detalles / Temática:* {nota}")
    for pr, cant in items:
        sub = subtotal_item(pr, cant, hoja_entera, datos)
        lineas.append(f"• {cant:g}x *{pr['nombre']}* (${sub:,.0f})")
    if env > 0: lineas.append(f"• Envío ({envio_nom}): *${env:,.0f}*")
    if desc > 0: lineas.append(f"• Descuento mayorista ({desc:g}%): *APLICADO*")
    lineas.append(f"\n💰 *TOTAL FINAL: ${cobrar:,.0f}*")
    if 0 < sena < cobrar:
        lineas.append(f"✅ Seña para confirmar (adelanto): *${sena:,.0f}*")
        lineas.append(f"⏳ Saldo al retirar/entregar: *${cobrar - sena:,.0f}*")
    return "\n".join(lineas)

# ==================== GENERADORES DE PDF ====================
def _txt_seguro(texto):
    # Limpia tildes y caracteres especiales para evitar errores en FPDF
    reemplazos = {"á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u", "Á": "A", "É": "E", "Í": "I", "Ó": "O", "Ú": "U", "ñ": "n", "Ñ": "N"}
    t = str(texto)
    for k, v in reemplazos.items():
        t = t.replace(k, v)
    return t.encode("latin-1", "ignore").decode("latin-1")

def crear_pdf_bytes(datos, tipo, venta=None):
    # Genera PDFs individuales: catálogo, stock actual, lista de compras o recibo de venta
    pdf = FPDF()
    pdf.add_page()
    if os.path.exists("logo.png"):
        pdf.image("logo.png", x=14, y=10, w=22)
        pdf.set_xy(40, 12)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 8, _txt_seguro(f"PAPELERIA CREATIVA N y P - {tipo.upper()}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(40 if os.path.exists("logo.png") else 10)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, f"Fecha: {datetime.now().strftime('%d/%m/%Y %H:%M')}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(8)

    if tipo == "catalogo":
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(130, 9, "Producto", border=1)
        pdf.cell(60, 9, "Precio Venta c/u", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        for pr in datos.get("productos", []):
            _, _, _, _, final = calcular_producto(pr, datos)
            pdf.cell(130, 8, _txt_seguro(pr["nombre"]), border=1)
            pdf.cell(60, 8, f"${final:,.0f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    elif tipo == "stock":
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(90, 9, "Material", border=1)
        pdf.cell(35, 9, "Precio Paq.", border=1, align="R")
        pdf.cell(35, 9, "Costo x U.", border=1, align="R")
        pdf.cell(30, 9, "Stock", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9.5)
        for it in datos.get("insumos", []):
            cu = it["precio"] / it["unidades"] if it.get("unidades", 0) > 0 else 0
            pdf.cell(90, 8, _txt_seguro(it["nombre"]), border=1)
            pdf.cell(35, 8, f"${it['precio']:,.0f}", border=1, align="R")
            pdf.cell(35, 8, f"${cu:,.2f}", border=1, align="R")
            pdf.cell(30, 8, f"{it.get('stock', it['unidades']):.1f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    elif tipo == "compras":
        # Lista exclusiva de insumos cuyo stock es igual o menor al mínimo definido
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(75, 9, "Insumo a Reponer", border=1)
        pdf.cell(28, 9, "Stock Act.", border=1, align="R")
        pdf.cell(28, 9, "Minimo", border=1, align="R")
        pdf.cell(59, 9, "Proveedor / Link", border=1, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)
        for it in datos.get("insumos", []):
            stk = float(it.get("stock", it.get("unidades", 0)))
            min_s = float(it.get("minimo", 0))
            if stk <= min_s:
                pdf.cell(75, 8, _txt_seguro(it["nombre"])[:38], border=1)
                pdf.cell(28, 8, f"{stk:.1f}", border=1, align="R")
                pdf.cell(28, 8, f"{min_s:.1f}", border=1, align="R")
                pdf.cell(59, 8, _txt_seguro(it.get("link", "-"))[:30], border=1, new_x="LMARGIN", new_y="NEXT")

    elif tipo == "recibo" and venta:
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 8, _txt_seguro(f"Cliente: {venta.get('cliente', 'Consumidor Final')}"), border=1, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 10)
        info_ent = f" | Fecha Entrega: {venta['fecha_entrega']}" if venta.get("fecha_entrega") else ""
        pdf.cell(0, 8, _txt_seguro(f"Pedido: {venta.get('producto', '')} | Envio: {venta.get('envio', '')}{info_ent}"), border=1, new_x="LMARGIN", new_y="NEXT")
        tot, pag = venta.get("total", 0.0), venta.get("pagado", 0.0)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 9, f"Total: ${tot:,.0f}  |  Abonado: ${pag:,.0f}  |  Saldo: ${max(0.0, tot - pag):,.0f}", border=1, new_x="LMARGIN", new_y="NEXT")

    return bytes(pdf.output())

def crear_pdf_ventas_lista(ventas_lista, titulo_filtro="Todas"):
    # Genera un reporte en PDF con todo el listado filtrado de ventas y sus totales
    pdf = FPDF()
    pdf.add_page()
    if os.path.exists("logo.png"):
        pdf.image("logo.png", x=14, y=10, w=20)
        pdf.set_xy(38, 12)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 7, _txt_seguro(f"PAPELERIA CREATIVA N y P - VENTAS ({titulo_filtro})"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_x(38 if os.path.exists("logo.png") else 10)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, f"Emitido: {datetime.now().strftime('%d/%m/%Y %H:%M')} | Cantidad: {len(ventas_lista)} pedidos", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(7)

    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(24, 8, "Fecha", border=1)
    pdf.cell(42, 8, "Cliente", border=1)
    pdf.cell(68, 8, "Producto", border=1)
    pdf.cell(28, 8, "Total", border=1, align="R")
    pdf.cell(28, 8, "Abonado", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "", 8.5)
    suma_tot, suma_pag = 0.0, 0.0
    for v in ventas_lista:
        tot = float(v.get("total", 0.0))
        pag = float(v.get("pagado", tot))
        suma_tot += tot
        suma_pag += pag
        fec = str(v.get("fecha", ""))[:10]
        cli = _txt_seguro(str(v.get("cliente", ""))[:22])
        prd = _txt_seguro(str(v.get("producto", ""))[:36])
        pdf.cell(24, 7, fec, border=1)
        pdf.cell(42, 7, cli, border=1)
        pdf.cell(68, 7, prd, border=1)
        pdf.cell(28, 7, f"${tot:,.0f}", border=1, align="R")
        pdf.cell(28, 7, f"${pag:,.0f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(3)
    pdf.set_font("Helvetica", "B", 10)
    pdf.cell(134, 8, "TOTALES DEL LISTADO", border=1)
    pdf.cell(28, 8, f"${suma_tot:,.0f}", border=1, align="R")
    pdf.cell(28, 8, f"${suma_pag:,.0f}", border=1, align="R", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
