<div align="center">

# 🔗 Mapa de registros I²C

![I2C](https://img.shields.io/badge/Protocolo-I%C2%B2C%20100%20kHz-1F6FB2?style=for-the-badge)
![Raspberry Pi 5](https://img.shields.io/badge/Maestro-Raspberry%20Pi%205-C51A4A?style=for-the-badge&logo=raspberrypi&logoColor=white)
![ESP32-S3](https://img.shields.io/badge/Esclavo-ESP32--S3-E7352C?style=for-the-badge&logo=espressif&logoColor=white)

Define el lenguaje con el que se comunican la Raspberry Pi 5 y la ESP32-S3. Las órdenes viajan como mensajes cortos identificados por un número de registro, y la ESP32-S3 responde siempre con una misma trama de estado. El código de ambas tarjetas debe seguir este mapa para que la comunicación funcione correctamente.

</div>

---

### ⚙️ Configuración del bus

- **Maestro** `Raspberry Pi 5` — Inicia toda la comunicación: envía órdenes y solicita el estado.
- **Esclavo** `ESP32-S3` — Responde en la dirección `0x08`.
- **Conexión** — Raspberry Pi 5: `GPIO 2 (SDA)` · `GPIO 3 (SCL)` ↔ ESP32-S3: `GPIO 9 (SDA)` · `GPIO 8 (SCL)`.

---

### 🛡️ Verificación de los mensajes

Todos los mensajes terminan con un byte de verificación (*checksum*), que corresponde a la suma de los bytes anteriores, conservando solo los 8 bits menos significativos. Quien recibe el mensaje repite la suma y la compara: si no coincide, el mensaje se descarta, lo que evita que una orden alterada por ruido eléctrico llegue a los motores.

```text
checksum = (byte 1 + byte 2 + ... + byte n) & 0xFF
```

---

### 📤 Órdenes de la Raspberry Pi 5 a la ESP32-S3

#### 🚗 Movimiento

**Registro 1 · Habilitar**

```text
[ 1 | valor | checksum ]
```

Se envía al iniciar el programa (`valor = 1`) y al cerrarlo (`valor = 0`). Al recibirlo, la ESP32-S3 detiene los motores para que el vehículo arranque y termine siempre en reposo.

**Registro 2 · Dirección**

```text
[ 2 | dirección | checksum ]
```

Movimientos predefinidos: `0` quieto · `1` adelante · `2` atrás · `3` izquierda · `4` derecha. En la versión actual se utiliza para detener el vehículo (`0`) como respaldo del registro 3.

**Registro 3 · Velocidad de las ruedas**

```text
[ 3 | velocidad izquierda | velocidad derecha | checksum ]
```

Fija la velocidad de cada rueda de forma independiente, entre `-100 %` y `100 %`, codificada como entero de 8 bits con signo. Es la orden que utiliza el controlador PID durante la navegación. Mientras el vehículo está detenido en una estación, la ESP32-S3 ignora esta orden.

#### 📡 Comunicación con las estaciones

**Registro 0x30 · Preguntar a la estación**

```text
[ 0x30 | evento | pulsos | checksum ]
```

Cuando la ESP32-S3 detecta la luz de una estación, la Raspberry Pi 5 le indica cuántos pulsos infrarrojos enviar para preguntar si esa estación es su destino. El número de pulsos identifica la estación buscada (ver *Códigos de pulsos*). El campo `evento` identifica la detección actual, para no confundirla con una anterior.

**Registro 0x32 · Visto bueno para seguir**

```text
[ 0x32 | evento | checksum ]
```

Autoriza a la ESP32-S3 a dejar la estación: después de una respuesta negativa, al terminar la carga o descarga, o para pasar de largo cuando el vehículo no tiene destino.

**Registro 0x33 · Activar el infrarrojo**

```text
[ 0x33 | 1 o 0 | checksum ]
```

Activa (`1`) o desactiva (`0`) la vigilancia de estaciones por infrarrojo. Desactivarlo y volver a activarlo reinicia el enlace después de un fallo.

---

### 📥 Respuesta de la ESP32-S3: trama de estado

La Raspberry Pi 5 lee directamente, sin indicar registro, una trama fija de **13 bytes**:

```text
[ 0xA7 | estado | RPM izq | RPM der | distancia alta | distancia baja |
  IR activo | estado IR | evento | pulsos enviados | PWM izq | PWM der | checksum ]
```

- `0xA7` — Marca de inicio, que permite reconocer una trama válida.
- **Estado del vehículo** — `0` sin conexión · `1` quieto · `2` en movimiento · `3` paro de emergencia.
- **RPM izquierda / derecha** — Velocidad de giro de cada motor, medida con los encoders.
- **Distancia** — Medida del sensor láser VL53L1X en milímetros, repartida en dos bytes.
- **IR activo** — `1` si la vigilancia de estaciones está encendida.
- **Estado IR** — Etapa de la comunicación con la estación (ver *Estados del infrarrojo*).
- **Evento** — Número de la detección de estación en curso.
- **Pulsos enviados** — Código que la ESP32-S3 transmitió a la estación.
- **PWM izquierda / derecha** — Potencia aplicada a cada motor; la Raspberry Pi 5 la consulta para confirmar que el vehículo está detenido.

Como esclava I²C, la ESP32-S3 prepara su respuesta con un ligero retraso. Por eso responde siempre con una única trama del mismo tamaño, y la Raspberry Pi 5 lee varias tramas seguidas y conserva la última válida.

---

### 🔢 Códigos de pulsos

- `2` — Estación de carga 1
- `3` — Estación de carga 2
- `4` — Estación de descarga 1
- `5` — Estación de descarga 2
- `6` — Estación de descarga 3
- `7` — Estación de descarga 4
- `8` — Respuesta de la estación: **NO** es el destino
- `9` — Respuesta de la estación: **SÍ** es el destino · segunda ráfaga de `9`: **FIN** de la carga o descarga

---

### 🚦 Estados del infrarrojo

- `0` **LIBRE** — Vigilando; el vehículo se mueve con normalidad.
- `1` **FARO** — Detectó la luz de una estación y se detuvo; espera la orden de la Raspberry Pi 5.
- `2` **TRANSMITIENDO** — Envía los pulsos de la estación buscada.
- `3` **RESPUESTA** — Espera que la estación responda SÍ o NO.
- `4` **NO** — La estación no es el destino; espera el visto bueno para seguir.
- `5` **ESPERA_FIN** — La estación es el destino; permanece quieto durante la carga o descarga.
- `6` **FIN** — La operación terminó; espera el visto bueno para seguir.
- `7` **FALLO** — Error en la comunicación; el vehículo queda detenido.
- `8` **SALIDA** — Abandona la estación ignorando su luz hasta dejar de verla.

---

### 🔄 Secuencia en una estación

```mermaid
sequenceDiagram
    participant R as 🍓 Raspberry Pi 5
    participant E as 🧠 ESP32-S3
    participant S as 🏭 Estación
    S-->>E: Luz infrarroja (faro)
    Note over E: Frena de inmediato
    E->>R: Estado IR = FARO
    R->>E: 0x30 · pulsos del destino
    E->>S: Ráfaga de pulsos (2 a 7)
    alt No es el destino
        S->>E: 8 pulsos (NO)
        R->>E: 0x32 · visto bueno
        Note over E: Sigue a la próxima estación
    else Es el destino
        S->>E: 9 pulsos (SÍ)
        Note over S: Carga o descarga
        S->>E: 9 pulsos (FIN)
        R->>E: 0x32 · visto bueno
        Note over E: Sale de la estación
    end
```

---

<div align="center">
<sub><a href="README.md">⬅️ Volver a src</a></sub>
</div>