<div align="center">

# 🍓 Raspberry Pi 5 — Visión y navegación

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white)
![Raspberry Pi 5](https://img.shields.io/badge/Raspberry%20Pi%205-C51A4A?style=for-the-badge&logo=raspberrypi&logoColor=white)
![Versión](https://img.shields.io/badge/Versi%C3%B3n-V25-2EA44F?style=for-the-badge)

Software de alto nivel de M.A.V.I. Procesa en tiempo real la imagen de la cámara para seguir el carril, interpretar las órdenes de los AprilTags y resolver los cruces; detiene el vehículo ante obstáculos con la cámara y el sensor láser; coordina con la ESP32-S3 la comunicación infrarroja con las estaciones, y ofrece una interfaz web para supervisar, controlar y calibrar el vehículo desde cualquier navegador.

<img src="../../Evidencias/Foto_11_Interfaz_Web.jpeg" width="70%">

<sub>Interfaz web durante un recorrido hacia la estación de carga 1</sub>

</div>

---

### 🔄 Funcionamiento

En cada imagen, una máquina de estados decide qué hacer siguiendo un orden de prioridad:

```mermaid
flowchart TD
    CAM[📷 Captura de imagen · 640 × 360] --> VIS[👁️ Visión: AprilTags, carril y obstáculos]
    VIS --> P1{¿Conexión web activa?}
    P1 -->|No| F1[🛑 Frenar]
    P1 -->|Sí| P2{¿Detenido en una estación?}
    P2 -->|Sí| F2[📡 Comunicación IR con la estación]
    P2 -->|No| P3{¿Modo manual?}
    P3 -->|Sí| F3[🎮 Movimiento desde la web]
    P3 -->|No| P4{¿Obstáculo por cámara o láser?}
    P4 -->|Sí| F4[🛑 Frenar]
    P4 -->|No| P5{¿Cruce en curso?}
    P5 -->|Sí| F5[↩️ Maniobra de cruce]
    P5 -->|No| F6[🎯 Seguir el carril con el PID]
```

---

### ✨ Funcionalidades

#### 🛣️ Seguimiento del carril
La parte inferior de la imagen, a partir del 40 % de su altura, se divide en ocho franjas horizontales. En cada una se identifica la línea **azul**, a la izquierda, y la **roja**, a la derecha, y se calcula el punto medio entre ambas; las franjas más cercanas al vehículo pesan más en el resultado. En las curvas, cuando ninguna franja muestra las dos líneas, el centro se estima a partir de la línea visible y del ancho del carril aprendido durante el recorrido.

#### 🎯 Controlador PID
Calcula la diferencia de velocidad entre las ruedas a partir del error de centrado, sobre una velocidad base de `60 %`:

- **P** `Kp = 61` — Gira en proporción a lo descentrado que está el vehículo.
- **I** `Ki = 12` — Corrige desvíos que se mantienen en el tiempo, como una rueda más fuerte que la otra. Su aporte está limitado al 25 % del giro (*anti-windup*).
- **D** `Kd = 5` — Amortigua el zigzag.

Si en una imagen no se encuentra el carril, repite la última corrección a media velocidad; si la pérdida se prolonga durante ocho imágenes, el vehículo se detiene.

#### 🏷️ Órdenes por AprilTag
El vehículo lee sin detenerse los marcadores de la familia `tag36h11` que se muestran en las pantallas de la pista. Según si transporta carga o no, solo acepta las órdenes que corresponden a su situación:

- **Sin carga** — `13` ir a carga 1 · `12` ir a carga 2
- **Con carga** — `8` ir a descarga 1 · `9` ir a descarga 2 · `10` ir a descarga 3 · `11` ir a descarga 4

Una orden se acepta si el marcador mide al menos 15 píxeles y se ve de forma continua durante 0.25 segundos, y se conserva hasta completar la entrega en la estación destino.

#### ↩️ Cruces
- **Tag 7 · siempre** — El vehículo sigue el carril mientras ve el marcador; al pasarlo, avanza recto hasta alcanzar la línea roja horizontal del cruce y luego la sigue en curva hacia la izquierda, sin detenerse, hasta encontrar de nuevo la línea azul y retomar el carril.
- **Tag 6 · solo hacia las descargas 3 y 4** — Avanza hasta el final de la línea azul, gira 90° sobre su propio eje y busca el carril nuevo antes de devolver el control al PID.

#### 🚧 Obstáculos
La cámara y el sensor láser se complementan:

- **Sensor láser** — Detiene el vehículo cuando mide `150 mm` o menos en dos lecturas seguidas, y le permite continuar cuando el obstáculo se aleja a más de `190 mm`. Se desactiva durante los cruces, porque el poste del marcador queda cerca, y descarta las lecturas con más de 1.5 s de antigüedad.
- **Cámara** — Busca en una zona frente al vehículo objetos que contrasten con el piso, excluyendo las líneas del carril, y frena si un obstáculo cercano se confirma durante tres imágenes seguidas. Cubre lo que queda fuera del campo de visión de 27° del láser.

#### 📡 Estaciones por infrarrojo
Al detectar la luz de una estación, la ESP32-S3 detiene el vehículo y la Raspberry Pi 5 le indica cuántos pulsos enviar según el destino de la orden. Si la estación responde que no es el destino, el vehículo continúa; si responde que sí, espera hasta que termine la carga o descarga y cambia su estado entre *sin carga* y *con carga*. El protocolo completo se describe en el [Mapa de registros I²C](../Mapa_de_Registros_I2C.md).

#### 🖥️ Interfaz web
Disponible en el puerto `5000` de la Raspberry Pi 5, accesible desde cualquier computador, teléfono o tableta conectado a la misma red. Muestra el video de la cámara con la información del sistema superpuesta: líneas detectadas, error de centrado, estado de la ESP32-S3, velocidad de los motores, distancia del láser, marcador leído, destino y estado del infrarrojo. Permite:

- Mover el vehículo en modo manual con `W` `A` `S` `D` o las flechas, frenar con `Espacio` y activar el modo autónomo con `M`.
- Simular las órdenes de los AprilTags y reiniciar la orden en curso.
- Probar el giro de 90° con `G` para calibrarlo.
- Ajustar en vivo 30 parámetros de navegación y guardarlos en la Raspberry Pi 5.

#### 🛑 Seguridad
- Si la interfaz web deja de comunicarse durante 5 segundos, el vehículo se detiene.
- Si pierde el carril, frena.
- Si la comunicación con una estación falla, el vehículo queda detenido y pasa a modo manual hasta que el operador lo reanude.
- Al cerrar el programa, los motores se detienen y el infrarrojo se apaga.

---

### 🎚️ Parámetros calibrables

Se ajustan en vivo desde el panel *Calibración* de la interfaz web y se guardan en la Raspberry Pi 5:

- **Movimiento** — Velocidad en recta y balance entre motores.
- **Controlador PID** — Ganancias `Kp`, `Ki` y `Kd`.
- **Visión** — Altura de la zona analizada y rangos de detección de los colores azul y rojo.
- **AprilTags** — Tamaño mínimo para aceptar una orden o iniciar un cruce.
- **Tag 7** — Altura de la línea roja para empezar a girar, avance extra, sensibilidad al rojo, fuerza y curva máxima del giro.
- **Tag 6** — Avance antes del giro, velocidad y duración del giro de 90°, búsqueda del carril nuevo.
- **Láser** — Activación y distancia de frenado.
- **Obstáculos con cámara** — Activación, sensibilidad, área mínima, distancia de frenado y ancho de la zona vigilada.

---

### 📄 Archivos

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white) **RASPBERRY_PI_5_MAVI_MAESTRO.py**

Programa principal (versión 25). Está organizado en doce secciones: comunicación I²C, parámetros, visión del carril, controlador PID, AprilTags y órdenes, enlace infrarrojo con las estaciones, cruces, obstáculos, máquina de estados principal, página web, dibujo sobre el video y bucle principal.

![TXT](https://img.shields.io/badge/TXT-6E7781?style=flat-square) **requirements.txt**

Librerías de Python que requiere el programa: NumPy, OpenCV, smbus2, Flask y Picamera2. Se visualiza directamente en GitHub.

---

### 🚀 Ejecución

**1.** Habilitar la comunicación I²C en la Raspberry Pi 5 desde `sudo raspi-config` → *Interface Options* → *I2C*, y verificar que la ESP32-S3 aparece en la dirección `0x08`:

```bash
i2cdetect -y 1
```

**2.** Instalar las librerías:

```bash
pip install -r requirements.txt
```

**3.** Ejecutar el programa:

```bash
python3 mavi_carril_tags.py
```

**4.** Abrir la interfaz web desde un navegador conectado a la misma red: `http://<IP-de-la-Raspberry>:5000`

**Opciones adicionales:**
- `--sin-ir` — Ejecuta el programa sin la comunicación con las estaciones.
- `--diagnostico-ir` — Prueba la comunicación con la ESP32-S3 sin mover el vehículo.

---

<div align="center">
<sub><a href="../README.md">⬅️ Volver a src</a></sub>
</div>