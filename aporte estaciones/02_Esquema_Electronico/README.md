<div align="center">

# 🔌 Esquema electrónico

![PDF](https://img.shields.io/badge/PDF-EC1C24?style=for-the-badge&logo=adobeacrobatreader&logoColor=white)

Conexión entre el microcontrolador ESP32-C3 y la pantalla TFT de 3.5" de cada pantalla dinámica.

</div>

---

### 👁️ Visualización

![PDF](https://img.shields.io/badge/PDF-EC1C24?style=flat-square&logo=adobeacrobatreader&logoColor=white) **Diagrama_de_Bloques_Qr_Dinamicos.pdf**

Diagrama de bloques que muestra la alimentación de la ESP32-C3 con 5 V por su puerto USB tipo C y la conexión de cada pin de la pantalla con su pin correspondiente en el microcontrolador. Es la referencia para soldar los componentes sobre la baquelita y para configurar los pines en el código. Se visualiza directamente en GitHub.

---

### 📌 Conexiones

- `CS` → `GPIO7` — Selección del dispositivo en el bus SPI.
- `RESET` → `GPIO10` — Reinicio de la pantalla.
- `DC/RS` → `GPIO8` — Indica si se envía un comando o un dato.
- `SDI (MOSI)` → `GPIO6` — Envío de datos a la pantalla.
- `SCK` → `GPIO4` — Reloj del bus SPI.
- `LED` → `GPIO3` — Retroiluminación, controlada por PWM.

---

<div align="center">
<sub><a href="../README.md">⬅️ Volver a Aporte a las estaciones</a></sub>
</div>