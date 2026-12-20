from supabase import create_client
from motor import cargar_datos

SUPABASE_URL = "https://" + "lrelygdklsxgawacxrbc" + ".supabase.co"
SUPABASE_KEY = "sb_publishable_WepmfOwp-6DmnDK1oymoGA_u-Tpzx4_"

def obtener_cliente(token=None):
    cliente = create_client(SUPABASE_URL, SUPABASE_KEY)
    if token:
        cliente.postgrest.auth(token)
    return cliente

def iniciar_sesion_web(email, password):
    cliente = obtener_cliente()
    res = cliente.auth.sign_in_with_password({"email": email, "password": password})
    return res.user, res.session.access_token, res.session.refresh_token

def registrar_usuario_web(email, password):
    cliente = obtener_cliente()
    res = cliente.auth.sign_up({"email": email, "password": password})
    token = res.session.access_token if res.session else None
    rtoken = res.session.refresh_token if res.session else None
    return res.user, token, rtoken

def renovar_sesion_web(refresh_token):
    cliente = obtener_cliente()
    res = cliente.auth.refresh_session(refresh_token)
    return res.session.access_token, res.session.refresh_token

def cargar_datos_usuario(user_id, email, token):
    cliente = obtener_cliente(token)
    resp = cliente.table("datos_usuarios").select("contenido").eq("user_id", user_id).execute()
    if resp.data and len(resp.data) > 0:
        datos = resp.data[0]["contenido"]
        base = cargar_datos()
        for k, v in base.items():
            datos.setdefault(k, v)
        return datos
    datos_nuevos = cargar_datos()
    guardar_datos_usuario(user_id, email, token, None, datos_nuevos)
    return datos_nuevos

def guardar_datos_usuario(user_id, email, token, refresh_token, datos):
    payload = {"user_id": user_id, "email": email, "contenido": datos}
    try:
        cliente = obtener_cliente(token)
        cliente.table("datos_usuarios").upsert(payload).execute()
        return token, refresh_token
    except Exception:
        if refresh_token:
            nuevo_tok, nuevo_rtok = renovar_sesion_web(refresh_token)
            cliente2 = obtener_cliente(nuevo_tok)
            cliente2.table("datos_usuarios").upsert(payload).execute()
            return nuevo_tok, nuevo_rtok
        raise
