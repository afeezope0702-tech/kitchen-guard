# Kitchen Guard

Calls you back to the kitchen if you are away when your food is nearly ready.

## The problem
People get distracted while cooking, and food burns unnoticed.

## How it works
1. Enter the total cooking time and how long the alarm should ring, then press **Start**.
2. Click 4 points around your cooking area.
3. The app checks the webcam for a person in that area.
4. The alarm can start 2 minutes before the food is ready (for times under 4 minutes, halfway through). The camera window shows this time.
5. If you are away then, it plays a sound and speaks. It stops when you return or when the ring time ends.

## Setup
You need Windows, Python and a webcam.

    pip install ultralytics
    python kitchen_guard.py

The first run needs internet to download the model.

## Keys
| Key | Action |
|---|---|
| k | Add 5 minutes |
| c | Redraw the 4 points |
| r | New dish |
| q | Quit |

## AI and tools
A pretrained YOLOv8n model (Ultralytics, AGPL-3.0) detects people. Built with Python, OpenCV and Tkinter, with help from an AI assistant on the code.

## Limitations
This is a prototype. It does not detect fire, smoke or gas, and it must not replace watching your stove. The laptop must be within hearing distance.
