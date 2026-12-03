<div align="center">

# 📺 Aporte a las estaciones

![ESP32-C3](https://img.shields.io/badge/ESP32--C3-E7352C?style=for-the-badge&logo=espressif&logoColor=white)
![C++](https://img.shields.io/badge/C%2B%2B-00599C?style=for-the-badge&logo=cplusplus&logoColor=white)
![Bluetooth LE](https://img.shields.io/badge/Bluetooth%20LE-0082FC?style=for-the-badge&logo=bluetooth&logoColor=white)
![AprilTag](https://img.shields.io/badge/AprilTag-tag36h11-6E7781?style=for-the-badge)
![Estado](https://img.shields.io/badge/Estado-Finalizado-2EA44F?style=for-the-badge)

Pantallas dinámicas de AprilTags desarrolladas por el Grupo 2 para las estaciones de carga y descarga de la pista. Indican a cualquier vehículo de la pista a qué estación debe dirigirse, y el tag mostrado se cambia en segundos desde un celular por Bluetooth.

<img src="04_Evidencias_Pantallas_Dinamicas/Foto_05_Pantalla_En_Estacion.jpeg" width="35%">

<sub>Pantalla dinámica montada en su estación</sub>

</div>

---

### 🎯 Qué se aportó

El Grupo 2 tuvo a cargo las **dos pantallas dinámicas** de la pista:

- **Pantalla de carga** — Al inicio de la pista. Indica a qué estación de carga debe ir el vehículo.
- **Pantalla de descarga** — Al final de las estaciones de carga. Indica a qué estación de descarga debe llevar la carga.

El trabajo incluyó la programación, la soldadura de los componentes sobre baquelita universal y las pruebas de funcionamiento.

`ESP32-C3` `Pantalla TFT 3.5" ILI9488` `320 × 480 px` `Bus SPI` `Bluetooth LE` `Brillo por PWM`

---

### ⚙️ Cómo funciona

```mermaid
flowchart LR
    CEL[📱 Celular<br/>App de terminal BLE] -->|Bluetooth LE| ESP[🧠 ESP32-C3<br/>Interpreta la orden]
    ESP -->|Bus SPI| TFT[📺 Pantalla TFT<br/>Dibuja el tag]
    TFT -->|Imagen| CAM[📷 Cámara del AGV<br/>Va a la estación]
    ESP -.->|Confirmación| CEL
```

Cada tag se guarda en la memoria del microcontrolador como una imagen en blanco y negro de 280 × 280 px. Al recibir una orden del celular, la ESP32-C3 dibuja el tag correspondiente en la pantalla y responde con un mensaje de confirmación.

---

### 🏷️ Tags por estación

- **Pantalla de carga** — Botón M1 → Carga 1 · `Tag 13` · Botón M2 → Carga 2 · `Tag 12`
- **Pantalla de descarga** — M1 → Descarga 1 · `Tag 8` · M2 → Descarga 2 · `Tag 9` · M3 → Descarga 3 · `Tag 10` · M4 → Descarga 4 · `Tag 11`

---

### 📂 Contenido de la carpeta

📄 **[01_Documento](01_Documento/)**

![PDF](https://img.shields.io/badge/PDF-EC1C24?style=flat-square&logo=adobeacrobatreader&logoColor=white) **Documento_Pantallas_Dinamicas.pdf**
Documento en normas APA 7 que explica el aporte completo: materiales, conexiones, funcionamiento, asignación de tags, problemas resueltos y resultados. Se visualiza directamente en GitHub.

🔌 **[02_Esquema_Electronico](02_Esquema_Electronico/)**

![PDF](https://img.shields.io/badge/PDF-EC1C24?style=flat-square&logo=adobeacrobatreader&logoColor=white) **Diagrama_de_Bloques_Qr_Dinamicos.pdf**
Diagrama de bloques de las conexiones entre la ESP32-C3 y la pantalla TFT: pines del bus SPI, reinicio, retroiluminación y alimentación por USB tipo C. Se visualiza directamente en GitHub.

💻 **[03_Codigo](03_Codigo/)**

![Arduino](https://img.shields.io/badge/.ino-00878F?style=flat-square&logo=arduino&logoColor=white) **QRDinamico_Est_Carga.ino**
Programa de la pantalla de carga. Muestra los Tags 13 y 12 según la orden recibida por Bluetooth y regula el brillo de la pantalla.

![Arduino](https://img.shields.io/badge/.ino-00878F?style=flat-square&logo=arduino&logoColor=white) **QRDinamico_Est_Descarga.ino**
Programa de la pantalla de descarga. Muestra los Tags 8, 9, 10 y 11 según la orden recibida y regula el brillo de la pantalla.

Para cargarlos en la ESP32-C3 se requiere la librería **TFT_eSPI**, configurada con los pines del diagrama. Al abrir un código, Arduino IDE puede pedir moverlo a una carpeta con su mismo nombre; basta con aceptar.

📷 **[04_Evidencias_Pantallas_Dinamicas](04_Evidencias_Pantallas_Dinamicas/)** — Registro fotográfico del proceso:

<p align="center">
  <img src="04_Evidencias_Pantallas_Dinamicas/Foto_01_Soldadura_Baquelita.jpeg" width="18%">
  <img src="04_Evidencias_Pantallas_Dinamicas/Foto_02_Conexion_Pantalla.jpeg" width="18%">
  <img src="04_Evidencias_Pantallas_Dinamicas/Foto_03_Primer_Encendido.jpeg" width="18%">
  <img src="04_Evidencias_Pantallas_Dinamicas/Foto_04_Tag_En_Pantalla.jpeg" width="18%">
  <img src="04_Evidencias_Pantallas_Dinamicas/Foto_05_Pantalla_En_Estacion.jpeg" width="18%">
</p>

<p align="center"><sub>Soldadura · Conexión · Primer encendido · Prueba del tag · Pantalla en su estación</sub></p>

> El soporte de la pantalla que aparece en la última foto no fue elaborado por el Grupo 2.

---

<div align="center">
<sub><a href="../README.md">⬅️ Volver al inicio</a></sub>
</div>