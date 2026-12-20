from machine import Pin, I2C, UART
import time, sys, select

try:
    import ssd1306
except ImportError:
    ssd1306 = None
    print("ssd1306 library missing")

USE_RADAR = True        # radar standalone test passed
OVERSPEED_KMH = 1       # scaled-down demo threshold (~28 cm/s)
MIN_SPEED_CMS = 15      # ignore radar noise below this speed
ANIMAL_TIMEOUT = 3000   # ms without 'C' before animal alert clears
VEHICLE_HOLD = 1000     # ms to keep vehicle alert after last detection
OVER_HOLD = 800         # ms to keep overspeed alert after last fast reading

amber = Pin(10, Pin.OUT)
red = Pin(11, Pin.OUT)
amber.value(0); red.value(0)

class LCD:
    def __init__(self, i2c, addr):
        self.i2c = i2c; self.addr = addr
        for b in (0x33, 0x32, 0x28, 0x0C, 0x06, 0x01):
            self.cmd(b)
        time.sleep_ms(5)
    def _w(self, d):
        self.i2c.writeto(self.addr, bytes([d | 0x08]))
    def _pulse(self, d):
        self._w(d | 0x04); time.sleep_us(50)
        self._w(d & ~0x04); time.sleep_us(50)
    def _send(self, v, mode):
        self._pulse((v & 0xF0) | mode)
        self._pulse(((v << 4) & 0xF0) | mode)
    def cmd(self, v):
        self._send(v, 0)
        if v in (0x01, 0x02): time.sleep_ms(2)
    def line(self, row, text):
        self.cmd(0x80 | (0x40 * row))
        for ch in (text + " " * 16)[:16]:
            self._send(ord(ch), 1)

i2c0 = I2C(0, sda=Pin(4), scl=Pin(5), freq=400000)
i2c1 = I2C(1, sda=Pin(6), scl=Pin(7), freq=100000)
print("I2C0 scan:", [hex(a) for a in i2c0.scan()])
print("I2C1 scan:", [hex(a) for a in i2c1.scan()])

oled = None
if ssd1306:
    try:
        oled = ssd1306.SSD1306_I2C(128, 64, i2c0, 0x3C)
    except Exception as e:
        print("OLED init error:", e)

lcd = None
try:
    lcd = LCD(i2c1, 0x27)
except Exception as e:
    print("LCD init error:", e)

def oled_text(l1, l2="", l3=""):
    if not oled: return
    try:
        oled.fill(0)
        oled.text(l1, 0, 8); oled.text(l2, 0, 28); oled.text(l3, 0, 48)
        oled.show()
    except Exception as e:
        print("OLED error:", e)

def lcd_text(a, b=""):
    if not lcd: return
    try:
        lcd.line(0, a); lcd.line(1, b)
    except Exception as e:
        print("LCD error:", e)

def box(x, y, w, h, c=1):
    oled.rect(x, y, w, h, c, True)

def show_cow():
    if oled:
        try:
            oled.fill(0)
            box(20, 20, 64, 24)
            box(84, 14, 24, 20)
            oled.line(86, 14, 82, 6, 1)
            oled.line(106, 14, 110, 6, 1)
            box(110, 18, 6, 4)
            box(97, 20, 2, 2, 0)
            box(102, 29, 5, 4, 0)
            for lx in (24, 40, 60, 76):
                box(lx, 44, 6, 16)
            oled.line(20, 22, 12, 34, 1)
            box(10, 34, 4, 6)
            box(36, 26, 10, 8, 0)
            box(58, 32, 12, 8, 0)
            oled.show()
        except Exception as e:
            print("OLED error:", e)
    lcd_text("CATTLE AHEAD", "SLOW DOWN")

radar = None
if USE_RADAR:
    radar = UART(0, baudrate=256000, tx=Pin(0), rx=Pin(1), rxbuf=512)
buf = bytearray()

def s16(raw):
    v = raw & 0x7FFF
    return v if raw & 0x8000 else -v

def read_radar():
    global buf
    n = radar.any()
    if n:
        buf += radar.read(n)
    best = None
    while True:
        i = buf.find(b"\xAA\xFF\x03\x00")
        if i < 0:
            buf = buf[-3:]
            break
        if len(buf) - i < 30:
            buf = buf[i:]
            break
        fr = buf[i:i + 30]
        buf = buf[i + 30:]
        if fr[28] != 0x55 or fr[29] != 0xCC:
            continue
        for t in range(3):
            o = 4 + t * 8
            x = s16(fr[o] | fr[o + 1] << 8)
            y = s16(fr[o + 2] | fr[o + 3] << 8)
            sp = s16(fr[o + 4] | fr[o + 5] << 8)
            if (x == 0 and y == 0) or abs(sp) < MIN_SPEED_CMS:
                continue
            kmh = abs(sp) * 0.036
            if best is None or kmh > best:
                best = kmh
    if len(buf) > 200:
        buf = bytearray()
    return best

poll = select.poll()
poll.register(sys.stdin, select.POLLIN)

animal = False
last_c = 0
vehicle_until = 0
over_until = 0
speed = 0.0
last_state = None
last_print = 0
last_rad = 0

oled_text("HAIRPIN GUARD", "STARTING...")
lcd_text("HAIRPIN GUARD", "READY")
time.sleep(1)

while True:
    now = time.ticks_ms()

    while poll.poll(0):
        ch = sys.stdin.read(1)
        if ch == "C":
            animal = True; last_c = now
        elif ch == "N":
            animal = False
        elif ch == "V":
            speed = 0.5
            vehicle_until = time.ticks_add(now, 3000)
            print("LOG:RADAR speed=%d" % int(speed / 0.036))
        elif ch == "O":
            speed = 20.0
            vehicle_until = time.ticks_add(now, 3000)
            print("LOG:RADAR speed=%d" % int(speed / 0.036))
    if animal and time.ticks_diff(now, last_c) > ANIMAL_TIMEOUT:
        animal = False

    if radar:
        r = read_radar()
        if r is not None:
            speed = r
            vehicle_until = time.ticks_add(now, VEHICLE_HOLD)
            if time.ticks_diff(now, last_rad) > 500:
                last_rad = now
                print("LOG:RADAR speed=%d" % int(r / 0.036))
    vehicle = time.ticks_diff(vehicle_until, now) > 0
    if not vehicle:
        speed = 0.0
    if vehicle and speed > OVERSPEED_KMH:
        over_until = time.ticks_add(now, OVER_HOLD)
    over = time.ticks_diff(over_until, now) > 0

    amber.value(1 if ((animal or vehicle) and not over) else 0)
    red.value((now // 200) % 2 if over else 0)

    if over: state = "over"
    elif animal: state = "animal"
    elif vehicle: state = "vehicle"
    else: state = "clear"

    if state != last_state:
        last_state = state
        print("LOG:STATE", {"over": "OVERSPEED", "animal": "ANIMAL",
                            "vehicle": "VEHICLE", "clear": "CLEAR"}[state])
        if state == "animal":
            show_cow()
        elif state == "over":
            oled_text("OVERSPEED!", "SLOW DOWN")
            lcd_text("OVERSPEED", "SLOW DOWN")
        elif state == "vehicle":
            oled_text("VEHICLE", "COMING")
            lcd_text("VEHICLE COMING", "DRIVE CAREFUL")
        else:
            oled_text("ROAD CLEAR")
            lcd_text("ROAD CLEAR", "")

    if state in ("over", "vehicle") and time.ticks_diff(now, last_print) > 500:
        last_print = now
        lcd_text("SPEED %d km/h" % int(speed), "OVERSPEED" if over else "VEHICLE")

    time.sleep_ms(20)	
