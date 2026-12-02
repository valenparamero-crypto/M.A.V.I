import cv2
import numpy as np
import time
import json
import os
import queue
import threading
import logging
import argparse
from smbus2 import SMBus, i2c_msg
from picamera2 import Picamera2
from flask import Flask, Response, request, jsonify

# =====================================================================
#  M.A.V.I. V25 - TAG 7 NUEVO: RECTO HASTA LA ROJA HORIZONTAL Y GIRA HASTA VERLA VERTICAL
#   1. Sigue el carril CENTRADO entre la linea azul (izq) y la roja (der).
#   2. Lee las ordenes AprilTag EN MARCHA (sin detenerse):
#        sin carga -> tags 12/13 (ir a carga)
#        cargado   -> tags 8..11 (ir a descarga)
#   3. Gira a la izquierda en los cruces (tag 7 siempre, tag 6 si va a desc. 3 o 4)
#      con la misma secuencia de la V10 (tag 7: hasta la linea roja perpendicular).
#   4. Las ESTACIONES se manejan SOLO con el IR (la ESP32 frena al ver el faro
#      y pregunta con los pulsos del destino: 8 = NO sigue, 9 = SI espera el FIN).
# =====================================================================

# =====================================================================
# 1. COMUNICACION I2C CON LA ESP32-S3
# =====================================================================
DIRECCION_ESP32 = 0x08
NUMERO_BUS = 1
ARCHIVO_CALIBRACION = "/home/mavi/calibracion_mavi.json"
DIR_QUIETO = 0

# La ESP32 responde SIEMPRE la misma trama de 13 bytes (telemetria + IR):
#   0xA7, estado, rpm_izq, rpm_der, dist_hi, dist_lo,
#   ir_activo, estado_ir, evento, pulsos_enviados, pwm_izq, pwm_der, checksum
# Como esclava I2C, la ESP32 deja una respuesta en fila por cada orden que
# recibe. Por eso se leen 8 tramas de una vez y se usa la ULTIMA valida.
LARGO_TRAMA = 13
MARCA_TRAMA = 0xA7
BYTES_LECTURA = LARGO_TRAMA * 8

ESTADOS_ESP32 = {0: "SIN_CONEX", 1: "QUIETO", 2: "MOVIENDO", 3: "PARO_EMERG"}


class GestorI2C:
    """Todo el trafico I2C pasa por aqui, con un candado para no cruzar mensajes."""

    def __init__(self):
        self.lock = threading.Lock()
        self.bus = None
        self.ultimas_vel = (None, None)
        self.t_ultimo_envio = 0.0
        self.t_ultima_lectura = 0.0
        self.t_ultima_valida = 0.0
        self.ultima_trama = None
        self.lecturas_malas = 0
        self.telemetria = {"estado": 1, "rpm_izq": 0, "rpm_der": 0, "dist_mm": 9999}
        self._conectar()

    def _conectar(self):
        try:
            if self.bus is not None:
                self.bus.close()
            self.bus = SMBus(NUMERO_BUS)
        except Exception:
            self.bus = None

    def enviar_trama(self, bytes_datos, max_reintentos=2):
        checksum = sum(bytes_datos) & 0xFF
        registro = bytes_datos[0]
        payload = bytes_datos[1:] + [checksum]
        with self.lock:
            for _ in range(max_reintentos):
                try:
                    if self.bus is None:
                        self._conectar()
                    self.bus.write_i2c_block_data(DIRECCION_ESP32, registro, payload)
                    self.t_ultimo_envio = time.monotonic()
                    return True
                except Exception:
                    self._conectar()
                    time.sleep(0.003)
        return False

    def enviar_velocidades(self, vel_izq, vel_der, forzar=False):
        ahora = time.monotonic()
        b = params["balance_motores"] / 100.0
        vi_f = vel_izq * (1.0 + b)
        vd_f = vel_der * (1.0 - b)
        # Si una rueda pasa de 100 %, se bajan las dos en la misma proporcion
        mayor = max(abs(vi_f), abs(vd_f))
        if mayor > 100.0:
            vi_f *= 100.0 / mayor
            vd_f *= 100.0 / mayor
        vi = int(np.clip(round(vi_f), -100, 100))
        vd = int(np.clip(round(vd_f), -100, 100))

        if not forzar and (vi, vd) == self.ultimas_vel and (ahora - self.t_ultimo_envio) < 0.15:
            return
        if not forzar and (ahora - self.t_ultimo_envio) < 0.045 and (vi, vd) != (0, 0):
            return
        if self.enviar_trama([3, vi & 0xFF, vd & 0xFF]):
            self.ultimas_vel = (vi, vd)

    def frenar(self):
        self.enviar_velocidades(0, 0, forzar=True)
        self.enviar_trama([2, DIR_QUIETO])

    def telemetria_fresca(self, ahora, max_edad=0.5):
        """True si la ESP32 respondio bien hace menos de max_edad segundos."""
        return (ahora - self.t_ultima_valida) < max_edad

    @staticmethod
    def _ultima_trama_valida(datos):
        """Busca de atras hacia adelante la trama valida mas reciente."""
        for i in range(len(datos) - LARGO_TRAMA, -1, -1):
            t = datos[i:i + LARGO_TRAMA]
            if (t[0] == MARCA_TRAMA and (sum(t[:-1]) & 0xFF) == t[-1]
                    and t[1] <= 3 and t[6] <= 1 and t[7] <= 8):
                return t
        return None

    def leer_estado(self, ahora):
        """Lee la trama de la ESP32 (max. 10 Hz) y la guarda."""
        if ahora - self.t_ultima_lectura < 0.1:
            return self.ultima_trama
        self.t_ultima_lectura = ahora
        d = None
        with self.lock:
            try:
                if self.bus is None:
                    self._conectar()
                lectura = i2c_msg.read(DIRECCION_ESP32, BYTES_LECTURA)
                self.bus.i2c_rdwr(lectura)
                d = self._ultima_trama_valida(list(lectura))
            except Exception:
                self._conectar()
        if d is not None:
            self.ultima_trama = d
            self.t_ultima_valida = ahora
            self.telemetria = {"estado": d[1], "rpm_izq": d[2], "rpm_der": d[3],
                               "dist_mm": (d[4] << 8) | d[5]}
        else:
            self.lecturas_malas += 1
        return self.ultima_trama


i2c = GestorI2C()

# =====================================================================
# 2. PARAMETROS CALIBRABLES EN VIVO
# =====================================================================
PUERTO_WEB = 5000
TIEMPO_SIN_WEB = 5.0
ANCHO_CAM = 640
ALTO_CAM = 360

PARAMS_DEFAULT = {
    # --- Velocidad y centrado (PID) ---
    "vel_base": 60.0,       # % de avance en recta
    "vel_manual": 65.0,
    "kp": 61.0,             # Giro proporcional al error de centrado
    "ki_centro": 12.0,      # Corrige el error que se queda fijo (el robot "corrido")
    "kd": 5.0,              # Amortigua el zigzag
    "balance_motores": 5.0,  # + = mas fuerza a la rueda izquierda
    "fraccion_roi": 0.4,    # Desde que altura de la imagen se buscan las lineas
    # --- Color azul (por defecto, los mismos valores fijos de antes) ---
    "azul_s_min": 125.0,
    "azul_v_min": 50.0,
    # --- Color rojo ---
    "rojo_h": 12.0,
    "rojo_s_min": 120.0,
    "rojo_v_min": 90.0,
    # --- AprilTags de orden ---
    "tam_orden": 15.0,      # Tamano minimo (px) para aceptar un tag de orden
    # --- Cruces: tag 7 (siempre) y tag 6 (si va a descarga 3 o 4) [igual que la V10] ---
    "tam_tag_cruce": 22.0,  # A 90 cm el tag 7 mide ~23 px
    "espera_giro": 0.25,    # Tag 6: s avanzando (siguiendo pista) antes de girar
    # --- [V25] Tag 7 NUEVO: recto hasta la roja horizontal y girar hasta verla vertical ---
    "t7_altura_roja": 0.75,  # Que tan abajo (cerca) debe estar la roja horizontal para empezar a girar
    "t7_avance_extra": 0.3,  # [V28] s que sigue de largo DESPUES de llegar a la roja (para acercarse mas)
    "t7_sens_rojo": 20.0,    # [V31] Sensibilidad EXTRA al rojo, SOLO durante el tag 7 (0 = igual que siempre)
    "t7_fuerza": 45.0,       # [V29] Que tanto dobla para seguir la roja hacia la izquierda
    "t7_giro_max": 25.0,     # [V29] Maximo de diferencia entre ruedas (%): mas bajo = curva mas suave
    "vel_giro_90": 45.0,    # % de cada rueda al girar sobre su eje
    "t_giro_90": 0.60,      # s girando (calibrar con "Probar giro 90")
    "vel_buscar": 40.0,     # % al avanzar en el cruce
    "t_max_buscar": 2.0,    # s maximos buscando el carril nuevo
    # --- [V16] Laser VL53L1X: frena si hay algo al frente ---
    "laser_activo": 1,
    "laser_freno_mm": 150.0,   # Frena a 15 cm
    # --- Obstaculos con camara ---
    "obst_activo": 1,
    "obst_sens": 50.0,
    "obst_area": 600.0,
    "obst_dist": 0.75,
    "obst_ancho": 0.5,
}

params = PARAMS_DEFAULT.copy()
if os.path.exists(ARCHIVO_CALIBRACION):
    try:
        with open(ARCHIVO_CALIBRACION, "r") as f:
            for k, v in json.load(f).items():
                if k in params:          # Las claves viejas que ya no existen se ignoran
                    params[k] = float(v)
    except Exception:
        pass
# (V10) Si quedo guardado un valor viejo menor a 0.65, se usa 0.82

# =====================================================================
# 3. VISION: CENTRO DEL CARRIL ENTRE LAS DOS LINEAS
# =====================================================================
NUM_BANDAS = 8
AREA_MIN_BANDA = 6
ANCHO_MAX_LINEA = 80
MIN_BANDAS_LINEA = 2
FRAMES_PERDIDA_MAX = 8

HSV_AZUL_LO = np.array([98, 125, 50], dtype=np.uint8)
HSV_AZUL_HI = np.array([122, 255, 255], dtype=np.uint8)
KERNEL = np.ones((3, 3), np.uint8)
KERNEL_HORIZ = np.ones((3, 9), np.uint8)
# Ancho del carril por banda: solo se usa en los cruces, cuando se ignora la roja
ancho_carril_banda = [ANCHO_CAM * (0.35 + 0.40 * i / (NUM_BANDAS - 1)) for i in range(NUM_BANDAS)]
centro_previo = ANCHO_CAM * 0.5


def candidatos_x(mascara_banda, estricto=False):
    n, _, stats, cents = cv2.connectedComponentsWithStats(mascara_banda, connectivity=8)
    alto_banda = mascara_banda.shape[0]
    xs = []
    for j in range(1, n):
        w = stats[j, cv2.CC_STAT_WIDTH]
        h = stats[j, cv2.CC_STAT_HEIGHT]
        area = stats[j, cv2.CC_STAT_AREA]
        if area < AREA_MIN_BANDA:
            continue
        if estricto:
            # [V10, solo en cruces] Ignora manchas anchas y lineas horizontales
            # (la azul o la roja atravesadas en el cruce)
            if w > ANCHO_MAX_LINEA or (w > 45 and w > 2.2 * h):
                continue
        elif w > ANCHO_MAX_LINEA and h >= 0.8 * alto_banda and area > 0.6 * w * h:
            continue    # Mancha ancha y llena: no es una linea
        xs.append(float(cents[j][0]))
    return xs


def reiniciar_vision():
    global centro_previo
    centro_previo = ANCHO_CAM * 0.5


def detectar_carril(frame, ignorar_roja_cruce=False, modo_cruce=False):
    """
    Divide la parte baja de la imagen en 8 bandas. En cada banda busca la linea
    AZUL a la izquierda y la ROJA a la derecha; el centro del carril es el punto
    medio entre las dos. El error es cuanto se aleja ese centro del centro de la
    imagen (-1 = todo a la izquierda, +1 = todo a la derecha).
    Si en ninguna banda ve las dos lineas (curvas), usa la linea que si ve y el
    ancho del carril aprendido (puntos naranja en el video).
    Devuelve error_pos = None si no ve ninguna linea.
    [V10] Durante un cruce (modo_cruce) se usa la vision de la V10: filtro
    estricto de lineas y, si solo ve una linea, estima el centro con el ancho
    del carril. Con ignorar_roja_cruce se ignora la roja (se sigue la azul).
    """
    global centro_previo
    alto, ancho = frame.shape[:2]
    y0 = int(alto * np.clip(params["fraccion_roi"], 0.25, 0.75))
    roi = cv2.GaussianBlur(frame[y0:alto, :], (3, 3), 0)
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

    lo_azul = np.array([98, int(np.clip(params["azul_s_min"], 0, 255)),
                        int(np.clip(params["azul_v_min"], 0, 255))], dtype=np.uint8)
    mask_azul = cv2.inRange(hsv, lo_azul, HSV_AZUL_HI)
    h = int(np.clip(params["rojo_h"], 1, 30))
    s = int(np.clip(params["rojo_s_min"], 0, 255))
    v = int(np.clip(params["rojo_v_min"], 0, 255))
    mask_roja = cv2.bitwise_or(
        cv2.inRange(hsv, np.array([0, s, v], np.uint8), np.array([h, 255, 255], np.uint8)),
        cv2.inRange(hsv, np.array([180 - h, s, v], np.uint8), np.array([180, 255, 255], np.uint8)))
    mask_azul = cv2.morphologyEx(mask_azul, cv2.MORPH_CLOSE, KERNEL)
    mask_roja = cv2.morphologyEx(mask_roja, cv2.MORPH_CLOSE, KERNEL)

    alto_roi = hsv.shape[0]
    puntos = [None] * NUM_BANDAS
    ref = centro_previo
    azul_cerca = 0

    for i in reversed(range(NUM_BANDAS)):           # De abajo (cerca) hacia arriba
        ya = i * alto_roi // NUM_BANDAS
        yb = (i + 1) * alto_roi // NUM_BANDAS
        izq = [x for x in candidatos_x(mask_azul[ya:yb, :], modo_cruce) if x < ref]
        der = [x for x in candidatos_x(mask_roja[ya:yb, :], modo_cruce) if x > ref]
        xa = max(izq) if izq else None             # Azul mas cercana al centro
        xr = min(der) if der else None             # Roja mas cercana al centro
        if xa is not None and i >= 3:
            azul_cerca += 1                        # Azul en las bandas bajas (para el cruce)

        medio, estimado, respaldo = None, False, None
        if not modo_cruce:
            # Normal: con las dos lineas
            if xa is not None and xr is not None and 0.15 * ancho < (xr - xa) < 0.95 * ancho:
                medio = (xa + xr) * 0.5
                ancho_carril_banda[i] = 0.85 * ancho_carril_banda[i] + 0.15 * (xr - xa)
            # [V14] Respaldo para curvas: si solo se ve una linea, centro estimado con el
            # ancho del carril aprendido. Solo se usa si en TODA la imagen no hay
            # ninguna banda con las dos lineas.
            elif xa is not None:
                respaldo = xa + ancho_carril_banda[i] * 0.5
            elif xr is not None:
                respaldo = xr - ancho_carril_banda[i] * 0.5
        else:
            # [V10] Cruce: dos lineas, o una sola + ancho del carril
            xr_c = None if ignorar_roja_cruce else xr
            if xa is not None and xr_c is not None:
                medio = (xa + xr_c) * 0.5
                if 0.15 * ancho < (xr_c - xa) < 0.95 * ancho:
                    ancho_carril_banda[i] = 0.85 * ancho_carril_banda[i] + 0.15 * (xr_c - xa)
            elif xa is not None:
                medio = xa + ancho_carril_banda[i] * 0.5
                estimado = True
            elif xr_c is not None:
                medio = xr_c - ancho_carril_banda[i] * 0.5
                estimado = True
        if medio is not None:
            ref = medio
        puntos[i] = {"y": y0 + (ya + yb) // 2, "azul": xa, "rojo": xr,
                     "medio": medio, "estimado": estimado, "respaldo": respaldo}

    validos = [(i, p["medio"]) for i, p in enumerate(puntos) if p["medio"] is not None]
    if not validos and not modo_cruce:
        # [V14] Curva: ninguna banda con las dos lineas -> usa la linea que si ve
        for i, p in enumerate(puntos):
            if p["respaldo"] is not None:
                p["medio"], p["estimado"] = p["respaldo"], True
        validos = [(i, p["medio"]) for i, p in enumerate(puntos) if p["medio"] is not None]
    centro_previo = validos[-1][1] if validos else ancho * 0.5

    ve_azul = sum(p["azul"] is not None for p in puntos) >= MIN_BANDAS_LINEA
    ve_roja = (sum(p["rojo"] is not None for p in puntos) >= MIN_BANDAS_LINEA
               and not ignorar_roja_cruce)
    situacion = ("AMBAS" if ve_azul and ve_roja else "SOLO_AZUL" if ve_azul
                 else "SOLO_ROJA" if ve_roja else "NINGUNA")

    if not validos:
        return puntos, situacion, None, mask_azul, mask_roja, y0, azul_cerca

    # Las bandas de abajo (mas cerca del robot) pesan mas
    suma_x, suma_w = 0.0, 0.0
    for idx, cx in validos:
        peso = 1.0 + (idx / (NUM_BANDAS - 1)) * 1.5
        suma_x += cx * peso
        suma_w += peso
    error_pos = ((suma_x / suma_w) - ancho * 0.5) / (ancho * 0.5)
    return puntos, situacion, float(error_pos), mask_azul, mask_roja, y0, azul_cerca


def mascara_roja_t7(frame, y0):
    """
    [V31] Mascara roja un POCO mas sensible, usada SOLO en el tag 7 (el
    seguimiento normal sigue con su mascara de siempre). Baja un poco la
    intensidad y el brillo minimos segun el slider t7_sens_rojo. El TONO no se
    toca (abrirlo confunde naranjas y madera). Quita puntitos y une huecos.
    """
    sens = float(np.clip(params["t7_sens_rojo"], 0, 60))
    hsv = cv2.cvtColor(frame[y0:, :], cv2.COLOR_BGR2HSV)
    h = int(np.clip(params["rojo_h"], 1, 30))
    s_ = int(np.clip(params["rojo_s_min"] - sens, 40, 255))
    v_ = int(np.clip(params["rojo_v_min"] - sens * 0.8, 30, 255))
    m = cv2.bitwise_or(
        cv2.inRange(hsv, np.array([0, s_, v_], np.uint8), np.array([h, 255, 255], np.uint8)),
        cv2.inRange(hsv, np.array([180 - h, s_, v_], np.uint8), np.array([180, 255, 255], np.uint8)))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, KERNEL)        # Fuera puntitos sueltos
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, KERNEL_5_T7)  # Une huecos de la linea
    return m


KERNEL_5_T7 = np.ones((5, 5), np.uint8)
KERNEL_UNIR_T7 = np.ones((3, 31), np.uint8)   # Une huecos de hasta ~30 px hacia los lados
T7_ANG_HORIZ = 35.0   # [V31] grados: hasta aqui la roja cuenta como "horizontal" (antes 25)


def detectar_lineas_rojas(mask_roja, y0, ancho):
    """
    [V31] Para el tag 7.
     - horizontal: roja acostada (hasta T7_ANG_HORIZ grados, no tiene que ser
       perfecta) que cruza por delante del centro. La inclinacion se mide
       COLUMNA por COLUMNA, asi un pedazo de la roja parada pegado en la
       esquina (la "L") no la daña. La mas cercana.
     - guia: punto promedio de todo el rojo (lo de abajo pesa mas). Con la roja
       acostada al frente queda al centro/izquierda -> dobla a la izquierda;
       cuando la roja queda parada a la derecha vuelve a su sitio -> va derecho.
    """
    alto_roi = mask_roja.shape[0]
    ys, xs = np.nonzero(mask_roja)
    guia = None
    if len(xs) >= 150:
        w = 1.0 + 2.0 * ys / float(max(1, alto_roi))
        guia = {"x": float(np.sum(xs * w) / np.sum(w)),
                "y": int(y0 + np.sum(ys * w) / np.sum(w))}
    # Une pedazos de una roja acostada que la camara ve cortada (solo hacia los lados)
    unida = cv2.morphologyEx(mask_roja, cv2.MORPH_CLOSE, KERNEL_UNIR_T7)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(unida, connectivity=8)
    horizontal = None
    for j in range(1, n):
        area = int(stats[j, cv2.CC_STAT_AREA])
        if area < 200:
            continue
        x, y = int(stats[j, cv2.CC_STAT_LEFT]), int(stats[j, cv2.CC_STAT_TOP])
        w_, h = int(stats[j, cv2.CC_STAT_WIDTH]), int(stats[j, cv2.CC_STAT_HEIGHT])
        if not (w_ >= 0.20 * ancho and x <= 0.47 * ancho and x + w_ >= 0.50 * ancho):
            continue
        # Por cada columna: la parte MAS BAJA (cercana) de esa mancha
        sub = labels[y:y + h, x:x + w_] == j
        tiene = sub.any(axis=0)
        cols = np.nonzero(tiene)[0]
        if len(cols) < 0.20 * ancho:
            continue
        y_bajo = (h - 1 - np.argmax(sub[::-1, :], axis=0))[cols].astype(np.float32)
        m, c = np.polyfit(cols.astype(np.float32), y_bajo, 1)
        resid = np.abs(y_bajo - (m * cols + c))
        ok = resid <= max(6.0, 2.0 * float(np.median(resid)))   # Ignora columnas de la "L"
        if ok.sum() >= 0.6 * len(cols):
            m, c = np.polyfit(cols[ok].astype(np.float32), y_bajo[ok], 1)
        ang = float(np.degrees(np.arctan(abs(m))))
        if ang <= T7_ANG_HORIZ:
            xc = float(np.clip(ancho * 0.5 - x, 0, w_ - 1))     # Altura justo al centro
            y_centro = y + m * xc + c
            cand = {"x": x, "y": y0 + y, "w": w_, "h": h, "ang": ang,
                    "y_rel": float(np.clip(y_centro / float(max(1, alto_roi)), 0, 1))}
            if horizontal is None or cand["y_rel"] > horizontal["y_rel"]:
                horizontal = cand
    return {"horizontal": horizontal, "guia": guia}


# =====================================================================
# 4. CONTROL PID DEL CENTRADO
# =====================================================================
LIMITE_INTEGRAL = 25.0   # % maximo de giro que puede aportar la parte I


class ControladorCentro:
    """
    giro = Kp*error + Ki*integral(error) + Kd*derivada(error)
     - P: gira en proporcion a lo descentrado que esta.
     - I: si el robot se queda corrido hacia un lado (por ejemplo una rueda
          mas fuerte), la integral va creciendo hasta llevarlo al centro.
          Tiene limite (anti-windup) para que no se dispare.
     - D: frena el zigzag.
    Si en una foto no ve las dos lineas, repite la ultima correccion a media
    velocidad; si pasan FRAMES_PERDIDA_MAX fotos asi, se detiene.
    """

    def __init__(self):
        self.reset()

    def reset(self):
        self.integral = 0.0
        self.error_previo = None
        self.derivada = 0.0
        self.t_previo = time.monotonic()
        self.frames_sin_centro = 0
        self.ultimo_error = 0.0
        self.ultimo_giro = 0.0
        reiniciar_vision()

    def calcular(self, error):
        """Devuelve (vel_izq, vel_der, error, perdido)."""
        ahora = time.monotonic()
        dt = float(np.clip(ahora - self.t_previo, 0.005, 0.2))
        self.t_previo = ahora
        vel = params["vel_base"]

        if error is None:
            self.frames_sin_centro += 1
            if self.frames_sin_centro >= FRAMES_PERDIDA_MAX:
                self.integral = 0.0
                reiniciar_vision()
                return 0.0, 0.0, 0.0, True
            vel *= 0.5                                # Sin centro: despacio y con el ultimo giro
            g = float(np.clip(self.ultimo_giro, -vel, vel))
            return vel + g, vel - g, self.ultimo_error, False

        self.frames_sin_centro = 0
        self.ultimo_error = error

        ki = params["ki_centro"]
        if ki > 0:
            lim = LIMITE_INTEGRAL / ki
            self.integral = float(np.clip(self.integral + error * dt, -lim, lim))
        else:
            self.integral = 0.0

        if self.error_previo is None:
            self.error_previo = error
        self.derivada = 0.6 * self.derivada + 0.4 * (error - self.error_previo) / dt
        self.error_previo = error

        giro = params["kp"] * error + ki * self.integral + params["kd"] * self.derivada
        self.ultimo_giro = giro
        vi, vd = vel + giro, vel - giro
        mayor = max(abs(vi), abs(vd))
        if mayor > 100.0:                             # Conserva TODO el giro pedido
            vi *= 100.0 / mayor
            vd *= 100.0 / mayor
        return float(vi), float(vd), error, False


pid = ControladorCentro()


# =====================================================================
# 5. APRILTAGS Y ORDENES (se leen en marcha, sin detenerse)
# =====================================================================
NOMBRES_TAGS = {
    0: "Estacion de carga 1",    1: "Estacion de carga 2",
    2: "Estacion de descarga 1", 3: "Estacion de descarga 2",
    4: "Estacion de descarga 3", 5: "Estacion de descarga 4",
    6: "Descarga 3 y 4 a la izq", 7: "Giro obligatorio izq",
    8: "Ir a descarga 1",        9: "Ir a descarga 2",
    10: "Ir a descarga 3",       11: "Ir a descarga 4",
    12: "Ir a carga 2",          13: "Ir a carga 1",
}
MAPA_ORDENES = {13: 0, 12: 1, 8: 2, 9: 3, 10: 4, 11: 5}   # tag de orden -> estacion
TAGS_ESTACION = (0, 1, 2, 3, 4, 5)
TAGS_ORDEN_CARGA = (12, 13)
TAGS_ORDEN_DESCARGA = (8, 9, 10, 11)
TIEMPO_CONFIRMAR_ORDEN = 0.25   # s viendo el MISMO tag para aceptarlo


def crear_detector_tags():
    if not hasattr(cv2, "aruco"):
        return None
    dic = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
    if hasattr(cv2.aruco, "ArucoDetector"):
        det = cv2.aruco.ArucoDetector(dic, cv2.aruco.DetectorParameters())
        return lambda gris: det.detectMarkers(gris)
    parametros = cv2.aruco.DetectorParameters_create()
    return lambda gris: cv2.aruco.detectMarkers(gris, dic, parameters=parametros)


detector_tags = crear_detector_tags()


def detectar_tags(frame):
    if detector_tags is None:
        return []
    esquinas, ids, _ = detector_tags(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    tags = []
    if ids is None:
        return tags
    for esq, id_tag in zip(esquinas, ids.flatten()):
        pts = esq.reshape(4, 2)
        lado = float(np.mean([np.linalg.norm(pts[k] - pts[(k + 1) % 4]) for k in range(4)]))
        tags.append({"id": int(id_tag), "pts": pts, "centro": pts.mean(axis=0), "lado": lado})
    return tags


class GestorOrdenes:
    """
    Guarda A QUE ESTACION va el robot.
     - Sin carga: acepta solo ordenes de carga (tags 12 y 13).
     - Cargado:   acepta solo ordenes de descarga (tags 8 a 11).
     - Mientras tenga destino, ignora otras ordenes.
     - Cuando la estacion destino termina (FIN por IR), queda sin destino y
       cambia entre "sin carga" y "cargado".
    """

    def __init__(self):
        self.destino = None
        self.cargado = False
        self.cand = None
        self.t_cand = 0.0
        self.t_cand_visto = 0.0
        self.texto_tag = "TAG: ---"
        self.t_visto = 0.0

    def actualizar(self, tags, ahora):
        if tags:
            t = max(tags, key=lambda d: d["lado"])
            self.texto_tag = f"TAG {t['id']}: {NOMBRES_TAGS.get(t['id'], 'desc')} ({t['lado']:.0f}px)"
            self.t_visto = ahora
        elif ahora - self.t_visto > 1.0:
            self.texto_tag = "TAG: ---"

        if self.destino is not None:
            self.cand = None
            return
        validas = TAGS_ORDEN_DESCARGA if self.cargado else TAGS_ORDEN_CARGA
        vis = [t for t in tags if t["id"] in validas and t["lado"] >= params["tam_orden"]]
        if not vis:
            if ahora - self.t_cand_visto > 0.3:      # Tolera fotos sueltas sin el tag
                self.cand = None
            return
        t = max(vis, key=lambda d: d["lado"])
        self.t_cand_visto = ahora
        if t["id"] != self.cand:
            self.cand, self.t_cand = t["id"], ahora
        elif ahora - self.t_cand >= TIEMPO_CONFIRMAR_ORDEN:
            self.fijar(MAPA_ORDENES[t["id"]], f"AprilTag {t['id']}")

    def fijar(self, destino, origen):
        self.destino = destino
        self.cand = None
        p = PULSOS_ESTACION[destino]
        print(f"[ORDEN] ({origen}) Ir a {NOMBRES_TAGS[destino]} -> preguntara con {p} pulsos")

    def llegada(self, estacion):
        """La estacion destino termino (FIN por IR)."""
        self.cargado = estacion in (0, 1)
        self.destino = None
        print(f"[ORDEN] Termino en {NOMBRES_TAGS[estacion]} -> "
              + ("cargado, esperando orden de DESCARGA (tags 8-11)" if self.cargado
                 else "descargado, esperando orden de CARGA (tags 12-13)"))

    def orden_web(self, id_orden):
        """Botones de la pagina: simulan haber leido un tag de orden."""
        if id_orden == -1:
            self.destino = None
            self.cargado = False
            self.cand = None
            print("[ORDEN] Reiniciada: sin destino, esperando orden de CARGA")
        elif id_orden in MAPA_ORDENES:
            self.cargado = id_orden in TAGS_ORDEN_DESCARGA
            self.fijar(MAPA_ORDENES[id_orden], f"boton Tag {id_orden}")

    def texto(self):
        if self.destino is not None:
            p = PULSOS_ESTACION[self.destino]
            return f"DESTINO: {NOMBRES_TAGS[self.destino]} ({p} pulsos)"
        if self.cargado:
            return "DESTINO: ninguno (cargado, esperando tag 8-11)"
        return "DESTINO: ninguno (esperando tag 12-13)"


gestor_ordenes = GestorOrdenes()

# =====================================================================
# 6. IR: ENLACE CON LAS ESTACIONES A TRAVES DE LA ESP32-S3
# =====================================================================
# La ESP32 vigila el receptor IR y FRENA SOLA apenas ve el faro de una
# estacion. La Raspberry decide que preguntar:
#   - Con destino: pide destino + 2 pulsos (Carga 1 = 2 ... Descarga 4 = 7).
#   - Sin destino, o en manual: le dice que pase de largo.
# Registros: 0x30 pedir pulsos | 0x32 seguir | 0x33 activar IR
PULSOS_ESTACION = {0: 2, 1: 3, 2: 4, 3: 5, 4: 6, 5: 7}
NOMBRES_PULSOS = {2: "CARGA 1", 3: "CARGA 2", 4: "DESCARGA 1",
                  5: "DESCARGA 2", 6: "DESCARGA 3", 7: "DESCARGA 4"}


class EnlaceIR:
    NOMBRES = ["LIBRE", "FARO", "TRANSMITIENDO", "RESPUESTA", "NO",
               "ESPERA_FIN", "FIN", "FALLO", "SALIDA"]

    def __init__(self):
        self.activo = False
        self.estado = "LIBRE"
        self.ultimo = 0.0
        self.t_lectura = 0.0
        self.t_reactivar = 0.0
        self.t_aviso = 0.0
        self.id_actual = None
        self.codigo = 0
        self.pwm = (0, 0)
        self.bloqueado = False
        self.motivo = ""
        self._limpiar()

    def _limpiar(self):
        self.evento = None
        self.destino = None
        self.pasando = False
        self.solicitado = False
        self.terminado = False
        self.t_faro = 0.0
        self.t_solicitud = 0.0
        self.t_ack = 0.0

    def abrir(self):
        if not i2c.enviar_trama([0x33, 1]):
            raise RuntimeError("No se pudo activar el IR en la ESP32 (revisar el cable I2C)")
        self.activo = True
        self.ultimo = time.monotonic()
        print("[IR] Activado: la ESP32 vigila los faros de las estaciones")

    def leer(self, ahora):
        if not self.activo:
            return
        i2c.leer_estado(ahora)
        if i2c.ultima_trama is None or i2c.t_ultima_valida <= self.t_lectura:
            return
        self.t_lectura = i2c.t_ultima_valida
        d = i2c.ultima_trama
        if d[6] != 1:                       # La ESP32 tiene el IR apagado: se reactiva
            if ahora - self.t_reactivar > 1.0:
                self.t_reactivar = ahora
                i2c.enviar_trama([0x33, 1])
            return
        self.ultimo = self.t_lectura
        nuevo = self.NOMBRES[d[7]]
        if nuevo != self.estado:
            print(f"[IR] ESP32: {self.estado} -> {nuevo}")
        self.estado = nuevo
        self.id_actual = d[8]
        self.codigo = d[9]
        self.pwm = (d[10], d[11])

    def enlace_ok(self, ahora):
        return self.activo and (ahora - self.ultimo) <= 1.0

    def cancelar(self):
        """Reinicia el IR de la ESP32 (vuelve a vigilar) sin dejar nada bloqueado."""
        if not self.activo:
            return
        i2c.enviar_trama([0x33, 0])
        i2c.enviar_trama([0x33, 1])
        self._limpiar()
        self.estado = "LIBRE"
        self.bloqueado = False

    def apagar(self):
        if self.activo:
            i2c.enviar_trama([0x33, 0])

    def _fallo(self, motivo):
        self.bloqueado = True
        ahora = time.monotonic()
        if motivo != self.motivo or ahora - self.t_aviso > 3.0:
            print(f"[IR] FALLO: {motivo}")
            self.t_aviso = ahora
        self.motivo = motivo
        return True

    def controlar(self, ahora, auto=True):
        """True = el robot debe quedarse QUIETO porque esta en una estacion."""
        if not self.activo:
            return False
        if self.bloqueado:
            return True
        if not self.enlace_ok(ahora):
            return self._fallo("la ESP32 no responde por I2C")
        if self.estado == "FALLO":
            return self._fallo("la estacion no respondio bien")

        if self.estado == "LIBRE":
            if self.solicitado and not self.terminado:
                return self._fallo("se perdio el faro a mitad de la comunicacion")
            if self.evento is not None:
                self._limpiar()
            return False

        if self.estado == "FARO":
            if self.evento != self.id_actual:            # Estacion nueva
                self._limpiar()
                self.evento = self.id_actual
                self.t_faro = ahora
                destino = gestor_ordenes.destino if auto else None
                if destino in PULSOS_ESTACION:
                    self.destino = destino
                    p = PULSOS_ESTACION[destino]
                    print(f"[IR] Estacion detectada -> pregunto por {NOMBRES_PULSOS[p]} ({p} pulsos)")
                else:
                    self.pasando = True
                    print("[IR] Estacion detectada sin destino -> paso de largo")
            if ahora - self.t_faro < 0.4:
                return True
            if self.pasando:
                if ahora - self.t_ack >= 0.3:
                    self.t_ack = ahora
                    i2c.enviar_trama([0x32, self.evento])
                return True
            if self.pwm == (0, 0) and ahora - self.t_solicitud >= 0.35:
                self.t_solicitud = ahora
                if i2c.enviar_trama([0x30, self.evento, PULSOS_ESTACION[self.destino]]):
                    self.solicitado = True
            return True

        if self.estado in ("TRANSMITIENDO", "RESPUESTA", "ESPERA_FIN"):
            return True

        if self.estado in ("NO", "FIN"):
            if (not self.solicitado or self.destino is None or self.evento != self.id_actual
                    or self.codigo != PULSOS_ESTACION[self.destino]):
                return self._fallo("la respuesta no corresponde a lo que se pregunto")
            if not self.terminado:
                self.terminado = True
                if self.estado == "FIN":
                    gestor_ordenes.llegada(self.destino)
                else:
                    print("[IR] NO: no es mi estacion -> sigo a la siguiente")
            if ahora - self.t_ack >= 0.3:
                self.t_ack = ahora
                i2c.enviar_trama([0x32, self.evento])
            return True

        if self.estado == "SALIDA":
            return False
        return True

    def texto(self):
        if not self.activo:
            return "IR: apagado"
        if self.bloqueado:
            return f"IR: FALLO ({self.motivo})"
        if self.destino is not None and self.estado not in ("LIBRE", "SALIDA"):
            p = PULSOS_ESTACION[self.destino]
            return f"IR: {self.estado} | pregunta {NOMBRES_PULSOS[p]} ({p} pulsos)"
        if self.pasando and self.estado == "FARO":
            return "IR: FARO | sin destino, paso de largo"
        return f"IR: {self.estado}"


ir = EnlaceIR()

# =====================================================================
# 7. CRUCES A LA IZQUIERDA
#    TAG 6 (si va a descarga 3 o 4): igual que siempre (no se toco)
#    TAG 7 (siempre): [V25] logica nueva guiada por la linea roja
# =====================================================================
IGNORAR_TRAS_GIRO = 4.0
T7_PERDIDO_S = 0.4        # s sin ver el tag 7 para dar por hecho que ya paso el poste
T7_MAX_ACERCANDO_S = 15.0  # Seguridad: si nunca deja de ver el tag 7
T7_MAX_RECTO_S = 8.0      # Seguridad: si nunca ve la roja horizontal, empieza a seguirla igual
T7_MAX_SIGUE_S = 8.0      # Seguridad: s maximos siguiendo la roja
T7_FRAMES_AMBAS = 2       # [V33] Frames seguidos viendo la AZUL (con la roja) para volver al carril
T7_POS_DEFECTO = 0.78     # Sitio de la roja (fraccion del ancho) si no lo alcanzo a aprender


class GestorCruce:
    """
    TAG 6 (sin cambios):
      BUSCANDO_FIN_AZUL -> PREPARADO (espera_giro s) -> GIRO_90 -> BUSCAR_CARRIL
    TAG 7 (nuevo):
      1. T7_ACERCANDO : sigue el carril NORMAL mientras ve el tag 7 (y aprende en
                        que parte de la imagen va la roja cuando va centrado).
      2. T7_HASTA_ROJA: dejo de ver el tag -> sigue TOTALMENTE DERECHO a la misma
                        velocidad (sin corregir con el carril) hasta que la roja
                        HORIZONTAL del frente baja a t7_altura_roja.
      2b. T7_ACERCANDO_ROJA: sigue de largo t7_avance_extra s mas.
      3. T7_SIGUE_ROJA: SIGUE LA ROJA hacia la IZQUIERDA, avanzando (sin girar
                        sobre su eje), hasta ver otra vez la ROJA a la derecha
                        y la AZUL a la izquierda -> NORMAL.
      El tag 7 NO usa nada del giro del tag 6.
    """

    def __init__(self):
        self.ignorar_hasta = 0.0
        self.frames_carril = 0
        self.reset()

    def reset(self):
        self.estado = "NORMAL"
        self.t_estado = 0.0
        self.tag_giro = None
        self.frames_sin_azul = 0
        self.t_tag7_visto = 0.0
        self.max_roja_y = 0.0
        self.frames_vertical = 0
        self.x_roja_ref = None
        self.ultimo_cmd = None
        self.err_roja = 0.0
        self.frames_ambas = 0
        self.x_ultima_roja = None

    def congelar(self, dt):
        """Mientras el robot esta frenado, el reloj del cruce no avanza."""
        if self.estado != "NORMAL":
            self.t_estado += dt
            self.t_tag7_visto += dt
        self.ignorar_hasta += dt

    def sitio_roja(self, ancho):
        """Donde debe quedar la roja: la aprendida yendo centrado, o la de defecto."""
        return self.x_roja_ref if self.x_roja_ref is not None else T7_POS_DEFECTO * ancho

    def _medir_roja(self, roja):
        """Error de la roja frente a su sitio (suavizado). None si no ve roja."""
        g = roja["guia"] if roja else None
        if g is None:
            return None
        ancho = ancho_img_cruce
        err = float(np.clip((g["x"] - self.sitio_roja(ancho)) / (ancho * 0.5), -1.0, 1.0))
        self.err_roja = 0.6 * self.err_roja + 0.4 * err
        return self.err_roja

    def _de_largo(self, err_pos):
        """[V30] Totalmente DERECHO: las dos ruedas iguales a la velocidad del carril
        (el slider "Balance motores" se sigue aplicando para que no se tuerza)."""
        v = params["vel_base"]
        return v, v

    def actualizar(self, tags, situacion, azul_cerca, destino, roja, ahora, err_pos=None):
        t = ahora - self.t_estado

        if self.estado == "NORMAL":
            if ahora >= self.ignorar_hasta:
                for d in tags:
                    if d["lado"] >= params["tam_tag_cruce"] and (
                            d["id"] == 7 or (d["id"] == 6 and destino in (4, 5))):
                        self.t_estado = ahora
                        self.tag_giro = d["id"]
                        self.frames_sin_azul = 0
                        if d["id"] == 7:
                            self.estado = "T7_ACERCANDO"
                            self.t_tag7_visto = ahora
                            self.x_roja_ref = None
                            print(f"[CRUCE] TAG 7 detectado ({d['lado']:.0f}px) -> sigo el carril hasta pasarlo")
                        else:
                            self.estado = "BUSCANDO_FIN_AZUL"
                            print(f"[CRUCE] TAG {d['id']} detectado ({d['lado']:.0f}px) -> sigo la azul hasta el corte")
                        break
            return None

        # ------------------------------ TAG 7 ------------------------------
        if self.estado == "T7_ACERCANDO":
            if any(d["id"] == 7 for d in tags):
                self.t_tag7_visto = ahora
            # Aprende donde va la roja yendo centrado (carril recto, sin esquina)
            if (roja and roja["guia"] is not None and roja["horizontal"] is None
                    and situacion == "AMBAS"):
                xg = roja["guia"]["x"]
                self.x_roja_ref = xg if self.x_roja_ref is None else 0.8 * self.x_roja_ref + 0.2 * xg
            paso = ahora - self.t_tag7_visto >= T7_PERDIDO_S
            if not (paso or t >= T7_MAX_ACERCANDO_S):
                return None                              # Carril normal (PID)
            self.estado, self.t_estado, t = "T7_HASTA_ROJA", ahora, 0.0
            self.max_roja_y = 0.0
            self.err_roja = 0.0
            self.ultimo_cmd = None
            print("[CRUCE] TAG 7 " + ("ya no se ve (paso el poste)" if paso else "tiempo de seguridad")
                  + " -> sigo DERECHO hasta la roja horizontal")

        if self.estado == "T7_HASTA_ROJA":
            hz = roja["horizontal"] if roja else None
            if hz is not None:
                self.max_roja_y = max(self.max_roja_y, hz["y_rel"])
            meta = params["t7_altura_roja"]
            llego = ((hz is not None and hz["y_rel"] >= meta)
                     or (hz is None and self.max_roja_y >= max(0.3, meta - 0.12)))
            if not llego and t < T7_MAX_RECTO_S:
                self._medir_roja(roja)          # Solo mide (todavia no la sigue)
                vi, vd = self._de_largo(err_pos)
                info = f"{hz['y_rel']:.2f}/{meta:.2f}" if hz else "buscando"
                return vi, vd, f"CRUCE: TAG 7 DERECHO HASTA LA ROJA ({info})"
            self.estado, self.t_estado, t = "T7_ACERCANDO_ROJA", ahora, 0.0
            print("[CRUCE] TAG 7: " + (f"roja horizontal alcanzada (y={self.max_roja_y:.2f})" if llego
                                       else "no vi la roja horizontal (seguridad)")
                  + f" -> me acerco {params['t7_avance_extra']:.2f}s mas")

        if self.estado == "T7_ACERCANDO_ROJA":
            if t < params["t7_avance_extra"]:
                self._medir_roja(roja)
                vi, vd = self._de_largo(err_pos)
                return vi, vd, (f"CRUCE: TAG 7 ACERCANDOME A LA ROJA "
                                f"({t:.2f}/{params['t7_avance_extra']:.2f}s)")
            self.estado, self.t_estado, t = "T7_SIGUE_ROJA", ahora, 0.0
            self.frames_ambas = 0
            self.x_ultima_roja = None
            print(f"[CRUCE] TAG 7: cerca de la roja -> la sigo hacia la izquierda "
                  f"(sitio x={self.sitio_roja(ancho_img_cruce):.0f}"
                  + (" aprendido)" if self.x_roja_ref is not None else " por defecto)"))

        if self.estado == "T7_SIGUE_ROJA":
            hz = roja["horizontal"] if roja else None
            g = roja["guia"] if roja else None
            roja_der = g is not None and g["x"] >= 0.5 * ancho_img_cruce
            # [V33] Apenas aparece la AZUL (con la roja a la derecha) -> carril normal.
            # Guarda: que ya haya doblado (la roja cerca de su sitio o sin roja acostada
            # al frente), para no salirse con la azul vieja antes de la curva.
            ya_doblo = hz is None or abs(self.err_roja) <= 0.35
            ve_azul = situacion == "AMBAS" or (situacion == "SOLO_AZUL" and roja_der)
            if ve_azul and ya_doblo and t >= 0.2:
                self.frames_ambas += 1
            else:
                self.frames_ambas = 0
            if self.frames_ambas >= T7_FRAMES_AMBAS or t >= T7_MAX_SIGUE_S:
                motivo = ("aparecio la azul (roja a la derecha)" if self.frames_ambas >= T7_FRAMES_AMBAS
                          else "tiempo maximo siguiendo la roja")
                print(f"[CRUCE] Fin del cruce TAG 7: {motivo} ({t:.1f}s) -> carril normal")
                self.reset()
                self.ignorar_hasta = ahora + IGNORAR_TRAS_GIRO
                pid.reset()
                return None
            v = params["vel_base"]                      # Misma velocidad, sin frenar
            gmax = min(params["t7_giro_max"], v)            # Nunca una rueda hacia atras
            if self._medir_roja(roja) is not None:
                self.x_ultima_roja = g["x"]
                giro = float(np.clip(params["t7_fuerza"] * self.err_roja, -gmax, gmax))
                info = f"roja {self.err_roja:+.2f}"
            elif (self.x_ultima_roja is not None
                  and self.x_ultima_roja >= self.sitio_roja(ancho_img_cruce) + 0.08 * ancho_img_cruce):
                # [V33] La roja se escapo por la DERECHA (doblo de mas): vuelve un poco
                # a la derecha para no perderla de vista (la roja siempre a la derecha)
                giro = 0.6 * gmax
                info = "roja se fue a la der: la busco"
            else:
                # La roja quedo debajo de la camara (esta muy cerca): el unico camino
                # es la izquierda -> curva maxima a la izquierda hasta volver a verla
                giro = -gmax
                info = "roja muy cerca: curva a la izq"
            return v + giro, v - giro, f"CRUCE: TAG 7 SIGUIENDO LA ROJA ({info}) {t:.1f}s"

        # ------------------------------ TAG 6 ------------------------------
        if self.estado == "BUSCANDO_FIN_AZUL":
            # Fin de la azul: ya NO hay azul vertical en las bandas bajas
            if azul_cerca == 0 or situacion == "NINGUNA":
                self.frames_sin_azul += 1
            else:
                self.frames_sin_azul = 0
            if self.frames_sin_azul >= 3 or t >= 1.80:
                self.estado = "PREPARADO"
                self.t_estado = ahora
                print(f"[CRUCE] Fin de la azul en TAG 6 -> avance pre-giro ({params['espera_giro']}s)")
            return None

        if self.estado == "PREPARADO":
            if t < params["espera_giro"]:
                return None                  # Sigue la pista con el PID, a vel_buscar
            self.estado, self.t_estado, t = "GIRO_90", ahora, 0.0
            print(f"[CRUCE] Giro de 90 grados a la izquierda en TAG {self.tag_giro}")

        if self.estado == "GIRO_90":
            if t < params["t_giro_90"]:
                v = params["vel_giro_90"]
                return -v, v, f"CRUCE: GIRO 90 IZQ TAG {self.tag_giro} ({t:.2f}/{params['t_giro_90']:.2f}s)"
            self.estado, self.t_estado, t = "BUSCAR_CARRIL", ahora, 0.0
            self.frames_carril = 0
            print("[CRUCE] Giro 90 terminado -> buscando carril")

        # ------------------------- TAG 6 (busca carril) -------------------------
        if self.estado == "BUSCAR_CARRIL":
            if situacion == "AMBAS":
                self.frames_carril += 2
            elif situacion in ("SOLO_AZUL", "SOLO_ROJA"):
                self.frames_carril += 1
            else:
                self.frames_carril = 0
            if self.frames_carril >= 4 or t >= params["t_max_buscar"]:
                motivo = "carril encontrado" if self.frames_carril >= 4 else "tiempo maximo"
                print(f"[CRUCE] Fin del cruce TAG {self.tag_giro}: {motivo} ({t:.2f}s)")
                self.reset()
                self.ignorar_hasta = ahora + IGNORAR_TRAS_GIRO
                pid.reset()
                return None
            v = params["vel_buscar"]
            return v, v, f"CRUCE: BUSCANDO CARRIL NUEVO ({t:.1f}s)"
        return None


ancho_img_cruce = 640   # Lo actualiza el ciclo principal con el ancho real de la camara
gestor_cruce = GestorCruce()

# =====================================================================
# 8. OBSTACULOS CON CAMARA (se puede apagar con el slider "Activo")
# =====================================================================
KERNEL_5 = np.ones((5, 5), np.uint8)
KERNEL_LINEAS = np.ones((9, 9), np.uint8)
KERNEL_LINEAS_OBST = np.ones((15, 15), np.uint8)   # [V32] Margen alrededor de las lineas
FRAMES_CONFIRMAR = 3
TIEMPO_LIBRE = 0.7


def detectar_obstaculo(frame, mask_azul, mask_roja, y0):
    alto, ancho = frame.shape[:2]
    medio = int(ancho * np.clip(params["obst_ancho"], 0.1, 1.0) / 2)
    xa, xb = max(0, ancho // 2 - medio), min(ancho, ancho // 2 + medio)
    hsv = cv2.cvtColor(frame[y0:alto, xa:xb], cv2.COLOR_BGR2HSV)
    s, v = hsv[:, :, 1], hsv[:, :, 2]
    dif = params["obst_sens"]
    mask = ((v.astype(np.int16) < np.median(v) - dif) |
            (s.astype(np.int16) > np.median(s) + dif)).astype(np.uint8) * 255
    # [V32] Las lineas NO son obstaculo: ademas de las mascaras normales, se quita
    # todo lo que sea "algo" rojo o "algo" azul (mas permisivo), por si la linea
    # se ve desteñida o con sombra. Solo afecta a los obstaculos, no al seguimiento.
    holg = 45
    h_r = int(np.clip(params["rojo_h"] + 4, 1, 30))
    s_r = int(np.clip(params["rojo_s_min"] - holg, 30, 255))
    v_r = int(np.clip(params["rojo_v_min"] - holg, 20, 255))
    roja_suave = cv2.bitwise_or(
        cv2.inRange(hsv, np.array([0, s_r, v_r], np.uint8), np.array([h_r, 255, 255], np.uint8)),
        cv2.inRange(hsv, np.array([180 - h_r, s_r, v_r], np.uint8), np.array([180, 255, 255], np.uint8)))
    azul_suave = cv2.inRange(hsv, np.array([90, int(np.clip(params["azul_s_min"] - holg, 30, 255)),
                                            int(np.clip(params["azul_v_min"] - holg, 20, 255))], np.uint8),
                             np.array([135, 255, 255], np.uint8))
    lineas = mask_azul[:, xa:xb] | mask_roja[:, xa:xb] | roja_suave | azul_suave
    mask[cv2.dilate(lineas, KERNEL_LINEAS_OBST) > 0] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, KERNEL_5)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, KERNEL_5)
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    mejor = None
    for j in range(1, n):
        area = stats[j, cv2.CC_STAT_AREA]
        if area >= params["obst_area"] and (mejor is None or area > mejor["area"]):
            x, y = stats[j, cv2.CC_STAT_LEFT], stats[j, cv2.CC_STAT_TOP]
            w, h = stats[j, cv2.CC_STAT_WIDTH], stats[j, cv2.CC_STAT_HEIGHT]
            mejor = {"x": xa + x, "y": y0 + y, "w": w, "h": h, "abajo": y0 + y + h, "area": int(area)}
    return mejor, (xa, xb)


class GestorObstaculoCam:
    def __init__(self):
        self.estado = "LIBRE"
        self.frames = 0
        self.t_visto_cerca = 0.0

    def actualizar(self, obs, alto, ahora):
        if int(params["obst_activo"]) != 1:
            self.estado, self.frames = "LIBRE", 0
            return
        cerca = obs is not None and obs["abajo"] >= alto * params["obst_dist"]
        self.frames = self.frames + 1 if cerca else 0
        if self.frames >= FRAMES_CONFIRMAR:
            self.estado = "FRENADO"
            self.t_visto_cerca = ahora
        elif not (self.estado == "FRENADO" and ahora - self.t_visto_cerca < TIEMPO_LIBRE):
            self.estado = "LIBRE"


gestor_obst = GestorObstaculoCam()

# =====================================================================
# 9. MAQUINA DE ESTADOS PRINCIPAL
# =====================================================================
class MaquinaEstadosMAVI:
    def __init__(self):
        self.modo_auto = False
        self.estado = "MANUAL_QUIETO"
        self.vel_manual_actual = (0.0, 0.0)
        self.texto_hud = "[MANUAL_QUIETO] Listo (W/A/S/D, M = AUTO)"
        self.t_anterior = time.monotonic()
        self.prueba_giro_hasta = 0.0
        self.laser_frenando = False
        self.lecturas_laser = 0
        self.t_laser_contado = 0.0
        self.ultima_dist = None
        self.t_dist_cambio = 0.0

    def _laser_frena(self, ahora):
        """
        [V16] True si el laser ve algo a menos de laser_freno_mm al frente.
         - Para frenar pide 2 lecturas NUEVAS seguidas cerca (evita frenazos por ruido).
         - Para arrancar otra vez pide que el obstaculo se aleje 40 mm mas.
         - Si la ESP32 no responde, o la distancia se queda congelada en el mismo
           valor 1,5 s (lectura vieja), no se usa: no frena por un dato malo.
        """
        if int(params["laser_activo"]) != 1 or not i2c.telemetria_fresca(ahora):
            self.laser_frenando = False
            self.lecturas_laser = 0
            return False
        if i2c.t_ultima_valida == self.t_laser_contado:
            return self.laser_frenando                 # Sin lectura nueva todavia
        self.t_laser_contado = i2c.t_ultima_valida
        d = i2c.telemetria["dist_mm"]
        if d != self.ultima_dist:
            self.ultima_dist = d
            self.t_dist_cambio = ahora
        if not (10 < d < 4500) or ahora - self.t_dist_cambio > 1.5:
            self.laser_frenando = False                # Sin dato util
            self.lecturas_laser = 0
            return False
        if self.laser_frenando:
            if d > params["laser_freno_mm"] + 40:
                self.laser_frenando = False
                self.lecturas_laser = 0
        else:
            self.lecturas_laser = self.lecturas_laser + 1 if d <= params["laser_freno_mm"] else 0
            if self.lecturas_laser >= 2:
                self.laser_frenando = True
                print(f"[LASER] Obstaculo a {d} mm -> FRENO")
        return self.laser_frenando

    def _quieto_manual(self, texto):
        self.modo_auto = False
        self.estado = "MANUAL_QUIETO"
        self.vel_manual_actual = (0.0, 0.0)
        pid.reset()
        gestor_cruce.reset()
        i2c.frenar()
        self.texto_hud = texto

    def procesar_tecla(self, k):
        if k == "x" or (k == "m" and self.modo_auto):
            ir.cancelar()
        # En AUTO no se interrumpe la comunicacion con una estacion (salvo x o m)
        if ir.activo and self.modo_auto and k not in ("x", "m") and ir.estado not in ("LIBRE", "SALIDA"):
            return
        if k == "g":                                   # Prueba de giro de 90 grados
            self.modo_auto = False
            pid.reset()
            gestor_cruce.reset()
            self.estado = "MANUAL_PRUEBA_GIRO"
            self.vel_manual_actual = (0.0, 0.0)
            self.prueba_giro_hasta = time.monotonic() + params["t_giro_90"]
            self.texto_hud = f"[PRUEBA GIRO 90] {params['t_giro_90']:.2f}s"
            return
        if k == "m":
            if self.modo_auto:
                self._quieto_manual("[MANUAL_QUIETO] Frenado")
                return
            if ir.activo and not ir.enlace_ok(time.monotonic()):
                self.texto_hud = "IR: la ESP32 no responde (revisar I2C)"
                return
            self.modo_auto = True
            pid.reset()
            gestor_cruce.reset()
            self.estado = "AUTO"
            self.texto_hud = "[AUTO] Iniciando..."
            return

        self.modo_auto = False
        pid.reset()
        gestor_cruce.reset()
        v = params["vel_manual"]
        movimientos = {"w": (v, v, "ADELANTE"), "s": (-v, -v, "ATRAS"),
                       "a": (-v * 0.7, v * 0.7, "GIRO IZQ"), "d": (v * 0.7, -v * 0.7, "GIRO DER")}
        if k in movimientos:
            vi, vd, nombre = movimientos[k]
            self.estado = "MANUAL_MOVIENDO"
            self.vel_manual_actual = (vi, vd)
            self.texto_hud = f"[MANUAL] {nombre}"
        elif k == "x":
            self._quieto_manual("[MANUAL_QUIETO] Frenado")

    def actualizar(self, ahora, ultimo_ping, tags, situacion, azul_cerca, err_pos, roja=None):
        dt = max(0.0, min(0.5, ahora - self.t_anterior))
        self.t_anterior = ahora

        # 1. Si se cierra la pagina web, se frena
        if (ahora - ultimo_ping) > TIEMPO_SIN_WEB:
            if self.estado != "SIN_CONEXION_WEB":
                ir.cancelar()
                self._quieto_manual("")
                self.estado = "SIN_CONEXION_WEB"
            self.texto_hud = "[SIN_CONEXION_WEB] Motores frenados (abre la pagina)"
            i2c.enviar_velocidades(0, 0)
            return
        if self.estado == "SIN_CONEXION_WEB":
            self.estado = "MANUAL_QUIETO"
            self.texto_hud = "[MANUAL_QUIETO] Conexion recuperada (M = AUTO)"

        # 2. IR: en una estacion manda el IR
        if ir.activo and (self.modo_auto or self.vel_manual_actual != (0.0, 0.0)
                          or self.estado == "MANUAL_PRUEBA_GIRO"):
            retener = ir.controlar(ahora, auto=self.modo_auto)
            if ir.bloqueado:
                motivo = ir.motivo
                ir.cancelar()
                self._quieto_manual(f"IR: {motivo}. STOP (M para seguir)")
                return
            if self.modo_auto and retener:
                self.estado = "AUTO_ESTACION_IR"
                pid.reset()
                i2c.enviar_velocidades(0, 0)
                gestor_cruce.congelar(dt)
                self.texto_hud = ir.texto() + " | detenido en estacion"
                return

        # 3. Manual
        if not self.modo_auto:
            if self.estado == "MANUAL_PRUEBA_GIRO":
                if ahora < self.prueba_giro_hasta:
                    v = params["vel_giro_90"]
                    i2c.enviar_velocidades(-v, v)
                    return
                self._quieto_manual("[PRUEBA GIRO 90] Terminada. Quedo a 90 grados?")
                return
            i2c.enviar_velocidades(*self.vel_manual_actual)
            return

        # 4. AUTO: obstaculo (camara o [V16] laser).
        #    El laser no actua durante el giro de los tags 6/7 (el poste del tag
        #    queda cerca y lo dejaria frenado para siempre).
        laser = self._laser_frena(ahora) if gestor_cruce.estado == "NORMAL" else False
        if gestor_obst.estado == "FRENADO" or laser:
            self.estado = "AUTO_FRENO_OBSTACULO"
            pid.reset()
            i2c.enviar_velocidades(0, 0)
            if laser:
                self.texto_hud = f"[OBSTACULO] Laser a {i2c.telemetria['dist_mm']} mm: frenado"
            else:
                self.texto_hud = "[OBSTACULO] Frenado"
            gestor_cruce.congelar(dt)
            return

        # 5. AUTO: cruce a la izquierda (tags 6 y 7)
        cruce = gestor_cruce.actualizar(tags, situacion, azul_cerca, gestor_ordenes.destino,
                                        roja, ahora, err_pos)
        if cruce is not None:
            self.estado = "AUTO_CRUCE"
            vi, vd, txt = cruce
            i2c.enviar_velocidades(vi, vd)
            self.texto_hud = txt
            return

        # 6. AUTO: seguir el carril centrado con el PID
        vi, vd, err, perdido = pid.calcular(err_pos)
        if perdido:
            self.estado = "AUTO_CARRIL_PERDIDO"
            i2c.enviar_velocidades(0, 0)
            self.texto_hud = "[CARRIL PERDIDO] Detenido: no veo las dos lineas"
            return
        if gestor_cruce.estado == "PREPARADO" and params["vel_base"] > 0:
            # Tag 6: avance antes del giro a velocidad de cruce
            factor = min(1.0, params["vel_buscar"] / params["vel_base"])
            vi, vd = vi * factor, vd * factor
        i2c.enviar_velocidades(vi, vd)
        self.estado = "AUTO"
        if gestor_cruce.estado != "NORMAL":
            self.texto_hud = f"CRUCE: {gestor_cruce.estado} TAG {gestor_cruce.tag_giro}"
        else:
            self.texto_hud = f"[AUTO {situacion}] E:{err:+.2f} | I:{vi:.0f}% D:{vd:.0f}%"


fsm = MaquinaEstadosMAVI()

# =====================================================================
# 10. PAGINA WEB
# =====================================================================
ultimo_ping = time.monotonic()
cola_teclas = queue.Queue()
lock_frame = threading.Lock()
ultimo_jpg = None

PAGINA = """<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>M.A.V.I - Control</title>
<style>
  body{margin:0;background:#121212;color:#e0e0e0;font-family:system-ui,sans-serif;display:flex;flex-direction:column;align-items:center}
  .contenedor{display:flex;flex-wrap:wrap;justify-content:center;gap:14px;max-width:1360px;padding:10px;width:100%;box-sizing:border-box}
  .visor{flex:1 1 640px;text-align:center}
  img{width:100%;max-width:760px;border-radius:8px;border:1px solid #333}
  button{background:#252525;color:#fff;border:1px solid #444;border-radius:6px;padding:8px 14px;margin:2px;font-size:14px;cursor:pointer}
  button:hover{background:#333}
  button.auto{background:#0d47a1;border-color:#1976d2}
  button.stop{background:#b71c1c;border-color:#d32f2f}
  button.ord{background:#1f2937;border-color:#374151;font-size:12px;padding:6px 10px}
  .caja{background:#1a1a1a;border:1px solid #333;border-radius:8px;padding:8px;margin:8px auto 0;max-width:760px}
  .panel{flex:1 1 320px;background:#1e1e1e;padding:14px;border-radius:8px;border:1px solid #333;max-width:380px;max-height:88vh;overflow-y:auto}
  .oculto{display:none}
  .fila{margin-bottom:8px;text-align:left}
  .fila label{display:flex;justify-content:space-between;font-size:12px;margin-bottom:2px}
  input[type=range]{width:100%;accent-color:#2196f3}
</style></head><body>
<div class="contenedor">
  <div class="visor">
    <div style="margin-bottom:6px;display:flex;justify-content:center;gap:10px;align-items:center">
      <span id="txt_orden" style="font-size:13px;color:#4caf50;font-weight:bold">---</span>
      <button onclick="toggleSliders()" style="font-size:12px;padding:5px 10px;background:#37474f">&#9881; Calibracion</button>
    </div>
    <img src="/video">
    <div>
      <button onclick="e('a')">&#9664; IZQ (A)</button>
      <button onclick="e('w')">&#9650; ADEL (W)</button>
      <button onclick="e('s')">&#9660; ATRAS (S)</button>
      <button onclick="e('d')">DER (D) &#9654;</button>
      <button class="stop" onclick="e('x')">STOP (Espacio)</button>
      <button class="auto" onclick="e('m')">AUTO (M)</button>
      <button style="background:#4a148c;border-color:#7b1fa2" onclick="e('g')">&#8630; Probar giro 90 (G)</button>
    </div>
    <div class="caja">
      <div style="font-size:12px;color:#aaa;margin-bottom:4px">Simular orden AprilTag:</div>
      <button class="ord" onclick="orden(13)">Tag 13: Carga 1 (2 pulsos)</button>
      <button class="ord" onclick="orden(12)">Tag 12: Carga 2 (3 pulsos)</button>
      <button class="ord" onclick="orden(8)">Tag 8: Desc 1 (4 pulsos)</button>
      <button class="ord" onclick="orden(9)">Tag 9: Desc 2 (5 pulsos)</button>
      <button class="ord" style="border-color:#ff9800" onclick="orden(10)">Tag 10: Desc 3 (6 pulsos, giro Tag 6)</button>
      <button class="ord" style="border-color:#ff9800" onclick="orden(11)">Tag 11: Desc 4 (7 pulsos, giro Tag 6)</button>
      <button class="stop" style="font-size:12px;padding:5px 9px" onclick="orden(-1)">Reiniciar orden</button>
    </div>
    <p style="font-size:11px;color:#777;margin:6px 0 0">Teclado: W A S D o flechas &middot; ESPACIO frenar &middot; M autonomo</p>
  </div>
  <div class="panel oculto" id="panel_sliders">
    <h3 style="margin-top:0;font-size:15px">Calibracion</h3>
    <div id="sliders"></div>
    <div style="display:flex;gap:8px;margin-top:10px">
      <button onclick="guardar()" style="flex:1;background:#1b5e20;border-color:#2e7d32">Guardar</button>
      <button onclick="resetear()" style="flex:1">Valores por defecto</button>
    </div>
    <p id="msg" style="font-size:12px;color:#4caf50;text-align:center"></p>
  </div>
</div>
<script>
const CONFIG = [
  {k:'vel_base',    nom:'Velocidad en recta (%)',          min:15, max:100, step:1},
  {k:'kp',          nom:'Kp: giro por estar descentrado',  min:0,  max:150, step:1},
  {k:'ki_centro',   nom:'Ki: corrige si se queda corrido', min:0,  max:60,  step:1},
  {k:'kd',          nom:'Kd: frena el zigzag',             min:0,  max:50,  step:0.5},
  {k:'balance_motores', nom:'Balance motores (+ = mas IZQ)', min:-30, max:30, step:1},
  {k:'fraccion_roi', nom:'Altura donde busca las lineas',  min:0.25, max:0.70, step:0.02},
  {k:'azul_s_min',  nom:'Azul: intensidad minima (bajar si ve poca azul)', min:30, max:200, step:5},
  {k:'azul_v_min',  nom:'Azul: brillo minimo (bajar si ve poca azul)', min:10, max:200, step:5},
  {k:'rojo_s_min',  nom:'Rojo: intensidad minima',         min:40, max:200, step:5},
  {k:'rojo_h',      nom:'Rojo: rango de tono',             min:3,  max:25,  step:1},
  {k:'rojo_v_min',  nom:'Rojo: brillo minimo',             min:20, max:200, step:5},
  {k:'tam_orden',   nom:'Tag de orden: tamano minimo (px)', min:8, max:80, step:1},
  {k:'tam_tag_cruce', nom:'Tag 6/7: tamano para girar (px)', min:15, max:120, step:1},
  {k:'espera_giro', nom:'Tag 6: avance antes de girar (s)', min:0, max:10, step:0.1},
  {k:'t7_altura_roja', nom:'Tag 7: que tan abajo la roja horizontal para girar (0.75)', min:0.30, max:0.98, step:0.02},
  {k:'t7_avance_extra', nom:'Tag 7: avance extra hacia la roja antes de girar (s)', min:0, max:3, step:0.05},
  {k:'t7_sens_rojo', nom:'Tag 7: sensibilidad extra al rojo (0 = normal)', min:0, max:60, step:1},
  {k:'t7_fuerza',   nom:'Tag 7: fuerza para seguir la roja a la izquierda', min:10, max:120, step:1},
  {k:'t7_giro_max', nom:'Tag 7: curva maxima (%) - mas bajo = mas suave', min:5, max:60, step:1},
  {k:'vel_giro_90', nom:'Tag 6: giro 90 velocidad (%)', min:20, max:80, step:1},
  {k:'t_giro_90',   nom:'Tag 6: giro 90 tiempo girando (s)', min:0.2, max:3.5, step:0.02},
  {k:'vel_buscar',  nom:'Tag 6: velocidad buscando carril (%)', min:20, max:70, step:1},
  {k:'t_max_buscar', nom:'Cruce: tiempo max buscando (s)', min:0.5, max:5, step:0.1},
  {k:'laser_activo', nom:'Laser: activo (0/1)',            min:0, max:1, step:1},
  {k:'laser_freno_mm', nom:'Laser: distancia de frenado (mm)', min:50, max:600, step:10},
  {k:'obst_activo', nom:'Obstaculos camara: activo (0/1)', min:0, max:1, step:1},
  {k:'obst_sens',   nom:'Obstaculos: diferencia con piso', min:15, max:120, step:5},
  {k:'obst_area',   nom:'Obstaculos: area minima (px2)',   min:100, max:5000, step:50},
  {k:'obst_dist',   nom:'Obstaculos: linea de frenado',    min:0.4, max:0.95, step:0.01},
  {k:'obst_ancho',  nom:'Obstaculos: ancho de zona',       min:0.2, max:0.9, step:0.05}
];
function e(k){ fetch('/cmd/'+k); }
function orden(id){
  fetch('/orden/'+id, {method:'POST'}).then(r=>r.json()).then(d=>{
    document.getElementById('txt_orden').innerText = d.orden;
  });
}
function toggleSliders(){ document.getElementById('panel_sliders').classList.toggle('oculto'); }
const MAPA={w:'w',arrowup:'w',a:'a',arrowleft:'a',s:'s',arrowdown:'s',d:'d',arrowright:'d',' ':'x',x:'x',m:'m',g:'g'};
document.addEventListener('keydown',ev=>{
  if(ev.target.tagName === 'INPUT') return;
  const k=MAPA[ev.key.toLowerCase()];
  if(k && !ev.repeat){ ev.preventDefault(); e(k); }
});
setInterval(()=>{
  fetch('/ping').then(r=>r.json()).then(d=>{
    document.getElementById('txt_orden').innerText = d.orden;
  }).catch(()=>{});
}, 600);
async function cargarSliders(){
  const data = await (await fetch('/params')).json();
  const cont = document.getElementById('sliders');
  cont.innerHTML = '';
  CONFIG.forEach(c => {
    const val = data[c.k];
    cont.innerHTML += `
      <div class="fila">
        <label><span>${c.nom}</span><strong id="v_${c.k}">${val}</strong></label>
        <input type="range" min="${c.min}" max="${c.max}" step="${c.step}" value="${val}"
               oninput="document.getElementById('v_${c.k}').innerText=this.value"
               onchange="actualizar('${c.k}', this.value)">
      </div>`;
  });
}
function actualizar(k, val){
  fetch('/params', {method:'POST', headers:{'Content-Type':'application/json'},
                    body: JSON.stringify({[k]: parseFloat(val)})});
}
async function guardar(){
  await fetch('/params/save', {method:'POST'});
  document.getElementById('msg').innerText = 'Calibracion guardada en la Raspberry.';
  setTimeout(()=>document.getElementById('msg').innerText='', 2500);
}
async function resetear(){
  if(!confirm('Esto reemplaza la calibracion por los valores por defecto. Seguro?')) return;
  await fetch('/params/reset', {method:'POST'});
  await guardar();
  cargarSliders();
}
cargarSliders();
</script></body></html>"""

app = Flask(__name__)


@app.route("/")
def index():
    return PAGINA


@app.route("/cmd/<k>")
def cmd(k):
    global ultimo_ping
    ultimo_ping = time.monotonic()
    if k in ("w", "a", "s", "d", "x", "m", "g"):
        cola_teclas.put(k)
    return "ok"


@app.route("/orden/<id_orden>", methods=["POST"])
def api_orden(id_orden):
    global ultimo_ping
    ultimo_ping = time.monotonic()
    try:
        gestor_ordenes.orden_web(int(id_orden))
    except ValueError:
        pass
    return jsonify({"ok": True, "orden": gestor_ordenes.texto()})


@app.route("/ping")
def ping():
    global ultimo_ping
    ultimo_ping = time.monotonic()
    return jsonify({"orden": gestor_ordenes.texto() + " | " + ir.texto()})


@app.route("/params", methods=["GET", "POST"])
def api_params():
    if request.method == "POST":
        datos = request.get_json(silent=True) or {}
        for k, v in datos.items():
            if k in params:
                try:
                    valor = float(v)
                    if not np.isfinite(valor):
                        raise ValueError("valor no finito")
                except (TypeError, ValueError):
                    return jsonify({"ok": False, "error": "Parametro invalido: " + k}), 400
                params[k] = valor
        return jsonify({"ok": True})
    return jsonify(params)


@app.route("/params/save", methods=["POST"])
def api_params_save():
    temporal = ARCHIVO_CALIBRACION + ".tmp"
    with open(temporal, "w") as f:
        json.dump(params.copy(), f, indent=2, allow_nan=False)
    os.replace(temporal, ARCHIVO_CALIBRACION)
    return jsonify({"ok": True})


@app.route("/params/reset", methods=["POST"])
def api_params_reset():
    params.update(PARAMS_DEFAULT)
    pid.reset()
    return jsonify({"ok": True})


def generar_mjpeg():
    while True:
        with lock_frame:
            jpg = ultimo_jpg
        if jpg:
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
        time.sleep(0.08)


@app.route("/video")
def video():
    return Response(generar_mjpeg(), mimetype="multipart/x-mixed-replace; boundary=frame")


def iniciar_servidor():
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    app.run(host="0.0.0.0", port=PUERTO_WEB, threaded=True)


# =====================================================================
# 11. DIBUJO SOBRE EL VIDEO
# =====================================================================
def dibujar_hud(frame, puntos, mask_azul, mask_roja, y0, tags, situacion, err_pos,
                obstaculo, zona_obst, telemetria, fps, roja=None):
    alto, ancho = frame.shape[:2]
    zona = frame[y0:alto, :]
    zona[mask_azul > 0] = (255, 120, 0)
    zona[mask_roja > 0] = (0, 0, 255)
    cv2.line(frame, (0, y0), (ancho, y0), (200, 200, 200), 1)
    cv2.line(frame, (ancho // 2, y0), (ancho // 2, alto), (255, 255, 255), 1)   # Centro de la imagen

    # [V25] Tag 7: meta de la roja horizontal y rojas detectadas
    if gestor_cruce.estado == "T7_HASTA_ROJA":
        y_meta = y0 + int((alto - y0) * params["t7_altura_roja"])
        cv2.line(frame, (0, y_meta), (ancho, y_meta), (255, 255, 0), 2)
        cv2.putText(frame, f"META ROJA HORIZONTAL ({params['t7_altura_roja']:.2f})",
                    (10, max(y0 + 15, y_meta - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 0), 1)
    if roja is not None:
        c = roja["horizontal"]
        if c is not None:
            cv2.rectangle(frame, (c["x"], c["y"]), (c["x"] + c["w"], c["y"] + c["h"]), (0, 255, 255), 2)
            cv2.putText(frame, f"ROJA HORIZ y={c['y_rel']:.2f}",
                        (c["x"], max(15, c["y"] - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 2)
        x_obj = int(gestor_cruce.sitio_roja(ancho))
        cv2.line(frame, (x_obj, y0), (x_obj, alto), (0, 255, 0), 2)
        cv2.putText(frame, "SITIO ROJA", (min(ancho - 95, x_obj + 4), y0 + 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 0), 1)
        if roja["guia"] is not None:
            g = roja["guia"]
            cv2.circle(frame, (int(g["x"]), g["y"]), 10, (0, 255, 0), 3)

    for p in puntos:
        if p["azul"] is not None:
            cv2.circle(frame, (int(p["azul"]), p["y"]), 5, (255, 255, 0), -1)
        if p["rojo"] is not None:
            cv2.circle(frame, (int(p["rojo"]), p["y"]), 5, (0, 255, 255), -1)
        if p["medio"] is not None:
            color = (0, 165, 255) if p["estimado"] else (0, 255, 0)
            cv2.circle(frame, (int(p["medio"]), p["y"]), 5, color, -1)
    for p1, p2 in zip(puntos, puntos[1:]):
        if p1["medio"] is not None and p2["medio"] is not None:
            cv2.line(frame, (int(p1["medio"]), p1["y"]), (int(p2["medio"]), p2["y"]), (0, 255, 0), 2)

    for t in tags:
        cv2.polylines(frame, [t["pts"].astype(np.int32)], True, (255, 0, 255), 2)
        cx, cy = t["centro"].astype(int)
        cv2.putText(frame, f"ID {t['id']} ({t['lado']:.0f}px)", (cx - 25, cy - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 0, 255), 2)

    if int(params["obst_activo"]) == 1:
        xa, xb = zona_obst
        cv2.rectangle(frame, (xa, y0), (xb - 1, alto - 1), (160, 160, 160), 1)
        cv2.line(frame, (xa, int(alto * params["obst_dist"])), (xb, int(alto * params["obst_dist"])),
                 (0, 255, 255), 2)
        if obstaculo is not None:
            o = obstaculo
            color = (0, 0, 255) if gestor_obst.estado == "FRENADO" else (0, 165, 255)
            cv2.rectangle(frame, (o["x"], o["y"]), (o["x"] + o["w"], o["y"] + o["h"]), color, 3)

    txt_err = f"{err_pos:+.2f}" if err_pos is not None else "SIN CENTRO"
    est = ESTADOS_ESP32.get(telemetria["estado"], "DESC")
    lineas = [
        (f"VEO: {situacion} | ERROR CENTRO: {txt_err} | FPS:{int(fps)}", (0, 255, 255)),
        (f"ESP32: {est} | RPM I:{telemetria['rpm_izq']} D:{telemetria['rpm_der']} | "
         f"LASER: {telemetria['dist_mm'] if telemetria['dist_mm'] < 4500 else '---'} mm",
         (0, 0, 255) if fsm.laser_frenando else (255, 255, 255)),
        (f"{gestor_ordenes.texto_tag}", (255, 0, 255)),
        (f"{gestor_ordenes.texto()} | {ir.texto()}", (0, 200, 255)),
    ]
    for i, (txt, color) in enumerate(lineas):
        cv2.putText(frame, txt, (10, 22 + 22 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.47, color, 2)
    cv2.putText(frame, fsm.texto_hud, (10, alto - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (0, 255, 0), 2)


# =====================================================================
# 12. BUCLE PRINCIPAL
# =====================================================================
def main():
    global ultimo_jpg, ancho_img_cruce
    parser = argparse.ArgumentParser()
    parser.add_argument("--ir", action="store_true", help="(compatibilidad) el IR ya viene activado")
    parser.add_argument("--sin-ir", action="store_true", help="No usar el IR de las estaciones")
    parser.add_argument("--diagnostico-ir", action="store_true", help="Probar la comunicacion sin mover")
    args = parser.parse_args()

    if args.diagnostico_ir:
        print("Prueba de comunicacion (mandando ordenes como en marcha, sin mover)...")
        for _ in range(20):
            for _ in range(3):
                i2c.enviar_velocidades(0, 0, forzar=True)
                time.sleep(0.03)
            d = i2c.leer_estado(time.monotonic())
            print(f"Trama: {d} | lecturas malas: {i2c.lecturas_malas}")
        print("OK" if i2c.lecturas_malas <= 2 else "HAY PROBLEMA: revisar cables I2C")
        return

    print("MAVI V25 + IR de estaciones por I2C + laser")
    i2c.enviar_trama([1, 1])
    i2c.frenar()
    time.sleep(0.1)
    if args.sin_ir:
        i2c.enviar_trama([0x33, 0])
        print("[IR] Desactivado (--sin-ir): el robot no se detiene en las estaciones")
    else:
        ir.abrir()

    picam2 = Picamera2()
    picam2.configure(picam2.create_video_configuration(
        main={"size": (ANCHO_CAM, ALTO_CAM), "format": "RGB888"}))
    picam2.start()

    threading.Thread(target=iniciar_servidor, daemon=True).start()
    print(f"Interfaz web lista en: http://<IP-de-la-Pi>:{PUERTO_WEB}")

    prev_time = time.monotonic()
    ultimo_jpg_t = 0.0
    try:
        while True:
            frame = picam2.capture_array()
            alto, ancho = frame.shape[:2]
            ahora = time.monotonic()
            fps = 1.0 / max(0.001, ahora - prev_time)
            prev_time = ahora

            # 1. ESP32: una sola lectura trae telemetria + IR
            ir.leer(ahora)
            i2c.leer_estado(ahora)

            # 2. Teclas y botones de la pagina
            while True:
                try:
                    fsm.procesar_tecla(cola_teclas.get_nowait())
                except queue.Empty:
                    break

            # 3. Vision: tags, ordenes, carril y obstaculos
            tags = detectar_tags(frame)
            gestor_ordenes.actualizar(tags, ahora)
            en_cruce = gestor_cruce.estado not in ("NORMAL", "T7_ACERCANDO")
            puntos, situacion, err_pos, mask_azul, mask_roja, y0, azul_cerca = detectar_carril(
                frame, ignorar_roja_cruce=(gestor_cruce.estado == "BUSCANDO_FIN_AZUL"),
                modo_cruce=en_cruce)
            # [V27] La roja se analiza aparte solo durante el tag 7
            ancho_img_cruce = ancho
            roja = (detectar_lineas_rojas(mascara_roja_t7(frame, y0), y0, ancho)
                    if gestor_cruce.estado in ("T7_ACERCANDO", "T7_HASTA_ROJA", "T7_ACERCANDO_ROJA",
                                               "T7_SIGUE_ROJA") else None)
            if int(params["obst_activo"]) == 1:
                obstaculo, zona_obst = detectar_obstaculo(frame, mask_azul, mask_roja, y0)
            else:
                obstaculo, zona_obst = None, (0, ancho)
            gestor_obst.actualizar(obstaculo, alto, ahora)

            # 4. Decidir y mover
            fsm.actualizar(ahora, ultimo_ping, tags, situacion, azul_cerca, err_pos, roja)

            # 5. Video (~12 fps para no cargar la CPU)
            if ahora - ultimo_jpg_t >= 0.08:
                ultimo_jpg_t = ahora
                dibujar_hud(frame, puntos, mask_azul, mask_roja, y0, tags, situacion, err_pos,
                            obstaculo, zona_obst, i2c.telemetria, fps, roja)
                ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 50])
                if ok:
                    with lock_frame:
                        ultimo_jpg = buf.tobytes()
    except KeyboardInterrupt:
        pass
    finally:
        ir.apagar()
        i2c.frenar()
        i2c.enviar_trama([1, 0])
        picam2.stop()
        print("Sistemas apagados.")


if __name__ == "__main__":
    main()