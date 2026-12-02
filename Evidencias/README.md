<div align="center">

# 🎬 Evidencias

![YouTube](https://img.shields.io/badge/Videos-YouTube-FF0000?style=for-the-badge&logo=youtube&logoColor=white)
![Fotos](https://img.shields.io/badge/Fotograf%C3%ADas-11-2EA44F?style=for-the-badge)

Registro audiovisual de M.A.V.I. en operación sobre la pista compartida del laboratorio: navegación autónoma, cruces, detección de obstáculos y ciclo de carga y descarga con las estaciones.

<img src="Foto_01_Pista_Completa.jpeg" width="85%">

<sub>Pista de pruebas con el carril azul y rojo, las estaciones de carga y descarga y las pantallas con los marcadores de orden</sub>

</div>

---

### 🎥 Videos

Al hacer clic en cada imagen se abre el video en YouTube.

<table>
<tr>
<td align="center" width="33%">
<a href="https://youtu.be/5a0ScgApQOE"><img src="https://img.youtube.com/vi/5a0ScgApQOE/hqdefault.jpg" width="100%"></a>
<br><b>Seguimiento del carril en el tag 6</b>
<br><sub>3:11</sub>
</td>
<td align="center" width="33%">
<a href="https://youtu.be/PiZaUQ3qnnI"><img src="https://img.youtube.com/vi/PiZaUQ3qnnI/hqdefault.jpg" width="100%"></a>
<br><b>Giro en el tag 6</b>
<br><sub>3:19</sub>
</td>
<td align="center" width="33%">
<a href="https://youtu.be/9Jm_rXZ9dEY"><img src="https://img.youtube.com/vi/9Jm_rXZ9dEY/hqdefault.jpg" width="100%"></a>
<br><b>Prueba del sensor láser</b>
<br><sub>0:42</sub>
</td>
</tr>
</table>

![YouTube](https://img.shields.io/badge/-3:11-FF0000?style=flat-square&logo=youtube&logoColor=white) **Seguimiento del carril en el tag 6**

El vehículo recorre la pista siguiendo el carril y, al llegar al cruce del tag 6, continúa de largo porque su destino no corresponde a las estaciones de descarga 3 o 4. El video muestra también la interfaz web durante el recorrido.

![YouTube](https://img.shields.io/badge/-3:19-FF0000?style=flat-square&logo=youtube&logoColor=white) **Giro en el tag 6**

Con una orden hacia la descarga 3 o 4, el vehículo reconoce el tag 6, gira 90° a la izquierda en el cruce y retoma el seguimiento del carril nuevo. El video muestra también la interfaz web durante el recorrido.

![YouTube](https://img.shields.io/badge/-0:42-FF0000?style=flat-square&logo=youtube&logoColor=white) **Prueba del sensor láser**

Al presentarse un obstáculo al frente, el sensor VL53L1X detiene el vehículo a unos 15 cm; al retirarlo, el vehículo reanuda la marcha.

---

### 📸 Fotografías

#### 🤖 El vehículo

<p align="center">
<img src="Foto_02_Vista_Frontal.jpeg" width="32%">
<img src="Foto_03_Vista_Diagonal.jpeg" width="32%">
<img src="Foto_04_Vista_Trasera.jpeg" width="32%">
</p>

- **Vista frontal** — Cámara IMX219 en su soporte ajustable y sensor láser VL53L1X centrado debajo de ella.
- **Vista diagonal** — Carcasa, rueda Mecanum y frente del vehículo.
- **Vista trasera** — Interruptor de llave para el encendido general y acceso a la caja deslizante de la batería.

#### 🏭 Ciclo de carga

<p align="center">
<img src="Foto_05_Recibiendo_Carga_1.jpeg" width="24%">
<img src="Foto_06_Carga_Recibida.jpeg" width="24%">
<img src="Foto_07_Recibiendo_Carga_1.jpeg" width="24%">
<img src="Foto_08_Saliendo_Con_Carga_1.jpeg" width="24%">
</p>

- **Recibiendo la carga** — El vehículo permanece detenido mientras el brazo de la estación coloca la carga sobre su soporte, hasta recibir la señal de fin por infrarrojo.
- **Carga recibida** — El brazo se retira y el vehículo queda listo para continuar.
- **Recibiendo la carga en otra estación** — El mismo proceso con una estación de otro equipo, gracias al protocolo infrarrojo común.
- **Saliendo con la carga** — El vehículo abandona la estación y retoma el carril.

#### 🛣️ En recorrido

<p align="center">
<img src="Foto_09_Transportando_Carga_1.jpeg" width="40%">
<img src="Foto_10_Transportando_Carga_2.jpeg" width="40%">
</p>

- **Transportando la carga** — El vehículo sigue el carril con las dos geometrías de carga del reto, en recta y en curva.

#### 🖥️ Interfaz web

<p align="center">
<img src="Foto_11_Interfaz_Web.jpeg" width="50%">
</p>

- **Interfaz en operación** — Video procesado con las líneas detectadas, el error de centrado, el estado de la ESP32-S3, las RPM, la distancia del láser, el marcador leído y el destino; debajo, los botones de control y de órdenes simuladas.

---

<div align="center">
<sub><a href="../README.md">⬅️ Volver al inicio</a></sub>
</div>