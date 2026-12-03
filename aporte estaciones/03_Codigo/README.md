<div align="center">

# 💻 Código

![C++](https://img.shields.io/badge/C%2B%2B-00599C?style=for-the-badge&logo=cplusplus&logoColor=white)
![Arduino IDE](https://img.shields.io/badge/Arduino%20IDE-00878F?style=for-the-badge&logo=arduino&logoColor=white)
![Bluetooth LE](https://img.shields.io/badge/Bluetooth%20LE-0082FC?style=for-the-badge&logo=bluetooth&logoColor=white)

Programas de la ESP32-C3 para las dos pantallas dinámicas de la pista.

</div>

---

### 📄 Archivos

![Arduino](https://img.shields.io/badge/.ino-00878F?style=flat-square&logo=arduino&logoColor=white) **Pantalla_Estaciones_Carga/QRDinamico_Est_Carga.ino**

Programa de la pantalla ubicada al inicio de la pista. Guarda los Tags 13 y 12 y muestra el que corresponde a la orden recibida desde el celular, para indicar a qué estación de carga debe ir el vehículo. El dispositivo aparece en el Bluetooth del celular como `Pantalla_Estaciones_Carga`.

- `0` → Carga 1 · `Tag 13`
- `1` → Carga 2 · `Tag 12`
- `3` · `4` · `5` → Brillo bajo, medio y máximo

![Arduino](https://img.shields.io/badge/.ino-00878F?style=flat-square&logo=arduino&logoColor=white) **Pantalla_Estaciones_Descarga/QRDinamico_Est_Descarga.ino**

Programa de la pantalla ubicada al final de las estaciones de carga. Guarda los Tags 8, 9, 10 y 11 y muestra el que corresponde a la orden recibida, para indicar a qué estación de descarga debe llevar la carga el vehículo. El dispositivo aparece en el Bluetooth del celular como `Pantalla_Estaciones_Descarga`.

- `0` → Descarga 1 · `Tag 8`
- `1` → Descarga 2 · `Tag 9`
- `2` → Descarga 3 · `Tag 10`
- `3` → Descarga 4 · `Tag 11`
- `5` · `6` · `7` → Brillo bajo, medio y máximo

---

### 🛠️ Cómo cargarlos

1. Instalar **Arduino IDE** y el soporte para placas **ESP32** desde el gestor de tarjetas.
2. Instalar la librería **TFT_eSPI** y configurarla para el controlador **ILI9488** con los pines del [esquema electrónico](../02_Esquema_Electronico/).
3. Abrir el archivo `.ino`. Si Arduino IDE pide moverlo a una carpeta con su mismo nombre, aceptar.
4. Seleccionar la placa **ESP32C3 Dev Module**, conectar la ESP32-C3 por USB tipo C y cargar el programa.
5. Desde el celular, conectarse por Bluetooth con una aplicación de terminal BLE y enviar los comandos.

---

<div align="center">
<sub><a href="../README.md">⬅️ Volver a Aporte a las estaciones</a></sub>
</div>