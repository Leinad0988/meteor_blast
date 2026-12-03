import os
import random
import json
import cv2
import numpy as np
from django.shortcuts import render, get_object_or_404
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_POST
from backend.models import Personaje, PersonajeSeleccionado, Bala, asteroide
from backend.generar_imagen.Jugador import Jugador
from django.templatetags.static import static

W = 1000
H = 500
PATH = os.getcwd()



def apuntar_asteroid(x_a, y_a, x_d, y_d, velocidad):
    dx = x_d - x_a
    dy = y_d - y_a
    if dx > 0:
        vx = velocidad
    else:
        if dx < 0:
            vx = -velocidad
        else:
            vx = 0
    if dy > 0:
        vy = velocidad
    else:
        if dy < 0:
            vy = -velocidad
        else:
            vy = 0
    if vx != 0 and vy != 0:
        vx = int(vx * 0.7)
        vy = int(vy * 0.7)
    return vx, vy


def spawn_asteroid(p_obj, x_obj, y_obj, imagen_ast=None):
    lado = random.choice(["arriba", "abajo", "izquierda", "derecha"])
    talla = random.randint(30, 50)
    velocidad = random.randint(9, 13)

    if lado == "arriba":
        x, y = random.randint(0, W - talla), -talla
    elif lado == "abajo":
        x, y = random.randint(0, W - talla), H
    elif lado == "izquierda":
        x, y = -talla, random.randint(0, H - talla)
    else:
        x, y = W, random.randint(0, H - talla)
    vx, vy = apuntar_asteroid(x + talla // 2, y + talla // 2, x_obj, y_obj, velocidad)
    asteroide.objects.create(
        Personaje=p_obj, x=x, y=y, talla=talla, vx=vx, vy=vy, imagen=imagen_ast
    )


def dibujar_imagen(lienzo, sprite, x, y, talla):
    if sprite is None:
        sprite = np.full((talla, talla, 3), 140, dtype=np.uint8)
    else:
        sprite = cv2.resize(sprite, (talla, talla))

    h_img, w_img = lienzo.shape[:2]
    x1 = max(0, int(x))
    y1 = max(0, int(y))
    x2 = min(w_img, int(x + talla))
    y2 = min(h_img, int(y + talla))

    if x1 >= x2 or y1 >= y2:
        return
    xx1 = x1 - int(x)
    yy1 = y1 - int(y)
    xx2 = xx1 + (x2 - x1)
    yy2 = yy1 + (y2 - y1)

    lienzo[y1:y2, x1:x2] = sprite[yy1:yy2, xx1:xx2]


astronautas = {
    1: "astronauta1.png",
    2: "astronauta2.png",
    3: "astronauta3.png",
}


def seleccion_personaje(request):
    personajes_db = Personaje.objects.all()
    personajes = []

    for p in personajes_db:
        selec = astronautas.get(p.id)
        if selec:
            img_url = static(selec)
        elif p.imagen:
            img_url = p.imagen.url
        else:
            img_url = static(f"personaje{p.id}.png")
        personajes.append({
            "id": p.id,
            "nombre": p.nombre,
            "imagen_url": img_url,
        })

    ps = PersonajeSeleccionado.objects.first()
    personaje_seleccionado = None
    if ps and ps.seleccionado:
        cel = astronautas.get(ps.seleccionado.id)
        if cel:
            cel_url = static(cel)
        elif ps.seleccionado.imagen:
            cel_url = ps.seleccionado.imagen.url
        else:
            cel_url = static(f"personaje{ps.seleccionado.id}.png")
        personaje_seleccionado = {
            "nombre": ps.seleccionado.nombre,
            "imagen_url": cel_url,
        }

    return render(request, "seleccion_personaje.html", {
        "personajes": personajes,
        "personaje_seleccionado": personaje_seleccionado,
    })

@require_POST
def seleccionar_personaje(request, id):
    personaje = get_object_or_404(Personaje, id=id)
    w_pers = int(W / 30) - 4
    h_pers = int(H / 15) - 4
    personaje.x = (W // 2) - (w_pers // 2)
    personaje.y = (H // 2) - (h_pers // 2)
    personaje.direccion = "w"
    personaje.save()

    asteroide.objects.filter(Personaje=personaje).delete()
    Bala.objects.filter(personaje=personaje).delete()

    recarga = {1: 10, 2: 20, 3: 15}
    request.session["estado"] = 3
    request.session["puntaje"] = 0
    request.session["vida extra"] = 0
    request.session["escudo"] = 0
    request.session["tiroX4"] = recarga.get(personaje.id, 15)
    request.session["traspasar"] = 0
    ps = PersonajeSeleccionado.objects.first()
    if ps:
        ps.seleccionado = personaje
        ps.save()
    else:
        PersonajeSeleccionado.objects.create(seleccionado=personaje)
    return JsonResponse({"id": personaje.id, "nombre": personaje.nombre})


def generar_imagen(request):
    ancho_celda = 30
    alto_celda = 15
    ps = PersonajeSeleccionado.objects.first()
    if not ps or not ps.seleccionado:
        return HttpResponse("No hay personaje seleccionado", status=400)

    p = ps.seleccionado
    pas_x = int(W / ancho_celda)
    pas_y = int(H / alto_celda)
    jugador = Jugador(p, velocidad=pas_x)
    clave = request.GET.get("tecla", "")
    w_pers = pas_x - 4
    h_pers = pas_y - 4

    Inicio = 3
    estado_inicial = 3
    puntos_por_asteroide = 10
    puntos_para_vida_extra = 100

    recarga = {
        1: 10,
        2: 20,
        3: 15,
    }
    limit_shield = 5
    limit_atravesar = 60
    recarga_act = recarga.get(p.id, 15)

    if request.GET.get("nuevo_juego") == "1":
        asteroide.objects.filter(Personaje=p).delete()
        Bala.objects.filter(personaje=p).delete()
        p.x = (W // 2) - (w_pers // 2)
        p.y = (H // 2) - (h_pers // 2)
        p.direccion = "w"
        p.save()
        request.session["estado"] = estado_inicial
        request.session["puntaje"] = 0
        request.session["vida extra"] = 0
        request.session["escudo"] = 0
        request.session["tiroX4"] = recarga_act
        request.session["traspasar"] = 0

    estado = request.session.get("estado", estado_inicial)
    puntaje = request.session.get("puntaje", 0)
    vida_extra = request.session.get("vida extra", 0)
    escudo = request.session.get("escudo", 0) if p.id == 2 else 0
    tiroX4 = request.session.get("tiroX4", recarga_act)
    traspasar = request.session.get("traspasar", 0) if p.id == 3 else 0

    if p.id == 3 and traspasar > 0 and estado > 0:
        traspasar -= 1

    if estado > 0 and clave == "n":
        if p.id == 1 and tiroX4 >= recarga[1]:
            cx = int(p.x + w_pers / 2)
            cy = int(p.y + h_pers / 2)
            for rafaga in ("w", "a", "s", "d"):
                Bala.objects.create(
                    personaje=p,
                    x=cx,
                    y=cy,
                    velocidad=50,
                    talla=4,
                    direccion=rafaga,
                )
            tiroX4 = 0
        elif p.id == 2 and escudo == 0 and tiroX4 >= recarga[2]:
            escudo = limit_shield
            tiroX4 = 0
        elif p.id == 3 and traspasar == 0 and tiroX4 >= recarga[3]:
            traspasar = limit_atravesar
            tiroX4 = 0

    if p.x is None or p.y is None:
        p.x = (W // 2) - (w_pers // 2)
        p.y = (H // 2) - (h_pers // 2)
        p.save()

    if estado > 0 and clave in ("w", "a", "s", "d"):
        nx, ny = jugador.movimiento_personaje(clave)
        p.x = max(0, min(W - w_pers, nx))
        p.y = max(0, min(H - h_pers, ny))
        p.direccion = clave
        p.save()

    naves_per = {
        1: {
            "w": "nave1_a.png",
            "a": "nave4_a.png",
            "s": "nave3_a.png",
            "d": "nave2_a.png",
        },
        2: {
            "w": "nave.png",
            "a": "nave4.png",
            "s": "nave3.png",
            "d": "nave2.png",
        },
        3: {
            "w": "nave1_b.png",
            "a": "nave4_b.png",
            "s": "nave3_b.png",
            "d": "nave2_b.png",
        },
    }
    sprites = {
        "w": "personaje1.png",
        "d": "personaje2.png",
        "s": "personaje3.png",
        "a": "personaje4.png",
    }
    sprites_personaje = naves_per.get(p.id, sprites)
    dir_actual = p.direccion if p.direccion in sprites_personaje else "w"
    ruta_sprite = os.path.join(PATH, "static", sprites_personaje[dir_actual])
    personaje = cv2.imread(ruta_sprite)
    if personaje is None:
        try:
            personaje = cv2.imread(PATH + p.imagen.url)
        except Exception:
            personaje = None
    if personaje is None:
        personaje = np.zeros((h_pers, w_pers, 3), dtype=np.uint8)
    else:
        personaje = cv2.resize(personaje, (w_pers, h_pers))

    sprite_asteroide = cv2.imread(os.path.join(PATH, "static", "asteroid.png"))
    img = np.zeros((H, W, 3), dtype=np.uint8)

    limite = 20
    pant = asteroide.objects.filter(Personaje=p).count()
    for a in range(max(0, limite - pant)):
        spawn_asteroid(p, p.x + w_pers // 2, p.y + h_pers // 2)

    if estado > 0 and clave == "b":
        dir_bala = p.direccion if p.direccion in ("w", "a", "s", "d") else "w"
        cx = int(p.x + (int((W / ancho_celda)) / 2))
        cy = int(p.y + (int((H / alto_celda)) / 2))
        if p.direccion == "d":
            cx += int(int((W / ancho_celda)) / 2)
        elif p.direccion == "a":
            cx -= int(int((W / ancho_celda)) / 2)
        elif p.direccion == "w":
            cy -= int(int((H / alto_celda)) / 2)
        elif p.direccion == "s":
            cy += int(int((H / alto_celda)) / 2)
        cv2.circle(img, (cx, cy), 3, (255, 0, 0))
        Bala.objects.create(
            personaje=p,
            x=cx,
            y=cy,
            velocidad=50,
            talla=3,
            direccion=dir_bala,
        )

    for b in Bala.objects.filter(personaje=p):
        if b.direccion == "d":
            b.x = b.x + b.velocidad
        elif b.direccion == "a":
            b.x = b.x - b.velocidad
        elif b.direccion == "w":
            b.y = b.y - b.velocidad
        elif b.direccion == "s":
            b.y = b.y + b.velocidad
        if b.x < 0 or b.x > W or b.y < 0 or b.y > H:
            b.delete()
            continue
        impact = False
        radio = max(4, b.talla)
        for ast in asteroide.objects.filter(Personaje=p):
            if jugador.hay_colision(b.x - radio, b.y - radio, radio * 2, radio * 2, ast.x, ast.y, ast.talla, ast.talla):
                ast.delete()
                b.delete()
                if estado > 0:
                    puntaje += puntos_por_asteroide
                    actual = (puntaje // puntos_para_vida_extra) * puntos_para_vida_extra
                    if actual > vida_extra:
                        estado += 1
                        vida_extra = actual
                    if p.id == 1 and tiroX4 < recarga[1]:
                        tiroX4 += 1
                    elif p.id == 2 and escudo == 0 and tiroX4 < recarga[2]:
                        tiroX4 += 1
                    elif p.id == 3 and traspasar == 0 and tiroX4 < recarga[3]:
                        tiroX4 += 1
                impact = True
                break
        if not impact:
            b.save()
            cv2.circle(img, (int(b.x), int(b.y)), radio, (255, 0, 0), -1)

    for ast in asteroide.objects.filter(Personaje=p):
        ast.x += ast.vx
        ast.y += ast.vy
        out = (
            ast.x + ast.talla < -40
            or ast.x > W + 40
            or ast.y + ast.talla < -40
            or ast.y > H + 40
        )
        if out:
            ast.delete()
            continue

        if estado > 0 and jugador.hay_colision(p.x, p.y, w_pers, h_pers, ast.x, ast.y, ast.talla, ast.talla):
            if p.id == 3 and traspasar > 0:
                ast.save()
                sprite_ac = sprite_asteroide
                if ast.imagen:
                    try:
                        load = cv2.imread(PATH + ast.imagen.url)
                        if load is not None:
                            sprite_ac = load
                    except Exception:
                        pass
                dibujar_imagen(img, sprite_ac, ast.x, ast.y, ast.talla)
                continue

            ast.delete()
            if p.id == 2 and escudo > 0:
                escudo -= 1
            else:
                estado -= 1
                if p.id == 2 and escudo == 0 and estado > 0 and tiroX4 < recarga[2]:
                    tiroX4 += 1
            continue

        ast.save()
        sprite_ac = sprite_asteroide
        if ast.imagen:
            try:
                load = cv2.imread(PATH + ast.imagen.url)
                if load is not None:
                    sprite_ac = load
            except Exception:
                pass
        dibujar_imagen(img, sprite_ac, ast.x, ast.y, ast.talla)

    if estado > 0:
        dibujar_imagen(img, personaje, p.x, p.y, max(w_pers, h_pers))
        centro_x = int(p.x + max(w_pers, h_pers) / 2)
        centro_y = int(p.y + max(w_pers, h_pers) / 2)
        radio_efecto = int(max(w_pers, h_pers) * 0.65)

        if p.id == 2 and escudo > 0:
            cv2.circle(img, (centro_x, centro_y), radio_efecto, (255, 220, 80), 2)
        elif p.id == 3 and traspasar > 0:
            cv2.circle(img, (centro_x, centro_y), radio_efecto, (255, 200, 100), 2)

    request.session["estado"] = estado
    request.session["puntaje"] = puntaje
    request.session["vida extra"] = vida_extra
    request.session["escudo"] = escudo
    request.session["tiroX4"] = tiroX4
    request.session["traspasar"] = traspasar

    texto_hud = f"Estado: {max(0, estado)}   Puntos: {puntaje}"
    if p.id == 2 and escudo > 0:
        texto_hud += f"   Escudo: {escudo}"
    elif p.id == 3 and traspasar > 0:
        texto_hud += f"   Traspaso: {traspasar}"
    elif tiroX4 >= recarga_act:
        texto_hud += "   Poder listo [n]"
    else:
        texto_hud += f"   Poder [n]: {tiroX4}/{recarga_act}"
    cv2.putText(
        img,
        texto_hud,
        (16, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.75,
        (240, 244, 255),
        2,
    )

    if estado <= 0:
        cv2.putText(
            img,
            "GAME OVER - Pulsa Reiniciar",
            (W // 2 - 210, H // 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.9,
            (80, 80, 255),
            2,
        )
    ok, buffer = cv2.imencode(".jpg", img)
    return HttpResponse(buffer.tobytes(), content_type="image/jpeg")


# --- ENDPOINT 4: Tablero de juego (Vista HTML) ---
def tablero(request):
    ps = PersonajeSeleccionado.objects.first()
    personaje_activo = None
    if ps and ps.seleccionado:
        p = ps.seleccionado
        w_pers = int(W / 30) - 4
        h_pers = int(H / 15) - 4
        p.x = (W // 2) - (w_pers // 2)
        p.y = (H // 2) - (h_pers // 2)
        p.direccion = "w"
        p.save()
        cel = astronautas.get(p.id)
        if cel:
            img_url = static(cel)
        elif p.imagen:
            img_url = p.imagen.url
        else:
            img_url = static(f"personaje{p.id}.png")

        personaje_activo = {
            "id": p.id,
            "nombre": p.nombre,
            "imagen_url": img_url,
        }
    return render(request, "tablero.html", {
        "personaje_activo": personaje_activo,
        "personaje_seleccionado": personaje_activo,
    })