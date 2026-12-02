<div align="center">

# 🧠 ESP32-S3 — Control de bajo nivel

![C++](https://img.shields.io/badge/C%2B%2B-00599C?style=for-the-badge&logo=cplusplus&logoColor=white)
![Arduino](https://img.shields.io/badge/Arduino-00878F?style=for-the-badge&logo=arduino&logoColor=white)
![ESP32-S3](https://img.shields.io/badge/ESP32--S3-E7352C?style=for-the-badge&logo=espressif&logoColor=white)
![I2C](https://img.shields.io/badge/Esclavo-I%C2%B2C%200x08-1F6FB2?style=for-the-badge)

Firmware de la ESP32-S3 de M.A.V.I. Controla los motores según las órdenes de la Raspberry Pi 5, mide su velocidad con los encoders, lee el sensor láser de distancia y gestiona la comunicación por infrarrojo con las estaciones de carga y descarga. Está construido con máquinas de estados que se ejecutan sin bloquearse entre sí.

</div>

---

### 🔄 Funcionamiento

El ciclo principal funciona como un planificador que atiende cada tarea con su propia frecuencia:

```mermaid
flowchart LR
    LOOP[🔁 Ciclo principal] --> IR[📡 Infrarrojo · continuo]
    LOOP --> ROB[⚙️ Motores y órdenes · continuo]
    LOOP --> LAS[📏 Láser · cada 50 ms]
    LOOP --> RPM[📊 RPM · cada 100 ms]
    LOOP --> DBG[🖥️ Diagnóstico · cada 1 s]
```

El infrarrojo se atiende **antes** que los motores, para que el vehículo frene apenas detecte una estación, incluso si la Raspberry Pi 5 sigue enviando velocidad.

---

### ✨ Funcionalidades

#### 📥 Comunicación con la Raspberry Pi 5
Funciona como esclavo I²C en la dirección `0x08`. Verifica cada mensaje con su byte de control antes de ejecutarlo y responde siempre con una trama de estado de 13 bytes que reúne la velocidad de los motores, la distancia del láser y el estado del infrarrojo. El detalle se encuentra en el [Mapa de registros I²C](../Mapa_de_Registros_I2C.md).

#### ⚙️ Control de motores
La velocidad se controla mediante señales PWM de `20 kHz` y `8 bits` enviadas al driver TB6612FNG. El porcentaje recibido se convierte en un valor de PWM que parte de un mínimo de `60`, para que los motores venzan la fricción incluso a velocidades bajas. Un factor de compensación iguala la respuesta de ambos motores.

#### 📊 Medición de velocidad
Los encoders generan `1981 pulsos por vuelta`. La ESP32-S3 los cuenta mediante interrupciones, con un filtro que descarta pulsos falsos por ruido, y cada 100 ms calcula las revoluciones por minuto de cada rueda, promediando cinco mediciones.

#### 📏 Sensor láser VL53L1X
Mide la distancia frente al vehículo, hasta `4 m`, por un bus I²C independiente. Una máquina de estados controla su encendido mediante el pin `XSHUT`, lo configura en modo de largo alcance y toma lecturas cada 50 ms. Si el sensor deja de responder, lo reinicia automáticamente por hardware.

#### 📡 Comunicación con las estaciones
La ESP32-S3 vigila permanentemente el receptor infrarrojo. Al detectar la luz de una estación, detiene el vehículo y avisa a la Raspberry Pi 5, que le indica cuántos pulsos enviar para preguntar si esa estación es el destino. Transmite los pulsos (200 ms encendido, 200 ms apagado), interpreta la respuesta —`8` pulsos para NO, `9` para SÍ— y, en caso afirmativo, permanece quieta hasta recibir la señal de fin. Cada etapa tiene un tiempo máximo: si la estación no responde, el vehículo queda detenido en estado de fallo.

#### 🛡️ Vigilancia de la conexión
Si transcurren `3 segundos` sin comunicación con la Raspberry Pi 5, la ESP32-S3 detiene los motores y reinicia el bus I²C para restablecer el enlace.

#### 🖥️ Pruebas por monitor serie
Permite probar el infrarrojo sin la Raspberry Pi 5, desde el monitor serie a `115200` baudios: `v` consulta el receptor, `2` a `7` simulan la petición de pulsos, `c` simula el visto bueno para seguir e `i` activa o desactiva el infrarrojo.

---

### 📌 Pines utilizados

- **I²C con la Raspberry Pi 5** — `SDA: GPIO 9` · `SCL: GPIO 8`
- **I²C del sensor láser** — `SDA: GPIO 41` · `SCL: GPIO 40` · `XSHUT: GPIO 42`
- **Driver TB6612FNG** — `STBY: GPIO 10` · Motor A, derecho: `PWMA 11` `AIN1 12` `AIN2 13` · Motor B, izquierdo: `PWMB 14` `BIN1 15` `BIN2 16`
- **Encoder 1** — `Canal A: GPIO 5` · `Canal B: GPIO 4`
- **Encoder 2** — `Canal A: GPIO 17` · `Canal B: GPIO 7`
- **Par infrarrojo** — `Emisor: GPIO 2` · `Receptor: GPIO 1`

La conexión completa del sistema se encuentra en la [Tabla de conexiones](../../diseño%20electrónico/01_Diagramas/Tabla_de_Conexiones.pdf).

---

### 🔜 Integraciones previstas

La PCB ya incluye la conexión de los siguientes elementos, cuya lectura aún no forma parte del firmware:

- **Giroscopio BMI270** — Medición de giros y aceleraciones.
- **Celda de carga y HX711** — Medición del peso transportado.
- **Final de carrera** `GPIO 48` — Paro de emergencia ante impactos. El firmware ya reserva su pin y el estado de paro de emergencia.

---

### 📄 Archivos

![Arduino](https://img.shields.io/badge/Arduino-00878F?style=flat-square&logo=arduino&logoColor=white) **esp32_robot_i2c/esp32_robot_i2c.ino**

Programa completo de la ESP32-S3, escrito en C++ con el entorno Arduino. Está organizado en once secciones: máquinas de estados, pines, parámetros, interrupciones de encoders, control de motores, comunicación I²C, sensor láser, estados del vehículo, infrarrojo, comandos del monitor serie y planificador principal.

---

### 🚀 Carga del programa

**1.** Instalar el [Arduino IDE](https://www.arduino.cc/en/software) y agregar el soporte para placas ESP32 de Espressif (versión 3.x).

**2.** Instalar la librería **VL53L1X** de Pololu desde el gestor de librerías.

**3.** Abrir `ESP32_MAVI_ESCLAVO.ino` y seleccionar la placa **ESP32S3 Dev Module**.

**4.** Conectar la ESP32-S3 al computador por el puerto USB COM y cargar el programa.

---

<div align="center">
<sub><a href="../README.md">⬅️ Volver a src</a></sub>
</div>