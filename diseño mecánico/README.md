<div align="center">

# 🔧 Diseño mecánico

![Fusion 360](https://img.shields.io/badge/Fusion%20360-FF6A00?style=for-the-badge&logo=autodesk&logoColor=white)
![STEP](https://img.shields.io/badge/STEP-6E7781?style=for-the-badge)
![STL](https://img.shields.io/badge/STL-8250DF?style=for-the-badge)
![PDF](https://img.shields.io/badge/PDF-EC1C24?style=for-the-badge&logo=adobeacrobatreader&logoColor=white)
![Estado](https://img.shields.io/badge/Estado-Finalizado-2EA44F?style=for-the-badge)

Diseño mecánico de M.A.V.I., modelado en Autodesk Fusion 360 y fabricado mediante impresión 3D. Comprende el ensamble completo del vehículo y sus 20 piezas, cada una disponible en plano, modelo editable, modelo de intercambio CAD y archivo de impresión.

<img src="../Evidencias/Foto_03_Vista_Diagonal.jpeg" width="60%">

`250 × 220 × 126 mm` `≈ 2.05 kg` `2 pisos` `20 piezas` `PLA y resina tipo ABS` `2 ruedas Mecanum` `4 apoyos de balín`

</div>

---

### 🏗️ Estructura

El vehículo se organiza en **dos pisos** unidos por columnas cilíndricas:

- **Primer piso** — Motorreductores, ruedas Mecanum, apoyos de balín, soporte de la cámara, soportes del sensor láser y caja de la batería.
- **Segundo piso** — Raspberry Pi 5, regulador de voltaje y PCB.
- **Carcasa** — Cubre el conjunto, se abre mediante una tapa con bisagras y sostiene el soporte de carga, que deja la carga a la altura de trabajo del brazo de las estaciones. Al frente, el parachoques deja espacio para los finales de carrera del paro de emergencia.

Las dimensiones cumplen las restricciones del reto: el vehículo queda 9.8 mm por debajo del ancho máximo (230 mm) y 23.7 mm por debajo de la altura máxima (150 mm).

La mayoría de las piezas se imprimieron en **PLA**. Los acoples de las ruedas y los soportes de los motores y de las ruedas locas se imprimieron en **resina tipo ABS**, que ofrece mayor precisión dimensional en piezas pequeñas sometidas a esfuerzo.

---

### 🧩 Piezas

Cada pieza conserva el mismo número y nombre en todas las carpetas; solo cambia el formato del archivo.

#### 🧱 Estructura
- `01` **Chasis** — Base del primer piso, sobre la que se montan motores, ruedas y soportes.
- `09` **Base segundo piso** — Nivel superior que aloja la Raspberry Pi 5, el regulador y la PCB.
- `12` **Carcasa** — Cubierta exterior del vehículo.
- `15` **Bisagra de la carcasa** — Permite abrir la carcasa para acceder al interior.
- `20` **Unión de la bisagra de la carcasa** — Tapa que se ajusta sobre la bisagra y permite abrir la carcasa como una caja.

#### ⚙️ Locomoción
- `02` **Acople de ruedas Mecanum** — Une el eje del motorreductor con la rueda.
- `03` **Soportes del motorreductor** — Fijan los motores JGY-370 al chasis.
- `10` **Rueda loca de balín** — Apoyo pasivo que da estabilidad al chasis sin oponerse al giro.
- `11` **Soporte de la rueda loca** — Fija los apoyos de balín al chasis.

#### 📷 Visión
- `04` **Soporte vertical de la cámara** — Eleva la cámara y permite desplazarla hacia adelante o hacia atrás.
- `05` **Placa de la cámara IMX219** — Sujeta el módulo de la cámara.
- `06` **Brazo de la cámara IMX219** — Ajusta la inclinación de la cámara hacia la pista.

#### 🔋 Energía
- `07` **Caja de la batería LiPo 2S** — Caja deslizante que permite retirar la batería sin desarmar el vehículo.
- `08` **Bandeja de la batería LiPo 2S** — Guía fija al chasis sobre la que se desliza la caja.

#### ⚖️ Carga
- `13` **Soporte de la celda de carga** — Alojamiento previsto para la celda de carga.
- `14` **Soporte de carga** — Plataforma sobre la que la estación coloca la carga transportada.

#### 🛡️ Sensores y seguridad
- `16` **Soporte vertical del sensor láser** — Sujeta el sensor VL53L1X.
- `17` **Soporte horizontal del sensor láser** — Alinea el campo de visión del sensor con el centro de la trayectoria.
- `18` **Parachoques · parte 1** — Primera de las dos piezas que conforman el parachoques frontal.
- `19` **Parachoques · parte 2** — Segunda pieza del parachoques, que se une a la parte 1.

---

### 📂 Contenido de la carpeta

🤖 **[01_Ensamble](01_Ensamble/)** — Ensamble completo del vehículo con todas sus piezas.

📐 **[02_Planos](02_Planos/)** — Planos de cada pieza con sus dimensiones, en PDF.

🟧 **[03_Modelos_Fusion](03_Modelos_Fusion/)** — Modelos editables en Autodesk Fusion 360.

🔷 **[04_Modelos_STEP](04_Modelos_STEP/)** — Modelos en formato estándar de intercambio CAD.

🖨️ **[05_Impresion_3D](05_Impresion_3D/)** — Archivos listos para imprimir.

---

<div align="center">
<sub><a href="../README.md">⬅️ Volver al inicio</a></sub>
</div>