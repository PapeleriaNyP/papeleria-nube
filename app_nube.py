import math, json, urllib.parse
import streamlit as st
from datetime import datetime, date
from motor import calcular_producto, filtrar_ventas
from logica_web import es_hoja, totalizar_pedido, generar_texto_presupuesto, crear_pdf_bytes, crear_pdf_ventas_lista
from nube_supabase import obtener_cliente, iniciar_sesion_web, registrar_usuario_web, cargar_datos_usuario, guardar_datos_usuario

# ==================== CONFIGURACIÓN GENERAL Y GUARDADO EN NUBE ====================
st.set_page_config(page_title="Papelería Creativa N y P", page_icon="logo.png", layout="wide")
st.markdown('<link rel="manifest" href="/app/static/manifest.json">', unsafe_allow_html=True)

def guardar_todo():
    nuevo_tok, nuevo_rtok = guardar_datos_usuario(
        st.session_state.user_id,
        st.session_state.user_email,
        st.session_state.user_token,
        st.session_state.get("refresh_token"),
        st.session_state.datos
    )
    st.session_state.user_token = nuevo_tok
    st.session_state.refresh_token = nuevo_rtok
    if "ses" in st.query_params and nuevo_rtok:
        st.query_params["ses"] = nuevo_rtok

# RESTAURACIÓN AUTOMÁTICA SI HAY SESIÓN GUARDADA EN LA URL
if "user_id" not in st.session_state and "ses" in st.query_params:
    try:
        cli_r = obtener_cliente()
        res_r = cli_r.auth.refresh_session(st.query_params["ses"])
        if res_r and res_r.user and res_r.session:
            st.session_state.user_id = res_r.user.id
            st.session_state.user_email = res_r.user.email
            st.session_state.user_token = res_r.session.access_token
            st.session_state.refresh_token = res_r.session.refresh_token
            st.query_params["ses"] = res_r.session.refresh_token
            st.session_state.datos = cargar_datos_usuario(res_r.user.id, res_r.user.email, res_r.session.access_token)
    except Exception:
        st.query_params.clear()

# ==================== PANTALLA DE INICIO DE SESIÓN ====================
if "user_id" not in st.session_state:
    col_v1, col_centro, col_v2 = st.columns([1, 1.4, 1])
    with col_centro:
        st.markdown("<br>", unsafe_allow_html=True)
        try:
            st.image("logo.png", width=110)
        except Exception:
            pass
        st.title("✨ Papelería Creativa N y P")
        st.caption("Inicia sesión con tu cuenta para acceder a tus precios, stock y balance desde cualquier dispositivo.")

        tab_login, tab_reg = st.tabs(["🔑 Iniciar Sesión", "🆕 Crear Cuenta Nueva"])
        with tab_login:
            with st.form("form_login"):
                mail_in = st.text_input("Correo electrónico")
                pass_in = st.text_input("Contraseña", type="password")
                recordar = st.checkbox("Mantener sesión iniciada en este navegador", value=True)
                if st.form_submit_button("Entrar a mi Imprenta", type="primary", use_container_width=True):
                    try:
                        user, token, rtoken = iniciar_sesion_web(mail_in.strip(), pass_in)
                        st.session_state.user_id = user.id
                        st.session_state.user_email = user.email
                        st.session_state.user_token = token
                        st.session_state.refresh_token = rtoken
                        if recordar and rtoken:
                            st.query_params["ses"] = rtoken
                        st.session_state.datos = cargar_datos_usuario(user.id, user.email, token)
                        st.rerun()
                    except Exception:
                        st.error("Correo o contraseña incorrectos. Revisa tus datos.")

        with tab_reg:
            with st.form("form_registro"):
                mail_reg = st.text_input("Tu correo electrónico")
                pass_reg = st.text_input("Crea una contraseña (mínimo 6 caracteres)", type="password")
                if st.form_submit_button("Registrarme y Entrar", type="primary", use_container_width=True):
                    try:
                        user, token, rtoken = registrar_usuario_web(mail_reg.strip(), pass_reg)
                        if token:
                            st.session_state.user_id = user.id
                            st.session_state.user_email = user.email
                            st.session_state.user_token = token
                            st.session_state.refresh_token = rtoken
                            if rtoken:
                                st.query_params["ses"] = rtoken
                            st.session_state.datos = cargar_datos_usuario(user.id, user.email, token)
                            st.rerun()
                        else:
                            st.success("Cuenta creada. Ahora entra en la pestaña 'Iniciar Sesión'.")
                    except Exception as e:
                        st.error(f"No se pudo crear la cuenta: {e}")
    st.stop()


# ==================== APLICACIÓN PRINCIPAL Y BARRA LATERAL ====================
if "carrito" not in st.session_state:
    st.session_state.carrito = []
if "receta_temp" not in st.session_state:
    st.session_state.receta_temp = []

datos = st.session_state.datos

with st.sidebar:
    try:
        st.image("logo.png", width=85)
    except Exception:
        pass
    st.title("Papelería N y P")
    st.success(f"👤 {st.session_state.user_email}")

    st.download_button("📄 PDF Catálogo", data=crear_pdf_bytes(datos, "catalogo"), file_name="Catalogo_NyP.pdf", mime="application/pdf", use_container_width=True)
    st.download_button("📦 PDF Stock", data=crear_pdf_bytes(datos, "stock"), file_name="Stock_NyP.pdf", mime="application/pdf", use_container_width=True)
    st.download_button("💾 Descargar Backup JSON", data=json.dumps(datos, indent=4, ensure_ascii=False), file_name=f"Backup_NyP_{datetime.now().strftime('%Y-%m-%d')}.json", mime="application/json", use_container_width=True)

    with st.expander("📥 Importar mi archivo JSON anterior"):
        archivo_subido = st.file_uploader("Sube tu datos_imprenta.json", type=["json"])
        if archivo_subido and st.button("Cargar datos a mi cuenta", use_container_width=True):
            nuevos = json.load(archivo_subido)
            if isinstance(nuevos, dict) and "productos" in nuevos:
                st.session_state.datos = nuevos
                guardar_todo()
                st.success("¡Datos importados a tu cuenta!")
                st.rerun()

    st.divider()
    if st.button("🚪 Cerrar Sesión", use_container_width=True):
        st.query_params.clear()
        for k in ["user_id", "user_email", "user_token", "refresh_token", "datos", "carrito", "receta_temp"]:
            st.session_state.pop(k, None)
        st.rerun()


# ==================== GUÍA RÁPIDA DE INICIO (ONBOARDING) ====================
tiene_imp = len(datos.get("impresoras", [])) > 0
tiene_ins = len(datos.get("insumos", [])) > 0
tiene_prod = len(datos.get("productos", [])) > 0

if not (tiene_imp and tiene_ins and tiene_prod):
    p1_ok = "✅" if tiene_imp else "1️⃣"
    p2_ok = "✅" if tiene_ins else "2️⃣"
    p3_ok = "✅" if tiene_prod else "3️⃣"
    st.info(
        f"👋 **¡Te damos la bienvenida! Completa estos 3 pasos para empezar a vender:**  \n"
        f"{p1_ok} **Paso 1:** Ve a **6. Máquinas y Envíos** y guarda tu impresora.  \n"
        f"{p2_ok} **Paso 2:** Ve a **4. Insumos y Stock** y carga tus papeles, tintas o materiales.  \n"
        f"{p3_ok} **Paso 3:** Ve a **3. Productos**, elige qué materiales lleva cada producto y fija su precio."
    )

# ==================== ALERTAS DE STOCK BAJO Y LISTA DE COMPRAS ====================
criticos = [i["nombre"] for i in datos.get("insumos", []) if i.get("stock", i.get("unidades", 0)) <= i.get("minimo", 0)]
if criticos:
    al1, al2 = st.columns([3, 1.2])
    al1.warning(f"⚠️ **Stock bajo en {len(criticos)} insumo(s):** {', '.join(criticos)}")
    al2.download_button(
        "🛒 Lista de Compras PDF",
        data=crear_pdf_bytes(datos, "compras"),
        file_name=f"Lista_Compras_NyP_{datetime.now().strftime('%d-%m-%Y')}.pdf",
        mime="application/pdf",
        use_container_width=True
    )

# Definición de las 6 pestañas con términos claros y cotidianos
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "1. Ventas", "2. Historial", "3. Productos", "4. Insumos y Stock", "5. Gastos y Balance", "6. Máquinas y Envíos"
])

# ==================== TAB 1: VENTAS ====================
with tab1:
    # 1. CALCULADORA DE PLANCHAS / CORTES POR HOJA (A4 / A3)
    with st.expander("📐 Calculadora de cortes por hoja (¿Cuántos entran en A4 / A3?)"):
        cc1, cc2, cc3, cc4 = st.columns([1.2, 1, 1, 1])
        tam_hoja = cc1.selectbox("Tamaño de hoja", ["A4 (21 x 29.7 cm)", "A3 (29.7 x 42 cm)", "Personalizada"])
        if tam_hoja == "A4 (21 x 29.7 cm)":
            h_ancho, h_alto = 21.0, 29.7
        elif tam_hoja == "A3 (29.7 x 42 cm)":
            h_ancho, h_alto = 29.7, 42.0
        else:
            h_ancho = cc1.number_input("Ancho hoja (cm)", min_value=1.0, value=21.0, step=0.5)
            h_alto = cc1.number_input("Alto hoja (cm)", min_value=1.0, value=29.7, step=0.5)

        d_ancho = cc2.number_input("Ancho diseño (cm)", min_value=0.5, value=5.0, step=0.5)
        d_alto = cc3.number_input("Alto diseño (cm)", min_value=0.5, value=5.0, step=0.5)
        cant_pedida_calc = cc4.number_input("Cantidad que pide el cliente", min_value=1, value=50, step=10)

        margen_cm = 1.0  # 0.5 cm por lado para marcas de registro/corte
        util_w = max(0.1, h_ancho - margen_cm)
        util_h = max(0.1, h_alto - margen_cm)
        opcion_normal = int(util_w // d_ancho) * int(util_h // d_alto)
        opcion_rotada = int(util_w // d_alto) * int(util_h // d_ancho)
        entran_por_hoja = max(opcion_normal, opcion_rotada)

        if entran_por_hoja > 0:
            hojas_nec = math.ceil(cant_pedida_calc / entran_por_hoja)
            fraccion_hoja = round(1.0 / entran_por_hoja, 4)
            st.success(
                f"✂️ Entran **{entran_por_hoja} unidades por hoja** (con 0.5 cm de margen).  \n"
                f"📄 Para **{cant_pedida_calc} unidades** necesitas **{hojas_nec} hoja(s)** entera(s) *(equivale a **{fraccion_hoja:g}** de hoja por unidad)*."
            )
        else:
            st.warning("El diseño es más grande que el área útil de la hoja seleccionada.")

    col_izq, col_der = st.columns([1.2, 1])
    with col_izq:
        st.subheader("Catálogo y Cotizador")
        busq_cat = st.text_input("🔍 Buscar producto", key="busq_cat")
        prods_filtrados = [p for p in datos.get("productos", []) if busq_cat.lower() in p["nombre"].lower()]
        prod_sel, cant_sel = None, 1.0

        if prods_filtrados:
            nombres_p = [f"{p['nombre']} (${calcular_producto(p, datos)[4]:,.0f} c/u)" for p in prods_filtrados]
            sel_idx = st.selectbox("Selecciona un producto", range(len(nombres_p)), format_func=lambda i: nombres_p[i])
            prod_sel = prods_filtrados[sel_idx]

            c1, c2 = st.columns([1, 1])
            cant_sel = c1.number_input("Cantidad", min_value=1.0, value=1.0, step=1.0)
            if c2.button("➕ Agregar al pedido combinado", use_container_width=True):
                st.session_state.carrito.append((prod_sel, cant_sel))
                st.rerun()
        else:
            st.caption("Aún no tienes productos cargados. Créalos en la pestaña **3. Productos**.")

        if st.session_state.carrito:
            st.info("🛒 **Pedido combinado:** " + " + ".join(f"{c:g}x {p['nombre']}" for p, c in st.session_state.carrito))
            if st.button("🧹 Vaciar carrito"):
                st.session_state.carrito = []
                st.rerun()

    with col_der:
        st.subheader("Datos del Pedido")
        items_activos = st.session_state.carrito if st.session_state.carrito else ([(prod_sel, cant_sel)] if prod_sel else [])

        mapa_tel_cli = {}
        for v in datos.get("ventas", []):
            nom_c = " ".join(str(v.get("cliente", "")).split()).title()
            if nom_c and nom_c.lower() != "consumidor final":
                mapa_tel_cli.setdefault(nom_c, "")
                if v.get("telefono"):
                    mapa_tel_cli[nom_c] = str(v["telefono"]).strip()

        clientes_frec = sorted(mapa_tel_cli.keys())
        cl1, cl2 = st.columns(2)
        cli_elegido = cl1.selectbox("Cliente frecuente (opcional)", ["➕ Nuevo / Consumidor Final"] + clientes_frec)
        valor_cli_def = "" if cli_elegido == "➕ Nuevo / Consumidor Final" else cli_elegido
        valor_tel_def = "" if cli_elegido == "➕ Nuevo / Consumidor Final" else mapa_tel_cli.get(cli_elegido, "")

        v_cliente = cl2.text_input("Nombre del Cliente", value=valor_cli_def, placeholder="Consumidor Final")
        v_tel = st.text_input("📱 WhatsApp del Cliente (opcional, ej: 5492804123456)", value=valor_tel_def, placeholder="549 + código de área + número")

        f1, f2 = st.columns(2)
        v_fecha = f1.date_input("Fecha del pedido", value=date.today(), format="DD/MM/YYYY")
        v_entrega = f2.date_input("📅 Fecha de entrega", value=date.today(), format="DD/MM/YYYY")

        e1, e2 = st.columns(2)
        envio_nom = e1.selectbox("Envío", ["Retira en local", "Menos de 5 cuadras", "Entre 1 km y 5 km", "Zona Centro"])
        hoja_entera = e2.checkbox("Cobrar hoja entera")

        v_sena = st.number_input("Seña / Abonado ($ — dejar en 0 si paga todo)", min_value=0.0, value=0.0, step=500.0)
        v_nota = st.text_input("Nota / Temática")

        if items_activos:
            norm, may, desc, env = totalizar_pedido(datos, items_activos, envio_nom, hoja_entera)
            cobrar = may if desc > 0 else norm
            st.metric("TOTAL FINAL", f"${cobrar:,.0f}", delta=f"Descuento {desc:g}% aplicado" if desc > 0 else None)

            f_ent_str = v_entrega.strftime("%d/%m/%Y")
            txt_wsp = generar_texto_presupuesto(datos, items_activos, envio_nom, hoja_entera, v_nota, v_sena, f_ent_str)

            tel_limpio = "".join(ch for ch in v_tel if ch.isdigit())
            texto_cod = urllib.parse.quote(txt_wsp)
            base_wsp = "https://" + "".join(["w", "e", "b", ".", "w", "h", "a", "t", "s", "a", "p", "p", ".", "c", "o", "m"]) + "/send?"
            url_wsp = (base_wsp + "phone=" + tel_limpio + "&text=" + texto_cod) if tel_limpio else (base_wsp + "text=" + texto_cod)

            st.markdown(
                f'<a href="{url_wsp}" target="_blank" rel="noopener noreferrer" '
                f'style="display:block;text-align:center;background-color:#25D366;color:white;font-weight:bold;'
                f'padding:10px;border-radius:8px;text-decoration:none;margin-bottom:8px;">'
                f'📲 Enviar Presupuesto por WhatsApp Web</a>',
                unsafe_allow_html=True
            )
            with st.expander("📋 Ver o copiar texto del presupuesto"):
                st.code(txt_wsp, language=None)

            if st.button("✅ Confirmar y Registrar Venta", type="primary", use_container_width=True):
                pagado = v_sena if v_sena > 0 else cobrar
                if pagado > cobrar:
                    st.error("La seña no puede ser mayor al total.")
                else:
                    requerido = {}
                    for pr, c in items_activos:
                        for r in pr.get("receta", []):
                            nec = math.ceil(r["cantidad"] * c) if (hoja_entera and 0 < r["cantidad"] < 1 and es_hoja(r["insumo"])) else (r["cantidad"] * c)
                            requerido[r["insumo"]] = requerido.get(r["insumo"], 0.0) + nec

                    insumos_usados = {}
                    for nom_ins, nec in requerido.items():
                        ins_obj = next((i for i in datos.get("insumos", []) if i["nombre"] == nom_ins), None)
                        if ins_obj:
                            ins_obj["stock"] = max(0.0, ins_obj.get("stock", ins_obj["unidades"]) - nec)
                            insumos_usados[nom_ins] = round(nec, 4)

                    desc_prod = " + ".join(f"{c:g}x {p['nombre']}" for p, c in items_activos) if len(items_activos) > 1 else items_activos[0][0]["nombre"]
                    if v_nota:
                        desc_prod += f" [{v_nota}]"

                    cli_final = " ".join(v_cliente.split()).title() if v_cliente.strip() else "Consumidor Final"
                    datos.setdefault("ventas", []).append({
                        "fecha": f"{v_fecha.strftime('%d/%m/%Y')} {datetime.now().strftime('%H:%M')}",
                        "fecha_entrega": f_ent_str,
                        "cliente": cli_final,
                        "telefono": tel_limpio,
                        "producto": desc_prod,
                        "nota": v_nota,
                        "cantidad": sum(c for _, c in items_activos),
                        "envio": envio_nom,
                        "total": cobrar,
                        "pagado": pagado,
                        "estado": "Entregado" if pagado >= cobrar else "Pendiente",
                        "items": [{"nombre": p["nombre"], "cantidad": c} for p, c in items_activos],
                        "insumos_descontados": insumos_usados
                    })
                    st.session_state.carrito = []
                    guardar_todo()
                    st.success("¡Venta guardada en la nube!")
                    st.rerun()

# ==================== TAB 2: HISTORIAL ====================
with tab2:
    st.subheader("Historial y Control de Pedidos")

    # AGENDA VISUAL DE ENTREGAS URGENTES (ATRASADOS, HOY Y MAÑANA)
    hoy_dt = date.today()
    urgentes = []
    for v_u in datos.get("ventas", []):
        if v_u.get("estado", "Entregado") == "Entregado":
            continue
        f_ent_str = str(v_u.get("fecha_entrega", "")).strip()
        if len(f_ent_str) >= 10:
            try:
                f_ent_dt = datetime.strptime(f_ent_str[:10], "%d/%m/%Y").date()
                dias_dif = (f_ent_dt - hoy_dt).days
                if dias_dif <= 1:
                    etiqueta_u = "🚨 ATRASADO" if dias_dif < 0 else ("🔥 HOY" if dias_dif == 0 else "⏰ MAÑANA")
                    urgentes.append((dias_dif, etiqueta_u, v_u))
            except Exception:
                pass

    if urgentes:
        urgentes.sort(key=lambda x: x[0])
        with st.container(border=True):
            st.error(f"📅 **Agenda de Entregas Próximas ({len(urgentes)} pedido(s) sin entregar):**")
            for _, etq_u, vu in urgentes:
                st.write(f"• **{etq_u}** ({vu.get('fecha_entrega')}) — **{vu.get('cliente')}**: {vu.get('producto')} *(Estado: {vu.get('estado', 'Pendiente')})*")

    meses_disp = sorted({str(v.get("fecha", ""))[3:10] for v in datos.get("ventas", []) if len(str(v.get("fecha", ""))) >= 10}, reverse=True)
    opciones_filtro = ["Todas", "Pendientes / Con Saldo", "Hoy", "Últimos 7 días"] + [f"Mes {m}" for m in meses_disp]

    clientes_hist = sorted({
        " ".join(str(v.get("cliente", "")).split()).title()
        for v in datos.get("ventas", [])
        if str(v.get("cliente", "")).strip()
    })

    fh1, fh2, fh3 = st.columns([1, 1, 1])
    filtro_hist = fh1.selectbox("Filtrar por período", opciones_filtro)
    filtro_cli = fh2.selectbox("Filtrar por cliente", ["Todos los clientes"] + clientes_hist)
    busq_hist = fh3.text_input("🔍 Buscar texto libre")

    if filtro_hist.startswith("Mes "):
        mes_sel = filtro_hist.replace("Mes ", "")
        base_ventas = [v for v in datos.get("ventas", []) if str(v.get("fecha", ""))[3:10] == mes_sel]
    else:
        modo_f = "Todas" if filtro_hist == "Pendientes / Con Saldo" else filtro_hist
        base_ventas = filtrar_ventas(datos.get("ventas", []), modo_f)

    ventas_vis = []
    for idx_real, v in enumerate(datos.get("ventas", [])):
        if v not in base_ventas:
            continue
        tot, pag = v.get("total", 0.0), v.get("pagado", v.get("total", 0.0))
        sal = max(0.0, tot - pag)
        est = v.get("estado", "Entregado")
        if filtro_hist == "Pendientes / Con Saldo" and est == "Entregado" and sal <= 0:
            continue
        cli_norm = " ".join(str(v.get("cliente", "")).split()).title()
        if filtro_cli != "Todos los clientes" and cli_norm != filtro_cli:
            continue
        if busq_hist and busq_hist.lower() not in v["cliente"].lower() and busq_hist.lower() not in v["producto"].lower():
            continue
        ventas_vis.append((idx_real, v))

    c_pdf_h, c_dev_h = st.columns([2, 1.2])
    if ventas_vis:
        lista_para_pdf = [v for _, v in reversed(ventas_vis)]
        etiqueta_pdf = f"{filtro_hist} - {filtro_cli}" if filtro_cli != "Todos los clientes" else filtro_hist
        c_pdf_h.download_button(
            f"📄 Descargar Listado PDF ({len(lista_para_pdf)} ventas)",
            data=crear_pdf_ventas_lista(lista_para_pdf, etiqueta_pdf),
            file_name=f"Listado_Ventas_{etiqueta_pdf.replace(' ', '_').replace('/', '-')}.pdf",
            mime="application/pdf",
            use_container_width=True
        )
    devolver_stk_borrar = c_dev_h.checkbox("♻️ Devolver materiales al stock al borrar", value=True)

    base_wsp_h = "https://" + "".join(["w", "e", "b", ".", "w", "h", "a", "t", "s", "a", "p", "p", ".", "c", "o", "m"]) + "/send?"

    for idx_real, v in reversed(ventas_vis):
        tot, pag = v.get("total", 0.0), v.get("pagado", tot)
        sal = max(0.0, tot - pag)
        est_act = v.get("estado", "Entregado")
        ent_txt = f" | 🎯 Entrega: **{v['fecha_entrega']}**" if v.get("fecha_entrega") else ""

        # Armado de mensaje personalizado de aviso/cobro para WhatsApp
        cli_saludo = "" if v.get("cliente", "").lower() == "consumidor final" else f" {v.get('cliente')}"
        if est_act == "Listo":
            msg_aviso = f"¡Hola{cli_saludo}! 😊 Te avisamos desde *Papelería Creativa N y P* que tu pedido de *{v['producto']}* ya está *LISTO* para retirar/coordinar entrega."
        elif sal > 0:
            msg_aviso = f"¡Hola{cli_saludo}! 😊 Te escribimos desde *Papelería Creativa N y P* por tu pedido de *{v['producto']}* (Estado: {est_act})."
        else:
            msg_aviso = f"¡Hola{cli_saludo}! 😊 Gracias por tu compra en *Papelería Creativa N y P* (*{v['producto']}*)."

        if sal > 0:
            msg_aviso += f"\n💰 Total: ${tot:,.0f} | Abonado: ${pag:,.0f} | *Saldo pendiente: ${sal:,.0f}*"
        msg_aviso += "\n¡Cualquier consulta estamos a disposición!"

        tel_v = "".join(ch for ch in str(v.get("telefono", "")) if ch.isdigit())
        txt_aviso_cod = urllib.parse.quote(msg_aviso)
        url_aviso_wsp = (base_wsp_h + "phone=" + tel_v + "&text=" + txt_aviso_cod) if tel_v else (base_wsp_h + "text=" + txt_aviso_cod)

        with st.container(border=True):
            c_info, c_acc = st.columns([2, 1.8])
            c_info.markdown(f"**{v['cliente']}** — {v['producto']}  \n📅 Pedido: {v['fecha']}{ent_txt} | Estado: **{est_act}** | Total: **${tot:,.0f}** (Abonado: ${pag:,.0f} | Saldo: **${sal:,.0f}**)")
            b1, b2, b3, b4, b5 = c_acc.columns([1.1, 1.1, 0.9, 1.1, 0.7])
            if b1.button("🔄 Estado", key=f"est_{idx_real}"):
                estados = ["Pendiente", "En producción", "Listo", "Entregado"]
                v["estado"] = estados[(estados.index(est_act) + 1) % len(estados)] if est_act in estados else "Pendiente"
                guardar_todo()
                st.rerun()
            if sal > 0 and b2.button("💵 Cobrar", key=f"cob_{idx_real}"):
                v["pagado"] = tot
                if v.get("estado") == "Pendiente":
                    v["estado"] = "Entregado"
                guardar_todo()
                st.rerun()
            b3.download_button("🧾 PDF", data=crear_pdf_bytes(datos, "recibo", v), file_name=f"Recibo_{idx_real}.pdf", mime="application/pdf", key=f"pdf_{idx_real}")
            b4.markdown(
                f'<a href="{url_aviso_wsp}" target="_blank" rel="noopener noreferrer" '
                f'style="display:block;text-align:center;background-color:#25D366;color:white;font-weight:bold;'
                f'padding:6px 4px;border-radius:6px;text-decoration:none;font-size:13px;">📲 Avisar</a>',
                unsafe_allow_html=True
            )
            if b5.button("🗑️", key=f"delv_{idx_real}"):
                if devolver_stk_borrar and v.get("insumos_descontados"):
                    for nom_dev, cant_dev in v["insumos_descontados"].items():
                        ins_obj = next((i for i in datos.get("insumos", []) if i["nombre"] == nom_dev), None)
                        if ins_obj:
                            ins_obj["stock"] = round(ins_obj.get("stock", ins_obj.get("unidades", 0)) + float(cant_dev), 4)
                datos["ventas"].pop(idx_real)
                guardar_todo()
                st.rerun()



# ==================== TAB 3: PRODUCTOS ====================
with tab3:
    st.subheader("Armar o Editar Producto / Combo")
    modo_precio = st.radio(
        "¿Cómo quieres calcular el precio?",
        ["Calcular por % Ganancia", "Fijar Precio Final"],
        index=1 if st.session_state.get("edit_p_modo") == "fijo" else 0,
        horizontal=True
    )

    p1, p2, p3, p4 = st.columns([2, 1.2, 1, 1])
    p_nom = p1.text_input("Nombre del Producto o Combo", value=st.session_state.get("edit_p_nom", ""))
    imps_nombres = [i["nombre"] for i in datos.get("impresoras", [])]
    p_imp = p2.selectbox("Máquina / Impresora", imps_nombres if imps_nombres else ["Sin impresora"])
    p_inf = p3.number_input("% Resguardo Inflación", value=float(st.session_state.get("edit_p_inf", 20.0)), step=5.0)

    if modo_precio == "Calcular por % Ganancia":
        p_gan = p4.number_input("% Ganancia", value=float(st.session_state.get("edit_p_gan", 100.0)), step=10.0)
        p_fijo = 0.0
    else:
        p_fijo = p4.number_input("Precio Final ($)", value=float(st.session_state.get("edit_p_fijo", 1000.0)), step=50.0)
        p_gan = 0.0

    st.markdown("**Materiales que lleva este producto**")
    r1, r2, r3 = st.columns([2, 1, 1])
    ins_nombres = [i["nombre"] for i in datos.get("insumos", [])]
    r_ins = r1.selectbox("Selecciona un material", ins_nombres) if ins_nombres else None
    r_cant = r2.text_input("Cantidad usada (ej: 0.25 o 1/4)", value="1")
    if r3.button("➕ Agregar Material", use_container_width=True):
        try:
            if "/" in r_cant:
                partes = r_cant.split("/", 1)
                c_val = round(float(partes[0]) / float(partes[1]), 5)
            else:
                c_val = float(r_cant.replace(",", "."))
            if c_val > 0 and r_ins:
                st.session_state.receta_temp = [r for r in st.session_state.receta_temp if r["insumo"] != r_ins]
                st.session_state.receta_temp.append({"insumo": r_ins, "cantidad": c_val})
                st.rerun()
        except Exception:
            st.error("Cantidad inválida.")

    # ARMADOR DE COMBOS / KITS: SUMA TODOS LOS MATERIALES DE UN PRODUCTO YA CREADO
    if datos.get("productos"):
        with st.expander("🎁 Armar Combo: importar materiales desde un producto ya creado"):
            cb1, cb2, cb3 = st.columns([2, 1, 1])
            prods_combo_nom = [p["nombre"] for p in datos.get("productos", []) if p["nombre"].lower() != p_nom.strip().lower()]
            if prods_combo_nom:
                prod_base_c = cb1.selectbox("Producto a incluir en el combo", prods_combo_nom)
                mult_combo = cb2.number_input("Cantidad de unidades", min_value=1.0, value=1.0, step=1.0)
                if cb3.button("➕ Sumar al Combo", use_container_width=True):
                    obj_p_base = next((p for p in datos["productos"] if p["nombre"] == prod_base_c), None)
                    if obj_p_base:
                        mapa_rec = {r["insumo"]: float(r["cantidad"]) for r in st.session_state.receta_temp}
                        for r_item in obj_p_base.get("receta", []):
                            nom_i_c = r_item["insumo"]
                            mapa_rec[nom_i_c] = round(mapa_rec.get(nom_i_c, 0.0) + (float(r_item["cantidad"]) * mult_combo), 5)
                        st.session_state.receta_temp = [{"insumo": k, "cantidad": v} for k, v in mapa_rec.items()]
                        st.rerun()

    if st.session_state.receta_temp:
        st.info("📋 **Materiales cargados:** " + ", ".join(f"{r['cantidad']:g}x {r['insumo']}" for r in st.session_state.receta_temp))

    prod_vista = {
        "impresora": p_imp,
        "inflacion": p_inf,
        "ganancia": p_gan,
        "modo_precio": "fijo" if modo_precio == "Fijar Precio Final" else "porcentaje",
        "precio_fijo": p_fijo,
        "receta": st.session_state.receta_temp
    }
    c_base, c_inf, c_imp, g_pesos, p_final = calcular_producto(prod_vista, datos)
    pct_real = (g_pesos / c_inf * 100.0) if c_inf > 0 else 0.0

    if modo_precio == "Fijar Precio Final":
        if g_pesos < 0:
            st.error(f"⚠️ Estás perdiendo **${abs(g_pesos):,.0f}** ({pct_real:.1f}%). Costo c/resguardo + máquina: **${(c_inf + c_imp):,.0f}**")
        else:
            st.success(f"💰 Con precio **${p_final:,.0f}** → Ganancia: **${g_pesos:,.0f}** (**{pct_real:.1f}%** sobre costo)")
        p_gan_guardar = round(pct_real, 2)
    else:
        st.success(f"💰 Precio Final calculado: **${p_final:,.0f}** (Ganancia limpia: **${g_pesos:,.0f}**)")
        p_gan_guardar = p_gan

    gs1, gs2 = st.columns(2)
    if gs1.button("💾 Guardar Producto", type="primary", use_container_width=True):
        if p_nom.strip():
            datos["productos"] = [p for p in datos.get("productos", []) if p["nombre"].lower() != p_nom.strip().lower()]
            datos["productos"].append({
                "nombre": p_nom.strip(),
                "impresora": p_imp,
                "inflacion": p_inf,
                "ganancia": p_gan_guardar,
                "modo_precio": "fijo" if modo_precio == "Fijar Precio Final" else "porcentaje",
                "precio_fijo": p_fijo,
                "receta": list(st.session_state.receta_temp)
            })
            st.session_state.receta_temp = []
            st.session_state.edit_p_nom = ""
            st.session_state.edit_p_modo = "porcentaje"
            guardar_todo()
            st.success("Producto guardado en la nube.")
            st.rerun()
    if gs2.button("🧹 Limpiar Materiales", use_container_width=True):
        st.session_state.receta_temp = []
        st.session_state.edit_p_modo = "porcentaje"
        st.rerun()

    st.divider()
    for idx_p, pr in enumerate(datos.get("productos", [])):
        base, c_inf_l, imp_p, gan, final = calcular_producto(pr, datos)
        pct_l = (gan / c_inf_l * 100.0) if c_inf_l > 0 else pr.get("ganancia", 0.0)
        etiqueta_modo = "📌 Fijo" if pr.get("modo_precio") == "fijo" else "📈 %"
        cp1, cp2, cp3 = st.columns([3.5, 0.8, 0.8])
        cp1.write(f"**{pr['nombre']}** ({etiqueta_modo}) — Costo: ${base:,.0f} | Gan: ${gan:,.0f} ({pct_l:.0f}%) | Final: **${final:,.0f}**")
        if cp2.button("✏️ Editar", key=f"edp_{idx_p}"):
            st.session_state.edit_p_nom = pr["nombre"]
            st.session_state.edit_p_inf = pr.get("inflacion", 20.0)
            st.session_state.edit_p_gan = pr.get("ganancia", 100.0)
            st.session_state.edit_p_modo = pr.get("modo_precio", "porcentaje")
            st.session_state.edit_p_fijo = pr.get("precio_fijo", final)
            st.session_state.receta_temp = [dict(r) for r in pr.get("receta", [])]
            st.rerun()
        if cp3.button("🗑️ Borrar", key=f"delp_{idx_p}"):
            datos["productos"].pop(idx_p)
            guardar_todo()
            st.rerun()


# ==================== TAB 4: INSUMOS Y STOCK ====================
with tab4:
    st.subheader("Cargar, Editar o Reponer Insumos")

    # PANEL DE ACTUALIZACIÓN MASIVA POR INFLACIÓN
    with st.expander("📈 Aumento masivo de precios por inflación (% a todos los insumos)"):
        am1, am2 = st.columns([1.5, 1])
        pct_aumento = am1.number_input("Porcentaje de ajuste (ej: 10 para +10%, -5 para bajar 5%)", value=10.0, step=1.0)
        if am2.button("🚀 Aplicar ajuste a TODOS los insumos", use_container_width=True):
            if datos.get("insumos"):
                factor = 1.0 + (pct_aumento / 100.0)
                for ins_m in datos["insumos"]:
                    ins_m["precio"] = round(float(ins_m.get("precio", 0.0)) * factor, 0)
                    ins_m["fecha"] = date.today().strftime("%d/%m/%Y")
                guardar_todo()
                st.success(f"¡Se ajustaron {len(datos['insumos'])} insumos en un {pct_aumento:g}%! Todos tus productos ya tomaron los nuevos costos.")
                st.rerun()

    fi1, fi2, fi3 = st.columns([2, 1, 1])
    i_nom = fi1.text_input("Nombre del Material", value=st.session_state.get("ed_i_nom", ""))
    i_pre = fi2.number_input("Precio del Paquete ($)", min_value=0.0, value=float(st.session_state.get("ed_i_pre", 0.0)), step=500.0)
    i_uni = fi3.number_input("Unidades por Paquete", min_value=1.0, value=float(st.session_state.get("ed_i_uni", 100.0)), step=10.0)

    fi4, fi5, fi6 = st.columns([1, 1, 1])
    i_cant_comp = fi4.number_input("Stock actual / Cantidad comprada", min_value=0.0, value=float(st.session_state.get("ed_i_stk", 100.0)), step=10.0)
    i_min = fi5.number_input("Stock Mínimo alerta", min_value=0.0, value=float(st.session_state.get("ed_i_min", 20.0)), step=5.0)
    i_fecha_compra = fi6.date_input("📅 Fecha", value=date.today(), format="DD/MM/YYYY")

    i_lnk = st.text_input("Link de compra / Mercado Libre (opcional)", value=st.session_state.get("ed_i_lnk", ""))
    registrar_gasto_auto = st.checkbox("💸 Registrar automáticamente como Gasto en el Balance (no marcar si solo editas precio)", value=False)

    b_ins1, b_ins2, b_ins3 = st.columns([1.2, 1.2, 0.8])
    guardar_nuevo = b_ins1.button("💾 Guardar Cambios / Nuevo", use_container_width=True)
    sumar_repo = b_ins2.button("➕ Sumar Compra al Stock", type="primary", use_container_width=True)
    limpiar_ins = b_ins3.button("🧹 Limpiar", use_container_width=True)

    if limpiar_ins:
        for k_i in ["ed_i_nom", "ed_i_pre", "ed_i_uni", "ed_i_stk", "ed_i_min", "ed_i_lnk"]:
            st.session_state.pop(k_i, None)
        st.rerun()

    if (guardar_nuevo or sumar_repo) and i_nom.strip():
        existente = next((i for i in datos.get("insumos", []) if i["nombre"].lower() == i_nom.strip().lower()), None)
        stk_previo = existente.get("stock", existente["unidades"]) if (existente and sumar_repo) else 0.0
        nuevo_stk = stk_previo + i_cant_comp
        fecha_str = i_fecha_compra.strftime("%d/%m/%Y")

        datos["insumos"] = [i for i in datos.get("insumos", []) if i["nombre"].lower() != i_nom.strip().lower()]
        datos["insumos"].append({
            "nombre": i_nom.strip(),
            "precio": i_pre,
            "unidades": i_uni,
            "stock": nuevo_stk,
            "minimo": i_min,
            "link": i_lnk.strip(),
            "fecha": fecha_str,
            "estado": "Reposición" if sumar_repo else "Actualizado"
        })
        if registrar_gasto_auto and i_pre > 0 and i_cant_comp > 0:
            costo_compra = round((i_pre / i_uni) * i_cant_comp, 0)
            datos.setdefault("gastos", []).append({
                "fecha": fecha_str,
                "categoria": "Compra Insumos",
                "descripcion": f"Compra {i_cant_comp:g} u. de {i_nom.strip()}",
                "total": costo_compra
            })
        for k_i in ["ed_i_nom", "ed_i_pre", "ed_i_uni", "ed_i_stk", "ed_i_min", "ed_i_lnk"]:
            st.session_state.pop(k_i, None)
        guardar_todo()
        st.success(f"Insumo '{i_nom.strip()}' guardado correctamente.")
        st.rerun()

    st.divider()
    for idx_i, it in enumerate(datos.get("insumos", [])):
        cu = it["precio"] / it["unidades"] if it.get("unidades", 0) > 0 else 0
        stk = it.get("stock", it["unidades"])
        alerta = "⚠️ " if stk <= it.get("minimo", 0) else ""
        ci1, ci2, ci3 = st.columns([3.5, 0.8, 0.8])
        ci1.write(f"{alerta}**{it['nombre']}** | Paq: ${it['precio']:,.0f} ({it['unidades']:g} u.) | Costo c/u: **${cu:,.2f}** | Stock: **{stk:.1f} u.** | Fecha: {it.get('fecha', '-')}")
        if ci2.button("✏️ Editar", key=f"edi_{idx_i}"):
            st.session_state.ed_i_nom = it["nombre"]
            st.session_state.ed_i_pre = float(it.get("precio", 0.0))
            st.session_state.ed_i_uni = float(it.get("unidades", 100.0))
            st.session_state.ed_i_stk = float(stk)
            st.session_state.ed_i_min = float(it.get("minimo", 20.0))
            st.session_state.ed_i_lnk = it.get("link", "")
            st.rerun()
        if ci3.button("🗑️ Borrar", key=f"deli_{idx_i}"):
            datos["insumos"].pop(idx_i)
            guardar_todo()
            st.rerun()


# ==================== TAB 5: GASTOS Y BALANCE ====================
with tab5:
    st.subheader("Registro de Gastos y Balance")
    cats_gasto = ["Compra Insumos", "Tintas / Repuestos", "Servicios (Luz/Int.)", "Publicidad", "Envíos / Nafta", "Otros"]
    idx_cat_ed = cats_gasto.index(st.session_state["ed_g_cat"]) if st.session_state.get("ed_g_cat") in cats_gasto else 0

    g1, g2, g3, g4 = st.columns([1, 1.5, 2, 1])
    g_fec = g1.date_input("Fecha", value=date.today(), format="DD/MM/YYYY")
    g_cat = g2.selectbox("Categoría", cats_gasto, index=idx_cat_ed)
    g_desc = g3.text_input("Descripción", value=st.session_state.get("ed_g_desc", ""))
    g_mon = g4.number_input("Monto ($)", min_value=0.0, value=float(st.session_state.get("ed_g_mon", 0.0)), step=500.0)

    bg1, bg2 = st.columns([1.5, 0.8])
    txt_btn_g = "💾 Actualizar Gasto" if "ed_g_idx" in st.session_state else "💾 Registrar Gasto"
    if bg1.button(txt_btn_g, type="primary", use_container_width=True):
        if g_desc.strip() and g_mon > 0:
            nuevo_g = {"fecha": g_fec.strftime("%d/%m/%Y"), "categoria": g_cat, "descripcion": g_desc.strip(), "total": g_mon}
            if "ed_g_idx" in st.session_state and 0 <= st.session_state.ed_g_idx < len(datos.get("gastos", [])):
                datos["gastos"][st.session_state.ed_g_idx] = nuevo_g
            else:
                datos.setdefault("gastos", []).append(nuevo_g)
            for k_g in ["ed_g_idx", "ed_g_cat", "ed_g_desc", "ed_g_mon"]:
                st.session_state.pop(k_g, None)
            guardar_todo()
            st.rerun()
    if "ed_g_idx" in st.session_state and bg2.button("Cancelar Edición", use_container_width=True):
        for k_g in ["ed_g_idx", "ed_g_cat", "ed_g_desc", "ed_g_mon"]:
            st.session_state.pop(k_g, None)
        st.rerun()

    meses_bal = sorted({str(v.get("fecha", ""))[3:10] for v in datos.get("ventas", []) if len(str(v.get("fecha", ""))) >= 10}, reverse=True)
    per = st.selectbox("Período del Balance", ["Este Mes", "Hoy", "Últimos 7 días", "Todas"] + [f"Mes {m}" for m in meses_bal])

    if per.startswith("Mes "):
        m_b = per.replace("Mes ", "")
        ventas_f = [v for v in datos.get("ventas", []) if str(v.get("fecha", ""))[3:10] == m_b]
        gastos_f = [g for g in datos.get("gastos", []) if str(g.get("fecha", ""))[3:10] == m_b]
    else:
        ventas_f = filtrar_ventas(datos.get("ventas", []), per)
        gastos_f = filtrar_ventas(datos.get("gastos", []), per)

    ing = sum(v.get("pagado", v.get("total", 0.0)) for v in ventas_f)
    tot_vendido = sum(v.get("total", 0.0) for v in ventas_f)
    pend = sum(max(0.0, v.get("total", 0.0) - v.get("pagado", v.get("total", 0.0))) for v in ventas_f)
    gas = sum(g.get("total", 0.0) for g in gastos_f)
    neto = ing - gas

    mapa_ins_cu = {i["nombre"]: (i["precio"] / i["unidades"]) for i in datos.get("insumos", []) if i.get("unidades", 0) > 0}
    mapa_prods = {p["nombre"].lower(): p for p in datos.get("productos", [])}

    def analizar_ventas_costos(lista_v):
        costo_ins_tot = 0.0
        fondo_imp = {imp["nombre"]: 0.0 for imp in datos.get("impresoras", [])}
        ranking_prod = {}

        for v in lista_v:
            if v.get("insumos_descontados"):
                for nom_i, cant_i in v["insumos_descontados"].items():
                    costo_ins_tot += mapa_ins_cu.get(nom_i, 0.0) * float(cant_i)
            elif v.get("items"):
                for it in v["items"]:
                    pr = mapa_prods.get(it["nombre"].lower())
                    if pr:
                        cb, _, _, _, _ = calcular_producto(pr, datos)
                        costo_ins_tot += cb * float(it.get("cantidad", 1))

            if v.get("items"):
                for it in v["items"]:
                    nom_p = it["nombre"]
                    cant_p = float(it.get("cantidad", 1))
                    pr = mapa_prods.get(nom_p.lower())
                    reg_p = ranking_prod.setdefault(nom_p, {"unidades": 0.0, "facturado": 0.0, "ganancia_est": 0.0})
                    reg_p["unidades"] += cant_p
                    if pr:
                        cb, _, imp_p, _, fin_p = calcular_producto(pr, datos)
                        nom_imp = pr.get("impresora", "Sin impresora")
                        fondo_imp[nom_imp] = fondo_imp.get(nom_imp, 0.0) + (imp_p * cant_p)
                        reg_p["facturado"] += fin_p * cant_p
                        reg_p["ganancia_est"] += (fin_p - cb) * cant_p
            else:
                nom_p = str(v.get("producto", "")).split(" [")[0]
                cant_v = float(v.get("cantidad", 1))
                pr = mapa_prods.get(nom_p.lower())
                reg_p = ranking_prod.setdefault(nom_p, {"unidades": 0.0, "facturado": 0.0, "ganancia_est": 0.0})
                reg_p["unidades"] += cant_v
                reg_p["facturado"] += float(v.get("total", 0.0))
                if pr:
                    cb, _, imp_p, _, _ = calcular_producto(pr, datos)
                    if not v.get("insumos_descontados"):
                        costo_ins_tot += cb * cant_v
                    nom_imp = pr.get("impresora", "Sin impresora")
                    fondo_imp[nom_imp] = fondo_imp.get(nom_imp, 0.0) + (imp_p * cant_v)
                    reg_p["ganancia_est"] += max(0.0, float(v.get("total", 0.0)) - (cb * cant_v))

        return round(costo_ins_tot, 0), fondo_imp, ranking_prod

    costo_ins_per, fondo_imp_per, ranking_prod_per = analizar_ventas_costos(ventas_f)
    _, fondo_imp_hist, _ = analizar_ventas_costos(datos.get("ventas", []))
    ganancia_real_ventas = tot_vendido - costo_ins_per

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Cobrado Real", f"${ing:,.0f}")
    m2.metric("Por Cobrar", f"${pend:,.0f}")
    m3.metric("Gastos Caja", f"${gas:,.0f}")
    m4.metric("Balance Caja (Cobrado - Gastos)", f"${neto:,.0f}")

    st.markdown("#### 📊 Contador Real de Ganancia (Ventas - Solo Insumos)")
    r1, r2, r3 = st.columns(3)
    r1.metric("Total Vendido (Período)", f"${tot_vendido:,.0f}")
    r2.metric("Costo Solo Insumos", f"- ${costo_ins_per:,.0f}")
    r3.metric("GANANCIA REAL (Sin Insumos)", f"${ganancia_real_ventas:,.0f}")
    
    st.divider()
    st.markdown("#### 🖨️ Ahorro Acumulado por Desgaste de Máquina")
    filas_imp = []
    todas_imps = sorted(set(list(fondo_imp_per.keys()) + list(fondo_imp_hist.keys())))
    for nom_i in todas_imps:
        filas_imp.append({
            "Máquina / Impresora": nom_i,
            f"Acumulado ({per})": f"${fondo_imp_per.get(nom_i, 0.0):,.0f}",
            "Total Histórico Acumulado": f"${fondo_imp_hist.get(nom_i, 0.0):,.0f}"
        })
    filas_imp.append({
        "Máquina / Impresora": "TOTAL GENERAL MÁQUINAS",
        f"Acumulado ({per})": f"${sum(fondo_imp_per.values()):,.0f}",
        "Total Histórico Acumulado": f"${sum(fondo_imp_hist.values()):,.0f}"
    })
    st.table(filas_imp)

    st.divider()
    st.markdown(f"#### 📦 Top Productos Más Vendidos ({per})")
    if ranking_prod_per:
        top_prods = sorted(ranking_prod_per.items(), key=lambda x: x[1]["unidades"], reverse=True)[:15]
        tabla_prods = [
            {
                "Puesto": f"#{idx_pr}",
                "Producto": nom_pr,
                "Unidades Vendidas": f"{info_pr['unidades']:g}",
                "Facturado": f"${info_pr['facturado']:,.0f}",
                "Ganancia (Sin Insumos)": f"${info_pr['ganancia_est']:,.0f}"
            }
            for idx_pr, (nom_pr, info_pr) in enumerate(top_prods, 1)
        ]
        st.table(tabla_prods)
    else:
        st.info("No hay ventas registradas en este período para calcular productos más vendidos.")

    st.divider()
    st.markdown("#### 🏆 Top Clientes (Histórico)")
    ranking_cli = {}
    for v in datos.get("ventas", []):
        cli_raw = " ".join(str(v.get("cliente", "Consumidor Final")).split())
        if not cli_raw or cli_raw.lower() == "consumidor final":
            continue
        clave_cli = cli_raw.lower()
        reg = ranking_cli.setdefault(clave_cli, {"nombre": cli_raw.title(), "pedidos": 0, "total": 0.0, "abonado": 0.0})
        reg["pedidos"] += 1
        reg["total"] += float(v.get("total", 0.0))
        reg["abonado"] += float(v.get("pagado", v.get("total", 0.0)))

    if ranking_cli:
        top_ordenado = sorted(ranking_cli.values(), key=lambda x: x["total"], reverse=True)[:15]
        tabla_cli = [
            {
                "Puesto": f"#{idx_c}",
                "Cliente": info_c["nombre"],
                "Pedidos": info_c["pedidos"],
                "Total Comprado": f"${info_c['total']:,.0f}",
                "Abonado": f"${info_c['abonado']:,.0f}"
            }
            for idx_c, info_c in enumerate(top_ordenado, 1)
        ]
        st.table(tabla_cli)
    else:
        st.info("Aún no hay ventas registradas con nombre de cliente (distinto de Consumidor Final).")

    st.divider()
    st.write("### Detalle de Gastos del Período")
    for idx_g, g in enumerate(datos.get("gastos", [])):
        if g not in gastos_f:
            continue
        cg1, cg2, cg3 = st.columns([3.5, 0.8, 0.8])
        cg1.write(f"📅 {g['fecha']} | **{g['categoria']}** — {g['descripcion']} : **${g['total']:,.0f}**")
        if cg2.button("✏️ Editar", key=f"edg_{idx_g}"):
            st.session_state.ed_g_idx = idx_g
            st.session_state.ed_g_cat = g.get("categoria", "Otros")
            st.session_state.ed_g_desc = g.get("descripcion", "")
            st.session_state.ed_g_mon = float(g.get("total", 0.0))
            st.rerun()
        if cg3.button("🗑️ Borrar", key=f"delg_{idx_g}"):
            datos["gastos"].pop(idx_g)
            guardar_todo()
            st.rerun()



# ==================== TAB 6: MÁQUINAS Y ENVÍOS ====================
with tab6:
    st.subheader("Mis Máquinas / Impresoras y Desgaste")
    with st.form("form_impresora"):
        im1, im2, im3, im4 = st.columns([2, 1, 1, 1])
        imp_nom = im1.text_input("Nombre de la Máquina / Impresora")
        imp_val = im2.number_input("Valor de reposición ($)", min_value=0.0, step=10000.0)
        imp_mes = im3.number_input("Vida útil (meses)", min_value=1, value=12, step=1)
        imp_pct = im4.number_input("% Desgaste por uso", min_value=0.0, value=10.0, step=5.0)
        if st.form_submit_button("💾 Guardar Máquina"):
            if imp_nom.strip():
                datos["impresoras"] = [i for i in datos.get("impresoras", []) if i["nombre"].lower() != imp_nom.strip().lower()]
                datos["impresoras"].append({"nombre": imp_nom.strip(), "valor": imp_val, "meses": int(imp_mes), "porcentaje": imp_pct})
                guardar_todo()
                st.rerun()

    for idx_imp, imp in enumerate(datos.get("impresoras", [])):
        ci_a, ci_b = st.columns([4, 1])
        ci_a.write(f"🖨️ **{imp['nombre']}** — Valor: ${imp['valor']:,.0f} | Vida útil: {imp['meses']} meses | Desgaste por uso: **{imp['porcentaje']:g}%**")
        if ci_b.button("🗑️", key=f"delimp_{idx_imp}"):
            datos["impresoras"].pop(idx_imp)
            guardar_todo()
            st.rerun()

    st.divider()
    st.subheader("Tarifas de Envío y Descuentos Mayoristas")
    cfg = datos.setdefault("config", {})
    c1, c2, c3, c4 = st.columns(4)
    cfg["precio_nafta"] = c1.number_input("Litro Nafta ($)", value=float(cfg.get("precio_nafta", 1200.0)))
    cfg["litros_cerca"] = c2.number_input("Litros (< 5 cuadras)", value=float(cfg.get("litros_cerca", 0.5)))
    cfg["litros_medio"] = c3.number_input("Litros (1 a 5 km)", value=float(cfg.get("litros_medio", 1.2)))
    cfg["litros_centro"] = c4.number_input("Litros (Centro)", value=float(cfg.get("litros_centro", 2.0)))

    d1, d2, d3, d4 = st.columns(4)
    cfg["cant_m1"] = d1.number_input("Cant. Mayorista 1", value=int(cfg.get("cant_m1", 50)))
    cfg["desc_m1"] = d2.number_input("% Descuento 1", value=float(cfg.get("desc_m1", 10.0)))
    cfg["cant_m2"] = d3.number_input("Cant. Mayorista 2", value=int(cfg.get("cant_m2", 100)))
    cfg["desc_m2"] = d4.number_input("% Descuento 2", value=float(cfg.get("desc_m2", 20.0)))

    if st.button("💾 Guardar Tarifas y Descuentos", type="primary"):
        guardar_todo()
        st.success("Configuración guardada en la nube.")
