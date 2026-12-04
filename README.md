<div align="center">

# 🤖 M.A.V.I.
### Módulo Autónomo de Visión Inteligente

*Vehículo guiado automáticamente con visión artificial para el transporte interno de cargas*

![Raspberry Pi 5](https://img.shields.io/badge/Raspberry%20Pi%205-C51A4A?style=for-the-badge&logo=raspberrypi&logoColor=white)
![ESP32-S3](https://img.shields.io/badge/ESP32--S3-E7352C?style=for-the-badge&logo=espressif&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![C++](https://img.shields.io/badge/C%2B%2B-00599C?style=for-the-badge&logo=cplusplus&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)
![Fusion 360](https://img.shields.io/badge/Fusion%20360-FF6A00?style=for-the-badge&logo=autodesk&logoColor=white)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24788892.svg)](https://doi.org/10.5281/zenodo.24788892)

**Universidad Tecnológica de Pereira** · Facultad de Tecnología<br>
Ingeniería Mecatrónica · Semestre Integrador 2026-2 · **Grupo 2**

<img src="Evidencias/Foto_03_Vista_Diagonal.jpeg" width="60%">

`Carga de 1 kg` `2 ruedas Mecanum` `Visión artificial` `AprilTags` `Enlace infrarrojo` `PCB propia` `Interfaz web`

[Introducción](#-introducción) ·
[Funcionamiento](#-cómo-funciona) ·
[Resultados](#-resultados) ·
[Videos](#-videos) ·
[Repositorio](#-estructura-del-repositorio) ·
[Equipo](#-equipo)

</div>

---

## 📌 Introducción

**M.A.V.I.** es un vehículo guiado automáticamente (AGV) compacto que transporta cargas de **1 kg** entre dos estaciones de carga y cuatro de descarga, sobre una pista compartida con los vehículos de otros equipos.

Sigue el carril delimitado por una línea azul y una roja, recibe sus destinos mediante **marcadores AprilTag** mostrados en pantallas, gira en los cruces según su destino y se coordina con cada estación mediante un **enlace infrarrojo**. Detecta obstáculos con la cámara y un sensor láser, y se supervisa desde una **interfaz web** accesible por Wi-Fi.

> 💡 **Reto principal:** desplazarse con solo **dos ruedas Mecanum motrices**, cuando este tipo de plataformas suele emplear cuatro. Sin control del desplazamiento lateral, el vehículo se comporta como uno de tracción diferencial y corrige su trayectoria con visión artificial.

El proyecto integra cuatro áreas de la ingeniería mecatrónica:

🔧 **Diseño mecánico** — Estructura de dos pisos con 20 piezas modeladas en Fusion 360 e impresas en PLA y resina tipo ABS.

⚡ **Electrónica y potencia** — PCB propia de dos capas, fabricada en JLCPCB, que distribuye la potencia de una batería LiPo de 7.4 V y conecta el driver de motores y los sensores.

🎛️ **Control y movimiento** — Firmware en la ESP32-S3 que controla los motores, mide su velocidad con encoders, lee el sensor láser y gestiona el enlace infrarrojo.

👁️ **Visión por computador** — Programa en la Raspberry Pi 5 que procesa la imagen de una cámara gran angular de 162° para seguir el carril, leer los AprilTags, resolver los cruces y detectar obstáculos.

---

## 🎯 Objetivo general

Desarrollar un vehículo guiado automáticamente (AGV) compacto, de tracción diferencial con dos ruedas Mecanum y procesamiento distribuido con visión artificial, para el transporte autónomo de cargas de 1 kg entre dos estaciones de carga y cuatro de descarga sobre una pista compartida, antes del 1 de diciembre de 2026.

---

## 📋 Ficha técnica

| Característica | Valor |
|:--|:--|
| 📏 Dimensiones | `250 × 220 × 150 mm` |
| ⚖️ Peso | `≈ 2.05 kg` |
| 📦 Carga nominal | `1 kg` |
| 🛞 Tracción | `2 ruedas Mecanum + 4 apoyos de balín` |
| 🔄 Motores | `JGY-370 · 6 V · 30 RPM` |
| 🔋 Batería | `LiPo 7.4 V · 5000 mAh` |
| 🧠 Procesamiento | `Raspberry Pi 5 + ESP32-S3` |
| 📷 Cámara | `IMX219 · 162°` |
| 📡 Comunicación | `I²C · Infrarrojo · Wi-Fi` |

---

## 🔁 Cómo funciona

Cada viaje sigue el mismo ciclo, sin intervención del operador:

```mermaid
flowchart LR
    A[🏭 Estación de carga] -->|📡 Recibe la carga| B[🏷️ Lee el AprilTag<br/>de destino]
    B --> C[🛣️ Sigue el carril]
    C --> D[🔀 Gira en el cruce<br/>según su destino]
    D --> E[📦 Estación de descarga]
    E -->|📡 Confirma la entrega| F[↩️ Regresa al carril]
```

Durante todo el recorrido, el sensor láser y la cámara vigilan el frente del vehículo: si aparece un obstáculo, el vehículo frena y reanuda la marcha cuando el camino queda libre.

---

## 🧠 Arquitectura

```mermaid
flowchart LR
    CAM[📷 Cámara IMX219] -->|CSI| RPI[🍓 Raspberry Pi 5<br/>Visión y decisiones]
    RPI <-->|I²C| ESP[🧠 ESP32-S3<br/>Control de bajo nivel]
    ESP -->|PWM| DRV[⚙️ Driver TB6612FNG]
    DRV --> MOT[🔄 Motores JGY-370]
    MOT -->|Encoders| ESP
    LAS[📏 Láser VL53L1X] -->|I²C| ESP
    ESP <-->|Infrarrojo| EST[🏭 Estaciones]
    RPI <-->|Wi-Fi| WEB[🖥️ Interfaz web]
```

El trabajo se distribuye en dos niveles. La **Raspberry Pi 5** analiza la imagen, decide cómo debe moverse el vehículo y a qué estación dirigirse. La **ESP32-S3** ejecuta las órdenes sobre los motores, mide la velocidad y la distancia, y se comunica con las estaciones. Ambas tarjetas intercambian información por I²C mediante un protocolo propio que verifica cada mensaje.

---

## 📈 Resultados

Pruebas finales en la pista del laboratorio, en modo autónomo:

| Prueba | Resultado |
|:--|:--|
| 🛣️ Seguimiento del carril | **8 vueltas** seguidas sin salir del carril |
| 🏷️ Lectura de AprilTags | **100 %** de lecturas correctas en marcha |
| 📡 Enlace con las estaciones | Código correcto en **todas** las estaciones probadas |
| 🚧 Obstáculos | Frena a unos **15 cm** y reanuda al despejarse |
| ⚡ Velocidad promedio | **0.085 m/s**, cerca del 90 % de la máxima teórica |
| 💪 Capacidad | Lleva **1 kg** y llegó a mover **2 kg** |
| 🔋 Autonomía | Cerca de **1.5 h** con una carga de la batería |

---

## 🎬 Videos

<div align="center">

<a href="https://www.youtube.com/watch?v=5a0ScgApQOE"><img src="https://img.youtube.com/vi/5a0ScgApQOE/hqdefault.jpg" width="31%"></a>
<a href="https://www.youtube.com/watch?v=PiZaUQ3qnnI"><img src="https://img.youtube.com/vi/PiZaUQ3qnnI/hqdefault.jpg" width="31%"></a>
<a href="https://www.youtube.com/watch?v=9Jm_rXZ9dEY"><img src="https://img.youtube.com/vi/9Jm_rXZ9dEY/hqdefault.jpg" width="31%"></a>

<sub>🛣️ Seguimiento del carril · 🔀 Giro en el cruce · 🚧 Frenado con el sensor láser</sub>

</div>

Las fotografías del vehículo y la descripción de cada video se encuentran en [Evidencias](Evidencias/).

---

## 📂 Estructura del repositorio

📄 **[documentación](documentación/)** — Acta de constitución, propuesta formal, cronograma, ruta crítica, bitácoras, informe final, artículo HardwareX, manual de usuario y presentación final.

⚡ **[diseño electrónico](diseño%20electrónico/)** — Diagramas y tabla de conexiones, esquemático, diseño de la PCB, archivos de fabricación y fotografía de la placa.

🔧 **[diseño mecánico](diseño%20mecánico/)** — Ensamble del vehículo y sus 20 piezas en planos, modelos de Fusion 360 y STEP, y archivos de impresión 3D.

💻 **[src](src/)** — Programa de la Raspberry Pi 5, firmware de la ESP32-S3 y mapa de registros de la comunicación I²C.

🎬 **[Evidencias](Evidencias/)** — Fotografías y videos del vehículo en operación.

📺 **[aporte estaciones](aporte%20estaciones/)** — Pantallas dinámicas de AprilTags desarrolladas por el grupo para las estaciones de carga y descarga de la pista.

---

## 🛠️ Materiales y tecnologías

<details>
<summary><b>⚡ Componentes electrónicos</b></summary>
<br>

- **Raspberry Pi 5** `8 GB` — Visión artificial, toma de decisiones e interfaz web.
- **ESP32-S3** `N16R8` — Control de motores, lectura de sensores y enlace infrarrojo.
- **Cámara IMX219-160** `8 MP · 162°` — Captura de la pista y los AprilTags.
- **Driver TB6612FNG** `Puente H doble` — Control de los motores.
- **Motorreductores JGY-370** `6 V · 30 RPM · x2` — Tracción, con encoder integrado.
- **Batería LiPo** `7.4 V · 5000 mAh` — Alimentación del sistema.
- **Regulador XL4016** `7.4 V → 5.1 V` — Alimentación de la electrónica de control.
- **Sensor láser VL53L1X** `Hasta 4 m` — Detección de obstáculos al frente.
- **Par infrarrojo** `Emisor + receptor` — Comunicación con las estaciones.
- **Interruptor de llave** `ON / OFF` — Encendido general del sistema.

El detalle completo se encuentra en [diseño electrónico](diseño%20electrónico/).

</details>

<details>
<summary><b>🔧 Fabricación mecánica</b></summary>
<br>

- **Estructura, carcasa y soportes** `PLA` — Impresión 3D por filamento.
- **Acoples y soportes de motores y ruedas locas** `Resina tipo ABS` — Impresión 3D en resina, por su precisión en piezas pequeñas sometidas a esfuerzo.
- **Ruedas Mecanum** `60 mm · x2` — Rodillos a 45°.
- **Apoyos de balín** `x4` — Estabilidad del chasis.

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
- **Cortadora láser** — Prototipo en MDF.
- **Microsoft 365** — Documentación, presentaciones y cronograma.

</details>

---

## 📚 Asignaturas relacionadas

- **Programación** — Firmware en C++ y software en Python.
- **Electrónica analógica y digital** — Sensores, lógica de 3.3 V y bus I²C.
- **Electrónica de potencia** — Regulación de voltaje y control de motores.
- **Inteligencia artificial** — Visión por computador para la navegación.
- **Automatización industrial** — Concepto de AGV para logística interna.
- **Dibujo técnico** — Modelado CAD y planos de las piezas.

---

## 🌱 Beneficios

- Demuestra a escala el funcionamiento del transporte interno automatizado en manufactura y logística.
- Integra en un solo prototipo mecánica, electrónica, control, programación y visión artificial.
- Ofrece una plataforma de bajo costo que resuelve con visión artificial las limitaciones de una configuración con solo dos ruedas Mecanum.
- Documenta todo el proceso de forma abierta, para que el vehículo pueda estudiarse, replicarse o modificarse a partir de este repositorio.

---

## 📊 Estado del proyecto

🔧 **Diseño mecánico** ![Finalizado](https://img.shields.io/badge/-Finalizado-2EA44F?style=flat-square)<br>
20 piezas diseñadas, documentadas en planos e impresas; ensamble completo del vehículo.

⚡ **Diseño electrónico** ![Finalizado](https://img.shields.io/badge/-Finalizado-2EA44F?style=flat-square)<br>
PCB diseñada, fabricada en JLCPCB, soldada y probada en el vehículo.

💻 **Control y software** ![Funcional](https://img.shields.io/badge/-Funcional-2EA44F?style=flat-square)<br>
Seguimiento del carril, controlador PID, órdenes por AprilTag, giros en los cruces, enlace infrarrojo, frenado por láser y cámara, e interfaz web en funcionamiento.

📄 **Documentación** ![Finalizado](https://img.shields.io/badge/-Finalizado-2EA44F?style=flat-square)<br>
Acta de constitución, propuesta formal, cronograma, ruta crítica, bitácoras, informe final, artículo HardwareX, manual de usuario y presentación final.

🔜 **Trabajo futuro**<br>
Integrar el paro de emergencia con los finales de carrera, la celda de carga y el giroscopio BMI270, cuyas conexiones ya están previstas en la PCB.

---

## 👥 Equipo

- **Juan Miguel Noreña Londoño** — Líder técnico · Electrónica
- **Sara Edith Perilla Rincón** — Diseño mecánico
- **Edwar Alfonso León López** — Programación
- **Laura Valentina Paramero López** — Documentación

### 🎓 Docentes

- **Edward Andrés González Ríos** — Proyecto Integrador II
- **Carlos Andrés Rodríguez Pérez** — Proyecto Integrador I
- **Angie Tatiana Rengifo Oviedo** — Formación Integral

**Director del programa:** Osiel Arbeláez Salazar

---

## 📜 Licencias

![MIT](https://img.shields.io/badge/Software-MIT-2EA44F?style=flat-square)
![CERN-OHL-S-2.0](https://img.shields.io/badge/Hardware-CERN--OHL--S--2.0-1F6FB2?style=flat-square)
![CC BY-SA 4.0](https://img.shields.io/badge/Documentaci%C3%B3n-CC%20BY--SA%204.0-EF9421?style=flat-square)

- **Software** (`src` y códigos de `aporte estaciones`) — [Licencia MIT](LICENSE).
- **Hardware** (`diseño mecánico` y `diseño electrónico`) — [Licencia CERN-OHL-S-2.0](LICENSE-HARDWARE).
- **Documentación** — [Licencia CC BY-SA 4.0](LICENSE-DOCS).

<div align="center">
<br>
<sub>Universidad Tecnológica de Pereira · Ingeniería Mecatrónica · 2026</sub>
</div>