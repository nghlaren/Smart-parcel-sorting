// gate_controller.ino
// Điều khiển 2 servo gạt bưu kiện + băng chuyền qua Serial
// Servo 1 (pin 9)  → gạt 1: hình dáng không đạt
// Servo 2 (pin 10) → gạt 2: màu không đạt
// Băng chuyền: IN1=pin 6, IN2=pin 7 (L298N)

#include <Servo.h>

// ── Cấu hình servo ────────────────────────────────────────
#define SERVO1_PIN     9
#define SERVO2_PIN     10

#define ANGLE_REST1     0    // độ nghỉ
#define ANGLE_REST2     45    // độ nghỉ

#define ANGLE_GATE1     45   // độ gạt
#define ANGLE_GATE2    0   // độ gạt

#define HOLD_TIME      4000 // ms giữ ở vị trí gạt

// ── Cấu hình băng chuyền (L298N) ─────────────────────────
#define CONVEYOR_IN1   6
#define CONVEYOR_IN2   7

#define STOP_TIME      1500 // ms dừng băng chuyền khi có vật

// ── Khởi tạo ──────────────────────────────────────────────
Servo servo1;
Servo servo2;

bool gate1_active = false;
bool gate2_active = false;
unsigned long gate1_time = 0;
unsigned long gate2_time = 0;

bool conveyor_stopped = false;
unsigned long conveyor_stop_time = 0;

// ── Hàm băng chuyền ───────────────────────────────────────
void conveyorRun() {
  digitalWrite(CONVEYOR_IN1, HIGH);
  digitalWrite(CONVEYOR_IN2, LOW);
}

void conveyorStop() {
  digitalWrite(CONVEYOR_IN1, LOW);
  digitalWrite(CONVEYOR_IN2, LOW);
}

// ── Setup ─────────────────────────────────────────────────
void setup() {
  Serial.begin(9600);

  servo1.attach(SERVO1_PIN);
  servo2.attach(SERVO2_PIN);

  pinMode(CONVEYOR_IN1, OUTPUT);
  pinMode(CONVEYOR_IN2, OUTPUT);

  // Về vị trí nghỉ khi khởi động
  servo1.write(ANGLE_REST1);
  servo2.write(ANGLE_REST2);
  // Băng chuyền tắt khi khởi động — chờ lệnh START_CONVEYOR từ Pi
  conveyorStop();

  Serial.println("READY");
}

// ── Loop ──────────────────────────────────────────────────
void loop() {
  // Đọc lệnh từ Serial
  if (Serial.available() > 0) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    if (cmd == "START_CONVEYOR") {
      conveyorRun();
      conveyor_stopped = false;
      Serial.println("CONVEYOR_RUN");
    }
    else if (cmd == "STOP_CONVEYOR") {
      conveyorStop();
      conveyor_stopped = false;   // hủy auto-resume nếu đang pending
      Serial.println("CONVEYOR_STOP");
    }
    else if (cmd == "GATE1") {
      servo1.write(ANGLE_GATE1);
      gate1_active = true;
      gate1_time   = millis();
      Serial.println("GATE1_OK");
    }
    else if (cmd == "GATE2") {
      servo2.write(ANGLE_GATE2);
      gate2_active = true;
      gate2_time   = millis();
      Serial.println("GATE2_OK");
    }
    else if (cmd == "STOP") {
      // Dừng băng chuyền 1.5s để camera quét
      conveyorStop();
      conveyor_stopped   = true;
      conveyor_stop_time = millis();
      Serial.println("STOP_OK");
    }
    else if (cmd == "RESET") {
      servo1.write(ANGLE_REST1);
      servo2.write(ANGLE_REST2);
      gate1_active = false;
      gate2_active = false;
      conveyorStop();             // reset → băng chuyền tắt, chờ START lại
      conveyor_stopped = false;
      Serial.println("RESET_OK");
    }
    else if (cmd == "PING") {
      Serial.println("PONG");
    }
  }

  unsigned long now = millis();

  // Tự động về vị trí nghỉ sau HOLD_TIME
  if (gate1_active && (now - gate1_time >= HOLD_TIME)) {
    servo1.write(ANGLE_REST1);
    gate1_active = false;
    Serial.println("GATE1_DONE");
  }

  if (gate2_active && (now - gate2_time >= HOLD_TIME)) {
    servo2.write(ANGLE_REST2);
    gate2_active = false;
    Serial.println("GATE2_DONE");
  }

  // Tự động chạy lại băng chuyền sau STOP_TIME
  if (conveyor_stopped && (now - conveyor_stop_time >= STOP_TIME)) {
    conveyorRun();
    conveyor_stopped = false;
    Serial.println("CONVEYOR_RUN");
  }
}
