# HAIRPIN GUARD

**A Low-Cost Warning System for Blind Hairpin Bends**

Team MERIDIAN LABS | PanIIT & CoERS, IIT Madras Road Safety Hackathon 2027

## 1\. Theme and problem

**Theme:** 01 - Safer Speeds on Rural Roads and Highways.

**Problem:** On a blind hairpin bend, a driver cannot see vehicles or animals coming around the curve, so there is little time to slow down. The organisers' theme statement says rural areas accounted for 70.8% of road deaths in 2024 and over-speeding was linked to about 70% of crashes.

**Who is at risk:** Drivers and riders on hilly and rural roads, and animals that cross at bends, especially where visibility is poor.



## 2\. Solution overview

HAIRPIN GUARD is a low-cost proof of concept that warns a driver before a blind bend. A radar detects an approaching vehicle and its speed. A camera detects animals. A warning then appears on an OLED, an LCD and amber and red LEDs. Every event is logged, and a summary script builds a report so a road authority could see which bends have the most animal and overspeed events.

Intended users: drivers on the approach to a bend, and road authorities who review the logs.



## 3\. How it works

* The HLK-LD2450 radar reads vehicle position and speed and sends it to the Raspberry Pi Pico W over UART. Readings below 15 cm/s are filtered out.
* A laptop webcam runs YOLOv8n to detect animals in the frame.
* The Pico W compares the speed with the overspeed threshold and drives the OLED, the LCD and the amber and red LEDs.
* Events are saved to a CSV log. `summary.py` turns the log into `report.html` and `summary\_chart.png`.

## Files
- main.py – Pico W firmware (radar reading, OLED, LCD, LEDs)
- ssd1306.py, lcd_api.py, machine_i2c_lcd.py – display drivers
- laptop_new.py – laptop program (YOLOv8n camera detection, serial link, logs)
- yolov8n.onnx – YOLOv8n model file
- summary.py – builds the summary report and chart
- report.html, summary_chart.png – sample summary report and chart
- events_20261220_100840.csv – event log from the radar bench test
- bench_test_notes.md – bench test notes
- pin_diagram.png – wiring diagram
- parts_list.docx – parts list
- requirements.txt – Python packages



### Pin connections

|Part|Pico W pins|
|-|-|
|Radar (UART0)|GP0, GP1|
|OLED (I2C, address 0x3C)|GP4, GP5|
|LCD (I2C, address 0x27)|GP6, GP7|
|Amber LED|GP10|
|Red LED|GP11|

The LEDs use 220 ohm resistors, and all modules share a common ground. See `pin_diagram.png`.





## 4. Setup and run

1. Connect the hardware as shown in the pin table. Copy `main.py`, `ssd1306.py`, `lcd_api.py` and `machine_i2c_lcd.py` to the Pico W.
2. Install the Python packages the laptop script needs (OpenCV, ONNX Runtime, NumPy and PySerial):
       pip install -r requirements.txt

3. Keep `laptop_new.py` and `yolov8n.onnx` in the same folder, then run:


Events are saved in a `logs` folder, which the script creates, as `events_<date>_<time>.csv`.

4. Build the report from a log file:

python summary.py events_<date>_<time>.csv

This creates `report.html` and `summary_chart.png`.
  
## 5\. Components and cost

|Component|Cost (Rs)|
|-|-|
|HLK-LD2450 radar|1,300|
|Raspberry Pi Pico W|750|
|0.96-inch OLED|100|
|16x2 I2C LCD|120|
|Amber and red LEDs, 220 ohm resistors|10|
|Dot board and wires|20|
|**Total**|**2,300**|

Prototype parts cost, including parts already owned. Excludes solder, enclosure, power system, installation and maintenance. The laptop webcam is used for the camera.

Software and models: YOLOv8n (exported to ONNX), ONNX Runtime, OpenCV and Python.



## 6\. Results

**Test conditions:** an indoor bench test with a scaled model, not a real road. The radar readings were real HLK-LD2450 readings. Lab temperature stayed under 45 C. Animal alerts came from animal images and toys shown to the camera.

**Latest run:** 27 log rows, 7 animal alerts, 11 vehicle events and 6 overspeed events. The highest speed logged was 1.7 km/h, with an average overspeed reading of 1.0 km/h. The average animal presence was 6.7 s. These are event counts, not distinct vehicles.

**Overspeed threshold:** set to 1 km/h so the alert logic would trigger during the demo. A real deployment would use the road's speed limit.

**Where it fails or is untested:**

* It has not been tested on a real road or at real vehicle speeds.
* It has not been tested at night, in rain or in fog.
* No accuracy figures for radar or animal detection have been measured.
* Animal detection runs on a laptop, so it is not yet a standalone roadside unit.
* The camera has been tested only on images and toys, not on live animals.

No claim is made that the system reduces crashes.



## 7\. Feasibility and scalability

* **Feasible:** every part is common and low cost, and the build needs no specialised equipment.
* **Scalable:** each bend needs one unit, and the logs and summary script rank sites by animal and overspeed events.
* **Planned:** a two-radar setup to cover both directions, an edge camera with night capability, and solar power for remote roads.
* **Not yet costed:** enclosure, power, installation and maintenance.



## 8\. Demo and pitch links

* Demo video (max 2 min): https://drive.google.com/file/d/1hI1KTRjNFGjdCaLIi5LI-kH6V2OHkGPJ/view?usp=sharing
* Pitch deck: https://drive.google.com/file/d/1VE5hFaJhtTk-iykQ8CDV8CrNZtZT59re/view?usp=sharing



## 9\. Team

* Saniya Symon - software (YOLO, serial, logs)
* Sundareshwari M - software (Pico firmware, displays)
* Nikshitha R - hardware (circuit assembly and testing)
* Vivekaa S - hardware (radar integration, component planning, documentation)

