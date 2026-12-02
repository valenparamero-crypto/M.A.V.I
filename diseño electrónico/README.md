<div align="center">

# ⚡ Diseño electrónico

![Fusion 360](https://img.shields.io/badge/Fusion%20360-FF6A00?style=for-the-badge&logo=autodesk&logoColor=white)
![ESP32-S3](https://img.shields.io/badge/ESP32--S3-E7352C?style=for-the-badge&logo=espressif&logoColor=white)
![Raspberry Pi 5](https://img.shields.io/badge/Raspberry%20Pi%205-C51A4A?style=for-the-badge&logo=raspberrypi&logoColor=white)
![JLCPCB](https://img.shields.io/badge/Fabricado%20en-JLCPCB-1F6FB2?style=for-the-badge)
![Estado](https://img.shields.io/badge/Estado-Finalizado-2EA44F?style=for-the-badge)

Sistema electrónico de M.A.V.I., integrado en una placa de circuito impreso propia que concentra la distribución de potencia, el control de los motores y la conexión de los sensores del vehículo.

<img src="05_Evidencia/NOMBRE_DE_LA_FOTO" width="70%">

<sub>PCB de M.A.V.I. fabricada y soldada</sub>

</div>

---

### 🧠 Arquitectura

El sistema trabaja en dos niveles. La **Raspberry Pi 5** procesa la imagen de la cámara, identifica la pista, los AprilTags y los obstáculos, y decide hacia dónde moverse. La **ESP32-S3** recibe esas órdenes, controla los motores, lee los sensores y se comunica con las estaciones por infrarrojo.

```mermaid
flowchart LR
    CAM[📷 Cámara IMX219] -->|CSI| RPI[🍓 Raspberry Pi 5]
    RPI <-->|I²C · SDA 9 / SCL 8| ESP[🧠 ESP32-S3]
    ESP -->|PWM · GPIO 10–16| DRV[⚙️ Driver TB6612FNG]
    DRV --> MOT[🔄 Motores JGY-370]
    MOT -->|Encoders · GPIO 4, 5, 7, 17| ESP
    TOF[📏 VL53L1X] -->|I²C secundario · GPIO 40 / 41| ESP
    IR[📡 Par infrarrojo] <-->|GPIO 1 / 2| ESP
```

La asignación completa de pines se encuentra en la [Tabla de conexiones](01_Diagramas/Tabla_de_Conexiones.pdf).

---

### 🔋 Alimentación

```mermaid
flowchart LR
    BAT[🔋 Batería LiPo 7.4 V] --> KEY[🔑 Interruptor de llave]
    KEY --> DRV[⚙️ Driver TB6612FNG]
    KEY --> REG[⚡ Regulador XL4016]
    DRV --> MOT[🔄 Motores]
    REG -->|5.1 V| RPI[🍓 Raspberry Pi 5]
    REG -->|5.1 V| ESP[🧠 ESP32-S3]
    ESP -->|3.3 V| SEN[📟 Sensores y encoders]
```

El interruptor corta únicamente el positivo de la batería, y desde allí la energía se divide en dos ramas. La rama de potencia alimenta los motores a través del driver; la rama lógica pasa por el regulador XL4016, que entrega 5.1 V a las tarjetas de procesamiento. Separar ambas ramas evita que la Raspberry Pi 5 se reinicie por caídas de voltaje durante el arranque de los motores.

- `7.4 V` — Potencia de los motores.
- `5.1 V` — Raspberry Pi 5, ESP32-S3 y lógica del driver.
- `3.3 V` — Encoders, sensor láser y receptor infrarrojo, desde la ESP32-S3.

---

### 🟩 La placa

`2 capas` `1.6 mm` `99.45 × 118.35 mm` `Máscara negra` `Diseñada en Fusion 360` `Fabricada en JLCPCB`

La PCB reemplaza el cableado en protoboard, cuyos falsos contactos llegaron a interrumpir la comunicación entre las tarjetas, por pistas y conectores fijos. Cada conector está identificado en la serigrafía de la placa:

- `VOLTAJES` · `IN-5` · `IN-12` · `OUTPUT-12` — Entrada y distribución de potencia.
- `ENCODER-1` · `ENCODER-2` — Motor y encoder derecho e izquierdo.
- `VL53L1` — Sensor láser.
- `TRASMISOR` · `X1` — Emisor y receptor infrarrojo.
- `JP1` — Conector de 40 pines hacia la Raspberry Pi 5.
- `BMI` · `GALGA` · `S1` — Giroscopio, celda de carga y paro de emergencia, previstos para una versión futura.

---

### 🧩 Componentes

#### 🧠 Procesamiento
- **Raspberry Pi 5** `8 GB` — Visión artificial, toma de decisiones e interfaz web.
- **ESP32-S3** `N16R8` — Control de motores, lectura de sensores y enlace infrarrojo.

#### 🔋 Potencia
- **Batería LiPo** `7.4 V · 5000 mAh` — Fuente de energía del sistema.
- **Interruptor de llave** `ON / OFF` — Encendido general; la llave evita activaciones accidentales.
- **Regulador XL4016** `7.4 V → 5.1 V` — Alimentación de la electrónica de control.

#### ⚙️ Actuadores
- **Driver TB6612FNG** `Puente H doble` — Controla velocidad y sentido de giro de los motores, con señales PWM de 20 kHz.
- **Motorreductores JGY-370** `6 V · 30 RPM · x2` — Mueven las ruedas; sus encoders miden el giro de cada una.

#### 📟 Sensores
- **Cámara IMX219-160** `8 MP · 162°` — Captura la pista, los AprilTags y los obstáculos.
- **Sensor láser VL53L1X** `Hasta 4 m · 27°` — Mide la distancia a los obstáculos frente al vehículo.
- **Par infrarrojo** `Emisor + receptor` — Intercambio de señales con las estaciones de carga y descarga.

#### 🔌 Conexión y pasivos
- **Borneras de tornillo** — Sujeción firme de los cables de potencia y del transmisor infrarrojo.
- **Conectores tipo header** — Conexión de encoders, sensores y Raspberry Pi 5.
- **Resistencia** `150 Ω` — En serie con el emisor infrarrojo, limita su corriente.
- **Trimmer** `10 kΩ` — Entre la señal del receptor infrarrojo y tierra, ajusta su lectura.
- **Cable plano con conector IDC** — Comunica la PCB con la Raspberry Pi 5.
- **Cable de potencia de silicona** — Lleva la corriente de la batería al regulador y al driver.

#### 🔜 Previstos para una versión futura
La PCB conserva los conectores y la tabla de conexiones mantiene la asignación de pines de estos elementos, que no alcanzaron a integrarse:

- **Giroscopio BMI270** `SPI` — Medición de giros y aceleraciones.
- **Celda de carga 3 kg + HX711** — Medición de la carga transportada.
- **Finales de carrera** `GPIO 48` — Paro de emergencia al presionar el parachoques.
- **Ventilador** `5 V` — Refrigeración del regulador.

---

### 📂 Contenido de la carpeta

📐 **[01_Diagramas](01_Diagramas/)** — Árbol de conexiones y tabla de conexiones pin a pin.

🔌 **[02_Esquematico](02_Esquematico/)** — Esquema eléctrico en Fusion 360, formato Eagle y PDF.

🟩 **[03_PCB](03_PCB/)** — Diseño de la placa, modelo 3D e imágenes renderizadas.

🏭 **[04_Fabricación](04_Fabricaci%C3%B3n/)** — Archivos Gerber y lista de materiales (BOM).

📷 **[05_Evidencia](05_Evidencia/)** — Registro fotográfico de la placa fabricada.

---

### 📊 Estado del módulo

✅ Diagramas y tabla de conexiones · ✅ Esquemático · ✅ Diseño de la PCB · ✅ Fabricación · ✅ Soldadura y pruebas

---

<div align="center">
<sub><a href="../README.md">⬅️ Volver al inicio</a></sub>
</div>