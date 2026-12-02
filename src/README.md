<div align="center">

# 💻 Software

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![C++](https://img.shields.io/badge/C%2B%2B-00599C?style=for-the-badge&logo=cplusplus&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)
![I2C](https://img.shields.io/badge/Comunicaci%C3%B3n-I%C2%B2C-1F6FB2?style=for-the-badge)
![Estado](https://img.shields.io/badge/Estado-Funcional-2EA44F?style=for-the-badge)

Código fuente de M.A.V.I. El software se divide entre dos tarjetas que trabajan de forma coordinada: la Raspberry Pi 5, encargada de la visión artificial y la toma de decisiones, y la ESP32-S3, responsable de los motores, los sensores y la comunicación con las estaciones.

</div>

---

### 🧠 Arquitectura

```mermaid
flowchart LR
    subgraph RPI[🍓 Raspberry Pi 5 · Python]
        VIS[Visión artificial] --> DEC[Toma de decisiones]
        DEC --> WEB[Interfaz web]
    end
    subgraph ESP[🧠 ESP32-S3 · C++]
        MOT[Control de motores]
        SEN[Encoders y láser]
        IR[Infrarrojo]
    end
    DEC -->|Velocidades y órdenes IR| MOT
    SEN -->|Telemetría| DEC
    IR <-->|Pulsos| EST[🏭 Estaciones]
    IR -->|Estado IR| DEC
```

La **Raspberry Pi 5** actúa como maestro: analiza la imagen de la cámara, decide cómo moverse y a qué estación dirigirse. La **ESP32-S3** actúa como esclavo: ejecuta las órdenes sobre los motores, mide la velocidad y la distancia, y se comunica con las estaciones por infrarrojo.

Ambas tarjetas se comunican por I²C siguiendo un protocolo propio, documentado en el [Mapa de registros I²C](Mapa_de_Registros_I2C.md).

---

### 📂 Contenido de la carpeta

🍓 **[01_Raspberry_Pi](01_Raspberry_Pi/)** — Programa de visión y navegación (V25): seguimiento del carril, controlador PID, órdenes por AprilTag, cruces, obstáculos con cámara y láser, e interfaz web.

🧠 **[02_ESP32](02_ESP32/)** — Firmware de control de motores, medición de velocidad, sensor láser y comunicación infrarroja con las estaciones.

🔗 **[Mapa_de_Registros_I2C.md](Mapa_de_Registros_I2C.md)** — Protocolo de comunicación entre la Raspberry Pi 5 y la ESP32-S3, y secuencia de comunicación con las estaciones.

---

### ✨ Funcionalidades implementadas

✅ Seguimiento del carril azul y rojo mediante visión artificial
✅ Control de trayectoria con controlador PID
✅ Órdenes de carga y descarga mediante AprilTags
✅ Giros a la izquierda en los cruces marcados con los tags 6 y 7
✅ Comunicación con las estaciones por infrarrojo
✅ Detección de obstáculos con la cámara y frenado con el sensor láser VL53L1X
✅ Medición de velocidad de las ruedas con encoders
✅ Interfaz web con video en vivo, control manual, simulación de órdenes y calibración
✅ Frenado de seguridad ante pérdida del carril, de la conexión o fallos de comunicación

---

### 🛠️ Tecnologías

- **Python** `Raspberry Pi 5` — Lenguaje del programa de visión y navegación.
- **OpenCV** `Visión artificial` — Procesamiento de imagen y detección de AprilTags.
- **Flask** `Servidor web` — Interfaz de control y calibración desde el navegador.
- **C++ / Arduino** `ESP32-S3` — Firmware de control de bajo nivel.
- **smbus2** `I²C` — Comunicación entre la Raspberry Pi 5 y la ESP32-S3.
- **VL53L1X (Pololu)** `Láser` — Librería del sensor de distancia.

---

<div align="center">
<sub><a href="../README.md">⬅️ Volver al inicio</a></sub>
</div>