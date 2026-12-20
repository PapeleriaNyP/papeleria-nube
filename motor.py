import json, os, sys
from datetime import datetime, timedelta

def carpeta_base():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(".")

ARCHIVO = os.path.join(carpeta_base(), "datos_imprenta.json")

def cargar_datos():
    hoy = datetime.now().strftime("%d/%m/%Y")
    base = {
        "insumos": [
            {"nombre": "Papel Fotográfico A4", "precio": 20000.0, "unidades": 100.0, "stock": 100.0, "minimo": 20.0, "link": "", "fecha": hoy, "estado": "Cargado"},
            {"nombre": "Kit Tinta Brother Color", "precio": 100000.0, "unidades": 250.0, "stock": 250.0, "minimo": 30.0, "link": "", "fecha": hoy, "estado": "Cargado"}
        ],
        "impresoras": [
            {"nombre": "Brother Tinta Continua", "valor": 450000.0, "meses": 12, "porcentaje": 100.0}
        ],
        "productos": [
            {
                "nombre": "Polaroid",
                "impresora": "Brother Tinta Continua",
                "inflacion": 0.0,
                "ganancia": 150.0,
                "receta": [
                    {"insumo": "Papel Fotográfico A4", "cantidad": 0.1667},
                    {"insumo": "Kit Tinta Brother Color", "cantidad": 0.1667}
                ]
            }
        ],
        "config": {
            "precio_nafta": 1200.0,
            "litros_cerca": 0.5,
            "litros_medio": 1.2,
            "litros_centro": 2.0,
            "cant_m1": 50, "desc_m1": 10.0,
            "cant_m2": 100, "desc_m2": 20.0
        },
        "ventas": [],
        "gastos": []
    }
    if os.path.exists(ARCHIVO):
        with open(ARCHIVO, "r", encoding="utf-8") as f:
            d = json.load(f)
        for k, v in base.items():
            if k not in d:
                d[k] = v
        if isinstance(d.get("config"), dict):
            cfg = d["config"]
            if "nafta" in cfg and "precio_nafta" not in cfg: cfg["precio_nafta"] = cfg["nafta"]
            if "litros_5c" in cfg and "litros_cerca" not in cfg: cfg["litros_cerca"] = cfg["litros_5c"]
            if "litros_1a5k" in cfg and "litros_medio" not in cfg: cfg["litros_medio"] = cfg["litros_1a5k"]
            for ck, cv in base["config"].items():
                cfg.setdefault(ck, cv)
        return d
    return base

def guardar_datos(datos):
    temporal = f"{ARCHIVO}.tmp"
    with open(temporal, "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=4, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporal, ARCHIVO)

def calcular_producto(prod, datos):
    insumos = datos.get("insumos", [])
    impresoras = {imp["nombre"]: imp for imp in datos.get("impresoras", [])}
    
    mapa_costos = {i["nombre"]: (i["precio"] / i["unidades"]) for i in insumos if i.get("unidades", 0) > 0}
    costo_base = sum(mapa_costos.get(r["insumo"], 0.0) * r["cantidad"] for r in prod.get("receta", []))
    
    inf = prod.get("inflacion", prod.get("devaluacion", 0.0))
    costo_inf = costo_base * (1 + inf / 100.0)
    
    imp_obj = impresoras.get(prod.get("impresora", ""))
    pct_imp = imp_obj["porcentaje"] if imp_obj else prod.get("mantenimiento", 0.0)
    imp_pesos = costo_inf * (pct_imp / 100.0)
    
    if prod.get("modo_precio") == "fijo" and prod.get("precio_fijo", 0) > 0:
        precio_final = round(float(prod["precio_fijo"]), 0)
        gan_pesos = precio_final - costo_inf - imp_pesos
    else:
        pct_gan = prod.get("ganancia", 0.0)
        gan_pesos = costo_inf * (pct_gan / 100.0)
        precio_final = round(costo_inf + imp_pesos + gan_pesos, 0)
        
    return costo_base, costo_inf, imp_pesos, gan_pesos, precio_final


def calcular_envio(zona, datos_o_config):
    cfg = datos_o_config.get("config", datos_o_config) if isinstance(datos_o_config, dict) else {}
    nafta = cfg.get("precio_nafta", cfg.get("nafta", 0.0))
    if zona == "Menos de 5 cuadras":
        return round(nafta * cfg.get("litros_cerca", cfg.get("litros_5c", 0.0)), 0)
    elif zona == "Entre 1 km y 5 km":
        return round(nafta * cfg.get("litros_medio", cfg.get("litros_1a5k", 0.0)), 0)
    elif zona == "Zona Centro":
        return round(nafta * cfg.get("litros_centro", 0.0), 0)
    return 0.0

def filtrar_ventas(ventas, modo):
    ahora = datetime.now()
    res = []
    for v in reversed(ventas):
        try:
            f = datetime.strptime(v["fecha"][:10], "%d/%m/%Y")
        except Exception:
            res.append(v)
            continue
        if modo == "Hoy" and f.date() == ahora.date():
            res.append(v)
        elif modo == "Últimos 7 días" and f.date() >= (ahora - timedelta(days=7)).date():
            res.append(v)
        elif modo == "Este Mes" and f.month == ahora.month and f.year == ahora.year:
            res.append(v)
        elif modo == "Todas":
            res.append(v)
    return res
