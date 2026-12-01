<div align="center">

# 🤖 M.A.V.I.
### Módulo Autónomo de Visión Inteligente

*Vehículo Guiado Automáticamente (AGV) con plataforma holonómica y visión artificial*

![Raspberry Pi 5](https://img.shields.io/badge/Raspberry%20Pi%205-C51A4A?style=for-the-badge&logo=raspberrypi&logoColor=white)
![ESP32-S3](https://img.shields.io/badge/ESP32--S3-E7352C?style=for-the-badge&logo=espressif&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![C++](https://img.shields.io/badge/C%2B%2B-00599C?style=for-the-badge&logo=cplusplus&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)
![Fusion 360](https://img.shields.io/badge/Fusion%20360-FF6A00?style=for-the-badge&logo=autodesk&logoColor=white)
![Licencia MIT](https://img.shields.io/badge/Licencia-MIT-2EA44F?style=for-the-badge)

**Universidad Tecnológica de Pereira** · Facultad de Tecnología
Ingeniería Mecatrónica · Semestre Integrador 2026-2 · **Grupo 2**

`Carga de hasta 1 kg` `Seguimiento de carril` `14 AprilTags` `PCB propia` `20 piezas impresas en 3D` `Interfaz web`

[Introducción](#-introducción) ·
[Arquitectura](#-arquitectura) ·
[Repositorio](#-estructura-del-repositorio) ·
[Tecnologías](#%EF%B8%8F-materiales-y-tecnologías) ·
[Estado](#-estado-del-proyecto) ·
[Equipo](#-equipo)

</div>

---

## 📌 Introducción

**M.A.V.I.** es un vehículo guiado automáticamente diseñado para el transporte interno de cargas de hasta **1 kg** entre estaciones de carga y descarga, sobre una pista compartida. El vehículo sigue el carril delimitado por una línea azul y una roja, reconoce cada estación y cada cruce mediante **AprilTags**, y ajusta continuamente su trayectoria con un controlador PID. Una **interfaz web** permite supervisar el vehículo en tiempo real, controlarlo de forma manual o autónoma y calibrar sus parámetros desde cualquier navegador.

El proyecto integra cuatro áreas de la ingeniería mecatrónica:

🔧 **Diseño mecánico** — Estructura de 20 piezas modeladas en Fusion 360 e impresas en PLA y resina, con dos ruedas Mecanum de tracción diferencial y cuatro ruedas locas de apoyo.

⚡ **Electrónica y potencia** — PCB propia de dos capas, fabricada en JLCPCB, que integra la distribución de potencia desde una batería LiPo de 7.4 V, el driver de motores y la conexión de todos los sensores.

🎛️ **Control y movimiento** — Firmware en la ESP32-S3 que controla los motores, mide su velocidad con encoders y vigila la comunicación con la unidad central.

👁️ **Visión por computador** — Programa en la Raspberry Pi 5 que procesa la imagen de una cámara gran angular de 162° para seguir el carril, reconocer los AprilTags y tomar las decisiones de navegación.

---

## 🎯 Objetivo general

Desarrollar un vehículo guiado automáticamente (AGV) que integre una plataforma holonómica y visión artificial, con capacidad para transportar cargas de hasta 1 kg entre estaciones predefinidas de carga y descarga en una pista compartida, antes de finalizar el semestre académico 2026-2.

---

## 🧠 Arquitectura

```mermaid
flowchart LR
    CAM[📷 Cámara IMX219] -->|CSI| RPI[🍓 Raspberry Pi 5<br/>Visión y decisiones]
    RPI <-->|I²C| ESP[🧠 ESP32-S3<br/>Control de bajo nivel]
    ESP -->|PWM| DRV[⚙️ Driver TB6612FNG]
    DRV --> MOT[🔄 Motores JGY-370]
    MOT -->|Encoders| ESP
    RPI <-->|Wi-Fi| WEB[🖥️ Interfaz web]
    BAT[🔋 Batería LiPo 7.4 V] --> PCB[🟩 PCB M.A.V.I.]
    PCB --> RPI
    PCB --> ESP
    PCB --> DRV
```

El sistema distribuye el trabajo en dos niveles. La **Raspberry Pi 5** analiza la imagen, decide cómo debe moverse el vehículo y envía las órdenes de velocidad. La **ESP32-S3** ejecuta esas órdenes sobre los motores y devuelve la velocidad medida. Ambas tarjetas se comunican por I²C mediante un protocolo propio con verificación de mensajes.

---

## 📂 Estructura del repositorio

📄 **[documentación](documentación/)** — Acta de constitución, propuesta formal, diagrama de Gantt, ruta crítica (CPM) y bitácoras de planeación y ejecución.

⚡ **[diseño electrónico](diseño%20electrónico/)** — Diagramas y tabla de conexiones, esquemático, diseño de la PCB, archivos de fabricación y evidencias.

🔧 **[diseño mecánico](diseño%20mecánico/)** — Ensamble del vehículo, planos, modelos en Fusion 360 y STEP, y archivos de impresión 3D.

💻 **[src](src/)** — Código de la Raspberry Pi 5 y de la ESP32-S3, junto con el mapa de registros de la comunicación I²C.

---

## 🛠️ Materiales y tecnologías

<details>
<summary><b>⚡ Componentes electrónicos</b></summary>
<br>

- **Raspberry Pi 5** `8 GB` — Visión artificial y toma de decisiones.
- **ESP32-S3** `N16R8` — Control de motores y lectura de sensores.
- **Cámara IMX219-160** `8 MP · 162°` — Captura de la pista y los AprilTags.
- **Driver TB6612FNG** `Puente H doble` — Control de los motores.
- **Motorreductores JGY-370** `6 V · 100 RPM · x2` — Tracción, con encoder integrado.
- **Batería LiPo** `7.4 V · 5000 mAh` — Alimentación del sistema.
- **Regulador XL4016** `7.4 V → 5.1 V` — Alimentación de la electrónica de control.
- **Giroscopio BMI270** `SPI` — Medición de giros y aceleraciones.
- **Sensor láser VL53L1X** `Hasta 4 m` — Medición de distancia a obstáculos.
- **Celda de carga + HX711** `3 kg` — Detección de la carga.
- **Par infrarrojo** `Emisor + receptor` — Comunicación con las estaciones.
- **Final de carrera** `Parachoques` — Paro ante impactos.
- **Interruptor de llave** `ON / OFF` — Encendido general del sistema.

El detalle completo se encuentra en [diseño electrónico](diseño%20electrónico/).

</details>

<details>
<summary><b>🔧 Fabricación mecánica</b></summary>
<br>

- **Piezas estructurales** `PLA` — Impresión 3D por filamento.
- **Piezas de precisión** `Resina` — Impresión 3D en resina.
- **Ruedas Mecanum** `60 mm · x2` — Rodillos a 45°.
- **Ruedas locas de balín** `x4` — Apoyo y estabilidad.

El detalle de cada pieza se encuentra en [diseño mecánico](diseño%20mecánico/).

</details>

<details>
<summary><b>💻 Herramientas</b></summary>
<br>

- **Autodesk Fusion 360** — Diseño mecánico y diseño de la PCB.
- **JLCPCB** — Fabricación de la PCB.
- **Python · OpenCV · Flask** — Visión artificial e interfaz web.
- **C++ · Arduino IDE** — Firmware de la ESP32-S3.
- **Visual Studio Code** — Desarrollo y conexión remota a la Raspberry Pi 5.
- **Git · GitHub** — Control de versiones y trabajo colaborativo.
- **Impresoras 3D** `FDM y resina` — Fabricación de piezas.
- **Cortadora láser** — Prototipos en MDF.
- **Microsoft Word · PowerPoint · Excel** — Documentación, presentaciones y cronograma.

</details>

---

## 📚 Asignaturas relacionadas

- **Programación** — Firmware en C++ y software en Python.
- **Electrónica analógica y digital** — Sensores, lógica de 3.3 V y buses I²C y SPI.
- **Electrónica de potencia** — Regulación de voltaje y control de motores.
- **Inteligencia artificial** — Visión por computador para la navegación.
- **Automatización industrial** — Concepto de AGV para logística interna.
- **Dibujo técnico** — Modelado CAD y planos de las piezas.

---

## 🌱 Beneficios esperados

- Demostrar a escala el funcionamiento del transporte interno automatizado en manufactura y logística.
- Integrar en un solo prototipo mecánica, electrónica, control, programación y visión artificial.
- Ofrecer una arquitectura modular, basada en Raspberry Pi 5 y ESP32-S3, que pueda reutilizarse o ampliarse.
- Documentar todo el proceso para que el vehículo pueda replicarse a partir de este repositorio.

---

## 📊 Estado del proyecto

🔧 **Diseño mecánico** ![Finalizado](https://img.shields.io/badge/-Finalizado-2EA44F?style=flat-square)
20 piezas diseñadas, documentadas en planos e impresas; ensamble completo del vehículo.

⚡ **Diseño electrónico** ![Finalizado](https://img.shields.io/badge/-Finalizado-2EA44F?style=flat-square)
PCB diseñada, fabricada en JLCPCB, soldada y probada en el vehículo.

💻 **Control y software** ![En desarrollo](https://img.shields.io/badge/-En%20desarrollo-F2A900?style=flat-square)
Seguimiento del carril, controlador PID, reconocimiento de AprilTags, interfaz web y comunicación I²C en funcionamiento; integración de sensores al firmware en curso.

📄 **Documentación** ![Finalizado](https://img.shields.io/badge/-Finalizado-2EA44F?style=flat-square)
Acta de constitución, propuesta formal, cronograma, ruta crítica y bitácoras del proyecto.

---

## 👥 Equipo

- **Juan Miguel Noreña** — Líder técnico · Electrónica
- **Sara Edith Perilla** — Diseño mecánico
- **Edwar Alfonso León** — Programación
- **Laura Valentina Paramero** — Documentación

### 🎓 Docentes

- **Edward Andrés González Ríos** — Proyecto Integrador II
- **Carlos Andrés Rodríguez Pérez** — Proyecto Integrador I
- **Angie Tatiana Rengifo Oviedo** — Formación Integral

---

## 📜 Licencia

Este proyecto se distribuye bajo la licencia **MIT**. Consulta el archivo [`LICENSE`](LICENSE) para más información.

<div align="center">
<br>
<sub>Universidad Tecnológica de Pereira · Ingeniería Mecatrónica · 2026</sub>
</div>