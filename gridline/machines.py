"""Discrete physical state and sensors for the three local machinery models."""


class Garage:
    inputs = {"Entry pulse": 1, "Exit pulse": 1, "Waiting": 1}
    outputs = {"Permit": 1, "Segments": 7}
    buttons = ("Arrival", "Departure")
    capacity = 8

    def __init__(self):
        self.parked = self.waiting = self.leaving = 0
        self.enter = self.exit = 0
        self.permit = self.last = False
        self.segments = None

    def sensors(self):
        return dict(zip(self.inputs, [self.enter, self.exit, bool(self.waiting)], strict=True))

    def trigger(self, key):
        if key == "Arrival":
            self.waiting += 1
        if key == "Departure" and self.leaving < self.parked:
            self.leaving += 1

    def tick(self, pins):
        self.segments = pins["Segments"]
        self.last = self.permit
        self.permit = pins["Permit"] == 1 and self.parked < self.capacity
        self.enter = self.exit = 0
        if self.leaving:
            self.exit = 1
            self.leaving -= 1
            self.parked -= 1
            return "Exit detected · count updates on next edge"
        if self.waiting and self.permit:
            self.enter = 1
            self.parked += 1
            self.waiting -= 1
            return "Entry detected · count updates on next edge"
        if self.waiting:
            return "Entry held · " + ("physical limit" if self.parked == 8 else "no permission")
        return "Ready for arrivals"


class Lift:
    inputs = {"Calls": 4, "Served": 4, "Floor": 2, "Door open": 1}
    outputs = {"Up": 1, "Down": 1, "Open": 1}
    buttons = ("L1", "L2", "L3", "L4")

    def __init__(self):
        self.floor = self.calls = self.served = 0
        self.open = False
        self.last = 0

    def sensors(self):
        return {
            "Calls": self.calls,
            "Served": self.served,
            "Floor": self.floor,
            "Door open": self.open,
        }

    def trigger(self, key):
        self.calls |= 1 << self.buttons.index(key)

    def tick(self, pins):
        self.calls = self.served = 0
        self.last = self.floor
        if None in pins.values() or sum(pins.values()) > 1:
            return "Interlock · invalid direction or door command"
        if self.open:
            self.open = False
            return "Closing doors"
        if pins["Open"]:
            self.open = True
            self.served = 1 << self.floor
            return "Doors open · L" + str(self.floor + 1)
        target = self.floor + pins["Up"] - pins["Down"]
        if not 0 <= target < 4:
            return "Travel limit reached"
        if self.floor == target:
            return "Idle · doors closed"
        self.floor = target
        return "Ascending" if pins["Up"] else "Descending"


class Railway:
    inputs = {"Approach": 1, "Track busy": 1, "Gate down": 1, "Road busy": 1}
    outputs = {"Lower": 1, "Warning": 1}
    buttons = ("Dispatch train", "Add car")

    def __init__(self):
        self.train = -1
        self.gate = self.trains = self.passed = 0
        self.queue = 2
        self.car = 0
        self.light = False
        self.last_gate = 0
        self.last_train = -1
        self.last_car = 0

    def sensors(self):
        return {
            "Approach": 0 <= self.train < 4,
            "Track busy": 4 <= self.train <= 8,
            "Gate down": self.gate == 2,
            "Road busy": self.car > 0,
        }

    def trigger(self, key):
        if key == "Dispatch train":
            if self.train < 0:
                self.train = 0
            else:
                self.trains += 1
        else:
            self.queue += 1

    def tick(self, pins):
        self.last_car, self.last_gate, self.last_train = self.car, self.gate, self.train
        busy = 4 <= self.train <= 8
        self.light = pins["Warning"] == 1
        unsafe = None in pins.values() or (
            0 <= self.train <= 8 and not (pins["Lower"] and self.light)
        )
        lower = pins["Lower"] != 0 or busy
        self.gate = max(0, min(2, self.gate + (1 if lower else -1)))
        if self.car:
            self.car = (self.car + 1) % 4
            if not self.car:
                self.passed += 1
        elif self.queue and not (self.gate or self.light or busy or unsafe):
            self.queue -= 1
            self.car = 1
        if self.train == 3 and (self.gate < 2 or self.car or unsafe):
            return "Train held · crossing unprotected"
        if self.train >= 0:
            self.train += 1
            if self.train > 10:
                self.train = 0 if self.trains else -1
                self.trains = max(0, self.trains - 1)
        return (
            "Unsafe command · road blocked"
            if unsafe
            else "Protected crossing"
            if lower
            else "Road released"
        )


MACHINES = {"Garage": Garage, "Elevator": Lift, "Railway": Railway}
