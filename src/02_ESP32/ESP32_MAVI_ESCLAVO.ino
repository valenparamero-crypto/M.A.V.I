#include <Arduino.h>
#include <Wire.h>
#include <VL53L1X.h>

// ---------------------------------------------------------------------
// MONITOR SERIE (115200)
//  false = solo muestra: esperando senal, senal detectada y pulsos enviados
//  true  = muestra todo (respuestas SI/NO, errores, laser, I2C, estado/seg)
// ---------------------------------------------------------------------
const bool MOSTRAR_TODO = false;
#define DBG(...) do { if (MOSTRAR_TODO) Serial.printf(__VA_ARGS__); } while (0)

// =====================================================================
//  M.A.V.I. - FIRMWARE ESP32-S3  (motores + encoders + laser + IR)
//
//  La ESP32 SIEMPRE esta vigilando el receptor IR:
//   1. Ve el faro de una estacion  -> FRENA de inmediato (aunque la
//      Raspberry siga mandando velocidad).
//   2. Le avisa a la Raspberry (registro 0x31, estado FARO).
//   3. La Raspberry responde cuantos pulsos enviar segun la orden del
//      AprilTag (registro 0x30): 2 = Carga 1 ... 7 = Descarga 4.
//   4. La ESP32 envia los pulsos y lee la respuesta de la estacion:
//        8 = NO  -> espera el visto bueno de la Raspberry y sigue.
//        9 = SI  -> se queda quieta hasta recibir otros 9 (FIN) y sigue.
//   5. Sale de la estacion ignorando ese faro y busca el siguiente.
//
//  Registros I2C (esclavo 0x08), trama: [reg, datos..., checksum]
//    1    : habilitar / frenar            (ya existia)
//    2    : direccion fija                (ya existia)
//    3    : velocidad izq, der (-100..100)(ya existia)
//    0x30 : [evento, pulsos]  La RPi pide enviar N pulsos a la estacion
//    0x32 : [evento]          La RPi da el visto bueno para seguir
//                             (despues de NO/FIN, o para pasar de largo)
//    0x33 : [1 / 0]           Activar / desactivar el IR
//  Lectura (la RPi lee directo 13 bytes, SIN escribir registro antes):
//    0xA7, estadoRobot, rpm_izq, rpm_der, dist_hi, dist_lo,
//    IR activo, estado IR, evento, pulsos enviados, pwm_izq, pwm_der, chk
//
//  [V2] Por que una sola trama: la ESP32 como esclava I2C no alcanza a
//  preparar la respuesta a tiempo y entrega la de la lectura ANTERIOR.
//  Antes habia 2 tramas distintas (telemetria e IR) y la RPi siempre
//  recibia la equivocada -> "la ESP32 no responde por I2C".
//  Con una sola trama del mismo tamano, lo peor que pasa es que llegue
//  con ~0,1 s de retraso, pero siempre es valida.
// =====================================================================

// =====================================================================
// 1. DEFINICION DE MAQUINAS DE ESTADOS (FSM)
// =====================================================================
enum EstadoRobot : uint8_t {
  ROBOT_SIN_CONEXION    = 0,
  ROBOT_QUIETO          = 1,
  ROBOT_MOVIENDO        = 2,
  ROBOT_PARO_EMERGENCIA = 3
};

enum EstadoLaser : uint8_t {
  LASER_RESET_HW    = 0,
  LASER_DESPERTANDO = 1,
  LASER_INICIANDO   = 2,
  LASER_MIDIENDO    = 3
};

// [IR] El orden debe coincidir con EnlaceIR.NOMBRES de la Raspberry
enum EstadoIR : uint8_t {
  IR_LIBRE         = 0,  // Vigilando, motores libres
  IR_FARO          = 1,  // Vio una estacion: quieto, esperando a la RPi
  IR_TRANSMITIENDO = 2,  // Enviando los pulsos de la estacion pedida
  IR_RESPUESTA     = 3,  // Esperando que la estacion responda SI / NO
  IR_NO            = 4,  // La estacion dijo NO: espera visto bueno de la RPi
  IR_ESPERA_FIN    = 5,  // La estacion dijo SI: quieto hasta los 9 de FIN
  IR_FIN           = 6,  // Termino carga/descarga: espera visto bueno
  IR_FALLO         = 7,  // Error de comunicacion: quieto
  IR_SALIDA        = 8   // Saliendo de la estacion, motores libres
};
const char* NOMBRES_IR[] = {
  "LIBRE", "FARO", "TRANSMITIENDO", "RESPUESTA", "NO",
  "ESPERA_FIN", "FIN", "FALLO", "SALIDA"
};
const char* NOMBRES_ESTACION[] = {
  "CARGA 1", "CARGA 2", "DESCARGA 1", "DESCARGA 2", "DESCARGA 3", "DESCARGA 4"
};

EstadoRobot estadoRobot = ROBOT_SIN_CONEXION;
EstadoLaser estadoLaser = LASER_RESET_HW;
volatile EstadoIR estadoIR = IR_LIBRE;

// =====================================================================
// 2. PINES SEGUN TABLA DE CONEXIONES v3.2
// =====================================================================
// Bus I2C0 (Wire): Esclavo de Raspberry Pi 5
#define ESP32_I2C_ADDR 0x08
#define RPi_SDA_PIN 9
#define RPi_SCL_PIN 8

// Bus I2C1 (Wire1): Maestro del Sensor VL53L1X (Seccion 5)
const int LASER_SDA   = 41;
const int LASER_SCL   = 40;
const int LASER_XSHUT = 42;

// Driver de Motores TB6612FNG (Seccion 2)
const int pinSTBY = 10;
const int pinPWMA = 11, pinAIN1 = 12, pinAIN2 = 13;   // Motor A = derecho
const int pinPWMB = 14, pinBIN1 = 15, pinBIN2 = 16;   // Motor B = izquierdo

// Encoders JGY-370 (Seccion 3)
const int encoderM1_A = 5,  encoderM1_B = 4;
const int encoderM2_A = 17, encoderM2_B = 7;

// Pulsador Paro de Emergencia (Seccion 9)
const int pinParoEmergencia = 48;

// [IR] Par infrarrojo (Seccion 8)
const int PIN_IR_EMISOR   = 2;   // 150 ohm en serie
const int PIN_IR_RECEPTOR = 1;   // 10k a GND -> HIGH = luz IR

// =====================================================================
// 3. PARAMETROS Y VARIABLES GLOBALES
// =====================================================================
const int freq = 20000;
const int resolution = 8;
const int PWM_MIN = 60;
const float factorCompensacionA = 1.00;
const float factorCompensacionB = 0.90;
const float PPR_IZQ = 1981.0;
const float PPR_DER = 1981.0;

// Telemetria hacia la Raspberry Pi
volatile uint8_t  reg_estado    = 1;
volatile uint8_t  reg_rpm_izq   = 0;
volatile uint8_t  reg_rpm_der   = 0;
volatile uint16_t reg_distancia = 9999;

// Variables de Encoders
volatile long contadorM1 = 0, contadorM2 = 0;
long prevM1 = 0, prevM2 = 0;
volatile unsigned long ultimo_pulso_M1 = 0, ultimo_pulso_M2 = 0;
int contadorMuestras = 0;
float sumaRPM_M1 = 0, sumaRPM_M2 = 0;

// Cola atomica de comandos desde I2C
volatile uint32_t cmd_pendiente = 0;
volatile unsigned long ultimoContactoI2C = 0;
const unsigned long TIMEOUT_CONEXION_MS = 3000;

// Variables del Sensor Laser y Tiempos del Planificador (Scheduler)
VL53L1X sensor;
bool usarPinesInvertidosLaser = false;
int ciclosSinDatoLaser = 0;

unsigned long tEstadoLaser = 0;
unsigned long tTareaLaser  = 0; // Corre cada 50 ms (20 Hz)
unsigned long tTareaRPM    = 0; // Corre cada 100 ms (10 Hz)
unsigned long tTareaDebug  = 0; // Corre cada 1000 ms (1 Hz)

// ---------------------------------------------------------------------
// [IR] Registros, tiempos y variables del protocolo con las estaciones
// ---------------------------------------------------------------------
const uint8_t REG_IR_PEDIR     = 0x30;
const uint8_t REG_IR_CONFIRMAR = 0x32;
const uint8_t REG_IR_HABILITAR = 0x33;

const uint8_t RESP_NO = 8;
const uint8_t RESP_SI = 9;

const unsigned long FARO_MS              = 300;   // Faro fijo minimo antes de transmitir
const unsigned long PARPADEO_MS          = 50;    // Si la luz se va mas que esto en FARO -> falsa alarma
const unsigned long PULSO_MS             = 200;
const unsigned long PAUSA_MS             = 200;
const unsigned long OSCURIDAD_MS         = 120;   // Faro apagado = la estacion escucho
const unsigned long PULSO_MIN_MS         = 70;
const unsigned long PULSO_MAX_MS         = 350;
const unsigned long FIN_TRAMA_MS         = 700;   // Silencio que cierra un mensaje
const unsigned long TIMEOUT_APAGADO_MS   = 5000;
const unsigned long TIMEOUT_RESPUESTA_MS = 9000;
const unsigned long SALIDA_MS            = 1000;  // Oscuridad seguida para dar la estacion por dejada

volatile bool    irHabilitado = true;   // Siempre vigilando desde el arranque
volatile uint8_t eventoIR     = 0;      // Sube 1 cada vez que se ve un faro nuevo
volatile uint8_t codigoIR     = 0;      // Pulsos que se enviaron a la estacion
volatile uint8_t pwmIzq = 0, pwmDer = 0; // PWM aplicado (la RPi exige 0,0 antes de pedir)
const uint8_t LARGO_TRAMA     = 13;     // Tamano fijo de la trama de estado

// Comandos IR que llegan por I2C (bit 16 = hay comando)
volatile uint32_t cmd_ir_pedir     = 0;
volatile uint32_t cmd_ir_confirmar = 0;
volatile uint32_t cmd_ir_habilitar = 0;
volatile uint16_t erroresChecksum  = 0;

uint8_t pulsosPedidos  = 0;
uint8_t pulsosEnviados = 0;
bool emisorEncendido   = false;
bool esperandoApagado  = false;
bool hayOscuridad      = false;
bool faroAnunciado     = false;   // Para imprimir "SENAL DETECTADA" una sola vez por estacion
bool ultimoIR          = false;
unsigned long tInicioFaro = 0, tOscuridad = 0, tMarca = 0, tInicioEspera = 0;

// Lector de rafagas: pulsos de 70 a 350 ms; mensaje cerrado tras 700 ms sin pulsos
uint8_t pulsosLeidos = 0;
bool pulsoActivo = false;
unsigned long inicioPulso = 0, ultimoPulso = 0;

// =====================================================================
// 4. INTERRUPCIONES DE ENCODERS
// =====================================================================
void IRAM_ATTR ISR_EncoderM1() {
  unsigned long t = micros();
  if (t - ultimo_pulso_M1 > 300) {
    if (digitalRead(encoderM1_B) == HIGH) contadorM1 = contadorM1 + 1;
    else contadorM1 = contadorM1 - 1;
    ultimo_pulso_M1 = t;
  }
}

void IRAM_ATTR ISR_EncoderM2() {
  unsigned long t = micros();
  if (t - ultimo_pulso_M2 > 400) {
    if (digitalRead(encoderM2_B) == HIGH) contadorM2 = contadorM2 + 1;
    else contadorM2 = contadorM2 - 1;
    ultimo_pulso_M2 = t;
  }
}

// =====================================================================
// 5. CONTROL FISICO DE MOTORES
// =====================================================================
void controlMotorA(int velocidad, bool sentidoHorario) {
  int pwm = constrain((int)(velocidad * factorCompensacionA), 0, 255);
  digitalWrite(pinAIN1, sentidoHorario ? HIGH : LOW);
  digitalWrite(pinAIN2, sentidoHorario ? LOW : HIGH);
  ledcWrite(pinPWMA, pwm);
  pwmDer = pwm;
}

void controlMotorB(int velocidad, bool sentidoHorario) {
  int pwm = constrain((int)(velocidad * factorCompensacionB), 0, 255);
  digitalWrite(pinBIN1, sentidoHorario ? HIGH : LOW);
  digitalWrite(pinBIN2, sentidoHorario ? LOW : HIGH);
  ledcWrite(pinPWMB, pwm);
  pwmIzq = pwm;
}

void frenar() {
  digitalWrite(pinAIN1, HIGH); digitalWrite(pinAIN2, HIGH);
  digitalWrite(pinBIN1, HIGH); digitalWrite(pinBIN2, HIGH);
  ledcWrite(pinPWMA, 0);
  ledcWrite(pinPWMB, 0);
  pwmIzq = 0;
  pwmDer = 0;
}

int porcentajeAPwm(int pct) {
  pct = constrain(pct, 0, 100);
  if (pct == 0) return 0;
  return PWM_MIN + (255 - PWM_MIN) * pct / 100;
}

void moverRuedas(int velIzq, int velDer) {
  if (velIzq == 0 && velDer == 0) {
    frenar();
    estadoRobot = ROBOT_QUIETO;
    return;
  }
  bool dirA = (velDer < 0);
  bool dirB = (velIzq > 0);
  controlMotorA(porcentajeAPwm(abs(velDer)), dirA);
  controlMotorB(porcentajeAPwm(abs(velIzq)), dirB);
  estadoRobot = ROBOT_MOVIENDO;
}

// [IR] True mientras el IR obliga al robot a estar quieto
bool irRetieneMotores() {
  return irHabilitado && estadoIR != IR_LIBRE && estadoIR != IR_SALIDA;
}

// =====================================================================
// 6. INTERRUPCIONES I2C CON RASPBERRY PI 5 (Bus Wire)
// =====================================================================
void receiveEvent(int howMany) {
  ultimoContactoI2C = millis();

  uint8_t buf[8];
  int n = 0;
  while (Wire.available()) {
    uint8_t b = Wire.read();
    if (n < 8) buf[n++] = b;
  }

  // Tramas sin checksum (1 o 2 bytes) se ignoran
  if (n < 3) return;

  // Checksum = suma de todos los bytes anteriores (incluye el registro)
  uint8_t suma = 0;
  for (int i = 0; i < n - 1; i++) suma += buf[i];
  if (suma != buf[n - 1]) { erroresChecksum++; reg_estado = 0; return; }
  reg_estado = (uint8_t)estadoRobot;

  switch (buf[0]) {
    case 1:                       // Habilitar: deja el robot frenado y listo
      cmd_pendiente = (1UL << 16);
      break;
    case 2:                       // Direccion fija
      cmd_pendiente = (1UL << 16) | ((uint32_t)buf[1] << 8);
      break;
    case 3:                       // Velocidad de cada rueda
      if (n >= 4) cmd_pendiente = (2UL << 16) | ((uint32_t)buf[1] << 8) | buf[2];
      break;
    case REG_IR_PEDIR:            // [IR] evento, pulsos
      if (n >= 4) cmd_ir_pedir = (1UL << 16) | ((uint32_t)buf[1] << 8) | buf[2];
      break;
    case REG_IR_CONFIRMAR:        // [IR] evento
      cmd_ir_confirmar = (1UL << 16) | buf[1];
      break;
    case REG_IR_HABILITAR:        // [IR] 1 / 0
      cmd_ir_habilitar = (1UL << 16) | buf[1];
      break;
  }
}

void requestEvent() {
  ultimoContactoI2C = millis();

  // [V2] Siempre la MISMA trama de 13 bytes: telemetria + IR
  uint16_t d = reg_distancia;
  uint8_t r[LARGO_TRAMA] = {
    0xA7, (uint8_t)estadoRobot, reg_rpm_izq, reg_rpm_der,
    (uint8_t)(d >> 8), (uint8_t)(d & 0xFF),
    (uint8_t)(irHabilitado ? 1 : 0), (uint8_t)estadoIR, eventoIR, codigoIR,
    pwmIzq, pwmDer, 0
  };
  for (int i = 0; i < LARGO_TRAMA - 1; i++) r[LARGO_TRAMA - 1] += r[i];
  Wire.write(r, LARGO_TRAMA);
}

bool iniciarBusI2C_RPi() {
  Wire.end();
  delay(20);
  Wire.onReceive(receiveEvent);
  Wire.onRequest(requestEvent);
  return Wire.begin((uint8_t)ESP32_I2C_ADDR, RPi_SDA_PIN, RPi_SCL_PIN, 100000);
}

// =====================================================================
// 7. MAQUINA DE ESTADOS DEL SENSOR LASER (NO BLOQUEANTE)
// =====================================================================
void ejecutarMaquinaEstadosLaser(unsigned long ahora) {
  switch (estadoLaser) {

    case LASER_RESET_HW:
      digitalWrite(LASER_XSHUT, LOW);
      tEstadoLaser = ahora;
      estadoLaser = LASER_DESPERTANDO;
      break;

    case LASER_DESPERTANDO:
      if (ahora - tEstadoLaser >= 30) {
        digitalWrite(LASER_XSHUT, HIGH);
        tEstadoLaser = ahora;
        estadoLaser = LASER_INICIANDO;
      }
      break;

    case LASER_INICIANDO:
      if (ahora - tEstadoLaser >= 50) {
        Wire1.end();
        int sda = usarPinesInvertidosLaser ? LASER_SCL : LASER_SDA;
        int scl = usarPinesInvertidosLaser ? LASER_SDA : LASER_SCL;
        Wire1.begin(sda, scl, 100000);

        sensor.setBus(&Wire1);
        sensor.setTimeout(50);

        if (sensor.init()) {
          sensor.setDistanceMode(VL53L1X::Long);
          sensor.setMeasurementTimingBudget(33000);
          sensor.startContinuous(40);
          ciclosSinDatoLaser = 0;
          estadoLaser = LASER_MIDIENDO;
          DBG("[FSM LASER] Online en SDA=%d, SCL=%d\n", sda, scl);
        } else {
          usarPinesInvertidosLaser = !usarPinesInvertidosLaser;
          reg_distancia = 9999;
          estadoLaser = LASER_RESET_HW;
        }
      }
      break;

    case LASER_MIDIENDO:
      if (sensor.dataReady()) {
        uint16_t d = sensor.read(false);
        if (!sensor.timeoutOccurred() && d > 0 && d < 4500) {
          reg_distancia = d;
          ciclosSinDatoLaser = 0;
        }
      } else {
        ciclosSinDatoLaser++;
        if (ciclosSinDatoLaser >= 10) {
          DBG("%s\n", "[FSM LASER] Sensor congelado. Reiniciando por hardware...");
          estadoLaser = LASER_RESET_HW;
        }
      }
      break;
  }
}

// =====================================================================
// 8. MAQUINA DE ESTADOS DEL ROBOT Y COMANDOS
// =====================================================================
void procesarComandosPendientes() {
  uint32_t c = __atomic_exchange_n(&cmd_pendiente, (uint32_t)0, __ATOMIC_SEQ_CST);
  if (c == 0) return;

  // [IR] En una estacion manda el IR: cualquier orden de movimiento se ignora
  if (irRetieneMotores()) {
    frenar();
    estadoRobot = ROBOT_QUIETO;
    return;
  }

  uint8_t tipo = (c >> 16) & 0xFF;
  uint8_t a    = (c >> 8) & 0xFF;
  uint8_t b    = c & 0xFF;

  digitalWrite(pinSTBY, HIGH);

  if (tipo == 1) {
    switch (a) {
      case 0: frenar(); estadoRobot = ROBOT_QUIETO; break;
      case 1: controlMotorA(180, false); controlMotorB(180, true);  estadoRobot = ROBOT_MOVIENDO; break;
      case 2: controlMotorA(180, true);  controlMotorB(180, false); estadoRobot = ROBOT_MOVIENDO; break;
      case 3: controlMotorA(150, false); controlMotorB(150, false); estadoRobot = ROBOT_MOVIENDO; break;
      case 4: controlMotorA(150, true);  controlMotorB(150, true);  estadoRobot = ROBOT_MOVIENDO; break;
    }
  } else if (tipo == 2) {
    moverRuedas((int8_t)a, (int8_t)b);
  }
}

void ejecutarMaquinaEstadosRobot(unsigned long ahora) {
  // 1. Prioridad Maxima: Watchdog de conexion con Raspberry Pi
  if (ahora - ultimoContactoI2C >= TIMEOUT_CONEXION_MS) {
    if (estadoRobot != ROBOT_SIN_CONEXION) {
      frenar();
      estadoRobot = ROBOT_SIN_CONEXION;
      DBG("%s\n", "[FSM ROBOT] Sin conexion I2C con RPi. Motores bloqueados.");
    }
    iniciarBusI2C_RPi();
    ultimoContactoI2C = ahora;
    return;
  }

  if (estadoRobot == ROBOT_SIN_CONEXION) {
    estadoRobot = ROBOT_QUIETO;
    DBG("%s\n", "[FSM ROBOT] Conexion I2C establecida -> Estado QUIETO.");
  }

  switch (estadoRobot) {
    case ROBOT_PARO_EMERGENCIA:
      frenar();
      break;

    case ROBOT_QUIETO:
    case ROBOT_MOVIENDO:
      procesarComandosPendientes();
      break;

    default:
      frenar();
      break;
  }
}

void actualizarRPM() {
  noInterrupts();
  long lecturaActualM1 = contadorM1, lecturaActualM2 = contadorM2;
  interrupts();

  long deltaM1 = lecturaActualM1 - prevM1;
  long deltaM2 = lecturaActualM2 - prevM2;
  prevM1 = lecturaActualM1;
  prevM2 = lecturaActualM2;

  sumaRPM_M1 += abs(((float)deltaM1 / PPR_IZQ) * 600.0);
  sumaRPM_M2 += abs(((float)deltaM2 / PPR_DER) * 600.0);
  contadorMuestras++;

  if (contadorMuestras >= 5) {
    reg_rpm_izq = (uint8_t)min(255.0f, sumaRPM_M1 / 5.0f);
    reg_rpm_der = (uint8_t)min(255.0f, sumaRPM_M2 / 5.0f);
    sumaRPM_M1 = 0;
    sumaRPM_M2 = 0;
    contadorMuestras = 0;
  }
}

// =====================================================================
// 9. [IR] MAQUINA DE ESTADOS DEL INFRARROJO (NO BLOQUEANTE)
// =====================================================================
inline bool hayIR() {
  return digitalRead(PIN_IR_RECEPTOR) == HIGH;
}

void cambiarIR(EstadoIR nuevo) {
  estadoIR = nuevo;
  DBG("[IR] Estado -> %s\n", NOMBRES_IR[nuevo]);
}

void reiniciarLector() {
  pulsosLeidos = 0;
  pulsoActivo = false;
  inicioPulso = 0;
  ultimoPulso = 0;
}

// Devuelve 0 si aun recibe, -1 si hay error, o el numero de pulsos recibidos
int leerRafaga(unsigned long ahora, bool luz) {
  if (luz && !pulsoActivo) {
    pulsoActivo = true;
    inicioPulso = ahora;
  }
  if (luz && pulsoActivo && ahora - inicioPulso > PULSO_MAX_MS) {
    return -1;                                   // Luz continua: no es una rafaga
  }
  if (!luz && pulsoActivo) {
    pulsoActivo = false;
    unsigned long ancho = ahora - inicioPulso;
    if (ancho >= PULSO_MIN_MS && ancho <= PULSO_MAX_MS) {
      pulsosLeidos++;
      ultimoPulso = ahora;
      if (pulsosLeidos > 9) return -1;
    } else if (ancho > 20) {
      return -1;                                 // Pulso deformado (los < 20 ms son ruido)
    }
  }
  if (!pulsoActivo && pulsosLeidos > 0 && ahora - ultimoPulso >= FIN_TRAMA_MS) {
    return pulsosLeidos;
  }
  return 0;
}

void apagarEmisor() {
  digitalWrite(PIN_IR_EMISOR, LOW);
  emisorEncendido = false;
}

void detenerPorIR() {
  frenar();
  if (estadoRobot == ROBOT_MOVIENDO) estadoRobot = ROBOT_QUIETO;
}

void irFallo(const char* motivo) {
  apagarEmisor();
  detenerPorIR();
  DBG("[IR][ERROR] %s Robot quieto hasta que la Raspberry reinicie el IR.\n", motivo);
  cambiarIR(IR_FALLO);
}

void iniciarSalida(const char* motivo) {
  apagarEmisor();
  hayOscuridad = false;
  DBG("%s\n", motivo);
  cambiarIR(IR_SALIDA);
}

void iniciarEnvio(unsigned long ahora) {
  pulsosEnviados = 0;
  codigoIR = pulsosPedidos;
  digitalWrite(PIN_IR_EMISOR, HIGH);
  emisorEncendido = true;
  tMarca = ahora;
  Serial.printf("[IR] Enviando %d pulsos (%s)\n",
                pulsosPedidos, NOMBRES_ESTACION[pulsosPedidos - 2]);
  cambiarIR(IR_TRANSMITIENDO);
}

void habilitarIR(bool activar) {
  apagarEmisor();
  reiniciarLector();
  pulsosPedidos = 0;
  hayOscuridad = false;
  irHabilitado = activar;
  estadoIR = IR_LIBRE;
  Serial.println(activar ? "[IR] Activado: vigilando faros de estaciones"
                         : "[IR] Desactivado");
}

// Pedir pulsos a la estacion (desde I2C o desde el Monitor Serie)
void pedirPulsos(uint8_t evento, uint8_t pulsos) {
  if (estadoIR != IR_FARO || evento != eventoIR || pulsosPedidos != 0) return;
  if (pulsos < 2 || pulsos > 7) {
    DBG("[IR] Pedido invalido (%d pulsos). Se ignora.\n", pulsos);
    return;
  }
  pulsosPedidos = pulsos;
  DBG("[IR] La Raspberry ordena preguntar por %s (%d pulsos)\n",
                NOMBRES_ESTACION[pulsos - 2], pulsos);
}

// Visto bueno para seguir (desde I2C o desde el Monitor Serie)
void confirmarSalida(uint8_t evento) {
  if (evento != eventoIR) return;
  if (estadoIR == IR_NO || estadoIR == IR_FIN) {
    iniciarSalida("[IR] Visto bueno de la Raspberry -> sigo avanzando");
  } else if (estadoIR == IR_FARO && pulsosPedidos == 0) {
    iniciarSalida("[IR] Sin estacion destino -> paso de largo");
  }
}

void atenderComandosIR() {
  uint32_t c = __atomic_exchange_n(&cmd_ir_habilitar, (uint32_t)0, __ATOMIC_SEQ_CST);
  if (c) habilitarIR((c & 0xFF) != 0);
  if (!irHabilitado) {
    cmd_ir_pedir = 0;
    cmd_ir_confirmar = 0;
    return;
  }
  c = __atomic_exchange_n(&cmd_ir_pedir, (uint32_t)0, __ATOMIC_SEQ_CST);
  if (c) pedirPulsos((c >> 8) & 0xFF, c & 0xFF);
  c = __atomic_exchange_n(&cmd_ir_confirmar, (uint32_t)0, __ATOMIC_SEQ_CST);
  if (c) confirmarSalida(c & 0xFF);
}

// Escribe en el Monitor Serie cada vez que cambia el receptor
void reportarCambioIR(bool luz) {
  if (luz == ultimoIR) return;
  ultimoIR = luz;
  DBG("[IR] %lu ms -> %s\n", millis(), luz ? "LUZ detectada (HIGH)" : "Sin luz (LOW)");
}

// Mide si la luz lleva 'minimo' ms apagada sin cortes
bool oscuridadDurante(unsigned long ahora, bool luz, unsigned long minimo) {
  if (luz) { hayOscuridad = false; return false; }
  if (!hayOscuridad) { hayOscuridad = true; tOscuridad = ahora; }
  return ahora - tOscuridad >= minimo;
}

void ejecutarMaquinaEstadosIR(unsigned long ahora) {
  bool luz = hayIR();
  reportarCambioIR(luz);
  atenderComandosIR();
  if (!irHabilitado) return;

  switch (estadoIR) {

    // Vigilando: apenas ve un faro, frena
    case IR_LIBRE:
      if (luz) {
        detenerPorIR();
        eventoIR = (eventoIR >= 255) ? 1 : eventoIR + 1;
        tInicioFaro = ahora;
        hayOscuridad = false;
        pulsosPedidos = 0;
        faroAnunciado = false;
        cambiarIR(IR_FARO);
      }
      break;

    // Quieto: confirma el faro y espera que la RPi diga que estacion buscar
    case IR_FARO:
      if (oscuridadDurante(ahora, luz, PARPADEO_MS)) {
        DBG("%s\n", "[IR] Falsa alarma: la luz desaparecio. Motores liberados.");
        cambiarIR(IR_LIBRE);
      } else if (luz && ahora - tInicioFaro >= FARO_MS) {
        // Solo se anuncia cuando el faro se mantiene 300 ms (los destellos no se imprimen)
        if (!faroAnunciado) {
          faroAnunciado = true;
          Serial.println("[IR] >>> SENAL DETECTADA: robot detenido en la estacion");
        }
        if (pulsosPedidos != 0) iniciarEnvio(ahora);
      }
      break;

    // Envia los pulsos: 200 ms encendido, 200 ms apagado
    case IR_TRANSMITIENDO:
      if (emisorEncendido) {
        if (ahora - tMarca >= PULSO_MS) {
          apagarEmisor();
          pulsosEnviados++;
          tMarca = ahora;
          Serial.printf("[IR]    pulso %d de %d enviado\n", pulsosEnviados, pulsosPedidos);
          if (pulsosEnviados >= pulsosPedidos) {
            esperandoApagado = true;
            hayOscuridad = false;
            DBG("[IR] %d pulsos enviados. Esperando que se apague el faro...\n", pulsosEnviados);
            cambiarIR(IR_RESPUESTA);
          }
        }
      } else if (ahora - tMarca >= PAUSA_MS) {
        digitalWrite(PIN_IR_EMISOR, HIGH);
        emisorEncendido = true;
        tMarca = ahora;
      }
      break;

    // Espera faro apagado y luego lee SI (9) o NO (8)
    case IR_RESPUESTA:
      if (esperandoApagado) {
        if (oscuridadDurante(ahora, luz, OSCURIDAD_MS)) {
          esperandoApagado = false;
          reiniciarLector();
          tInicioEspera = ahora;
          DBG("%s\n", "[IR] Faro apagado. Esperando respuesta: 8 = NO, 9 = SI");
        } else if (ahora - tMarca >= TIMEOUT_APAGADO_MS) {
          irFallo("El faro de la estacion no se apago.");
        }
      } else {
        int n = leerRafaga(ahora, luz);
        if (n == RESP_NO) {
          DBG("%s\n", "[IR] NO (8 pulsos): no es mi estacion. Espero visto bueno para seguir.");
          cambiarIR(IR_NO);
        } else if (n == RESP_SI) {
          DBG("%s\n", "[IR] SI (9 pulsos): es mi estacion. Quieto hasta el FIN...");
          reiniciarLector();
          cambiarIR(IR_ESPERA_FIN);
        } else if (n != 0) {
          DBG("[IR] Respuesta no valida (%d).\n", n);
          irFallo("Respuesta no valida de la estacion.");
        } else if (ahora - tInicioEspera >= TIMEOUT_RESPUESTA_MS) {
          irFallo("La estacion no respondio SI ni NO a tiempo.");
        }
      }
      break;

    // Quieto el tiempo que haga falta hasta recibir otros 9 pulsos
    case IR_ESPERA_FIN: {
      int n = leerRafaga(ahora, luz);
      if (n == RESP_SI) {
        DBG("%s\n", "[IR] FIN (otros 9 pulsos): carga/descarga terminada. Espero visto bueno.");
        cambiarIR(IR_FIN);
      } else if (n != 0) {
        if (n > 0) DBG("[IR] Llegaron %d pulsos; sigo esperando los 9 de FIN.\n", n);
        reiniciarLector();
      }
      break;
    }

    // Avanza ignorando el faro hasta dejar de verlo 1 s seguido
    case IR_SALIDA:
      if (oscuridadDurante(ahora, luz, SALIDA_MS)) {
        DBG("%s\n", "[IR] Fuera de la estacion. Vigilando la siguiente...");
        Serial.println("[IR] Esperando senal IR de una estacion...");
        cambiarIR(IR_LIBRE);
      }
      break;

    // IR_NO, IR_FIN: esperan el visto bueno (0x32)
    // IR_FALLO: espera que la RPi reinicie el IR (0x33)
    default:
      break;
  }
}

// =====================================================================
// 10. [IR] COMANDOS DEL MONITOR SERIE (pruebas sin Raspberry)
//   v      = ver el receptor ahora
//   2 a 7  = simular que la RPi pide esos pulsos (estando en FARO)
//   c      = simular el visto bueno de la RPi (seguir / pasar de largo)
//   i      = activar / desactivar el IR
// =====================================================================
void atenderSerial() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == 'v' || ch == 'V') {
      Serial.println(hayIR() ? "[IR] LUZ detectada (HIGH)" : "[IR] Sin luz (LOW)");
    } else if (ch >= '2' && ch <= '7') {
      pedirPulsos(eventoIR, ch - '0');
    } else if (ch == 'c' || ch == 'C') {
      confirmarSalida(eventoIR);
    } else if (ch == 'i' || ch == 'I') {
      habilitarIR(!irHabilitado);
    }
  }
}

// =====================================================================
// 11. SETUP Y PLANIFICADOR COOPERATIVO (LOOP)
// =====================================================================
void setup() {
  Serial.begin(115200);

  // Configurar TB6612FNG
  pinMode(pinSTBY, OUTPUT);
  pinMode(pinAIN1, OUTPUT); pinMode(pinAIN2, OUTPUT);
  pinMode(pinBIN1, OUTPUT); pinMode(pinBIN2, OUTPUT);
  ledcAttach(pinPWMA, freq, resolution);
  ledcAttach(pinPWMB, freq, resolution);
  digitalWrite(pinSTBY, HIGH);
  frenar();

  // Configurar Encoders
  pinMode(encoderM1_A, INPUT_PULLUP); pinMode(encoderM1_B, INPUT_PULLUP);
  pinMode(encoderM2_A, INPUT_PULLUP); pinMode(encoderM2_B, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(encoderM1_A), ISR_EncoderM1, RISING);
  attachInterrupt(digitalPinToInterrupt(encoderM2_A), ISR_EncoderM2, RISING);

  // Configurar pin XSHUT del Laser
  pinMode(LASER_XSHUT, OUTPUT);
  digitalWrite(LASER_XSHUT, LOW);

  // [IR] Par infrarrojo
  pinMode(PIN_IR_EMISOR, OUTPUT);
  digitalWrite(PIN_IR_EMISOR, LOW);
  pinMode(PIN_IR_RECEPTOR, INPUT);   // Pull-down externo de 10k a GND
  ultimoIR = hayIR();

  // Iniciar I2C Esclavo con Raspberry Pi 5
  iniciarBusI2C_RPi();
  ultimoContactoI2C = millis();
  DBG("%s\n", "Sistema M.A.V.I iniciado con Arquitectura de Maquina de Estados + IR.");
  DBG("%s\n", "[IR] TX GPIO2 | RX GPIO1 | HIGH = luz. Comandos: v, 2-7, c, i");
  Serial.println("[IR] Esperando senal IR de una estacion...");
}

void loop() {
  unsigned long ahora = millis();

  atenderSerial();

  // TAREA 0 (Inmediata): IR primero, para frenar antes de aplicar cualquier orden
  ejecutarMaquinaEstadosIR(ahora);

  // TAREA 1 (Inmediata): Maquina de Estados del Robot y Motores
  ejecutarMaquinaEstadosRobot(ahora);

  // TAREA 2 (Cada 50 ms = 20 Hz): Maquina de Estados del Sensor Laser
  if (ahora - tTareaLaser >= 50) {
    tTareaLaser = ahora;
    ejecutarMaquinaEstadosLaser(ahora);
  }

  // TAREA 3 (Cada 100 ms = 10 Hz): Calculo de Odometria (RPM)
  if (ahora - tTareaRPM >= 100) {
    tTareaRPM = ahora;
    actualizarRPM();
  }

  // TAREA 4 (Cada 1000 ms = 1 Hz): Diagnostico por Monitor Serie
  if (ahora - tTareaDebug >= 1000) {
    tTareaDebug = ahora;
    DBG("[ESTADO] Robot:%d | LaserFSM:%d | Dist:%dmm | RPM_I:%d RPM_D:%d | IR:%s %s | ErrChk:%d\n",
                  estadoRobot, estadoLaser, reg_distancia, reg_rpm_izq, reg_rpm_der,
                  irHabilitado ? NOMBRES_IR[estadoIR] : "OFF",
                  hayIR() ? "(LUZ)" : "(sin luz)", erroresChecksum);
  }
}

