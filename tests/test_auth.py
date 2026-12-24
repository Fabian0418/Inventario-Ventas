def test_login_correcto(client):
    r = client.post("/api/auth/login", data={"username": "admin", "password": "admin123"})
    assert r.status_code == 200
    datos = r.json()
    assert datos["token_type"] == "bearer" and datos["access_token"]
    assert datos["usuario"]["rol"] == "admin"


def test_login_con_password_incorrecta(client):
    r = client.post("/api/auth/login", data={"username": "admin", "password": "mala"})
    assert r.status_code == 401


def test_login_con_usuario_inexistente(client):
    r = client.post("/api/auth/login", data={"username": "nadie", "password": "admin123"})
    assert r.status_code == 401


def test_ruta_protegida_sin_token(client):
    assert client.get("/api/productos").status_code == 401


def test_token_falso(client):
    r = client.get("/api/productos", headers={"Authorization": "Bearer inventado"})
    assert r.status_code == 401


def test_vendedor_no_puede_crear_usuarios(client, vendedor):
    cuerpo = {"nombre": "Otro", "username": "otro", "password": "secreto1", "rol": "vendedor"}
    assert client.post("/api/usuarios", json=cuerpo, headers=vendedor).status_code == 403


def test_admin_crea_usuario_que_luego_puede_entrar(client, admin):
    cuerpo = {"nombre": "Pedro Ruiz", "username": "pedro", "password": "secreto1"}
    assert client.post("/api/usuarios", json=cuerpo, headers=admin).status_code == 201
    r = client.post("/api/auth/login", data={"username": "pedro", "password": "secreto1"})
    assert r.status_code == 200 and r.json()["usuario"]["rol"] == "vendedor"


def test_no_se_repite_el_nombre_de_usuario(client, admin):
    cuerpo = {"nombre": "Otro Admin", "username": "admin", "password": "secreto1"}
    assert client.post("/api/usuarios", json=cuerpo, headers=admin).status_code == 409