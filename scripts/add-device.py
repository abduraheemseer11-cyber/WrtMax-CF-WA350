#!/usr/bin/env python3
"""Add COMFAST CF-WA350 to OpenWrt 23.05.3 (kernel 5.15, swconfig).

The base is the in-tree CF-E375AC (same SoC, switch and flash layout).
LED and reset button GPIOs are read from the pending CF-WA350 device tree.
"""
import pathlib
import re
import sys

top = pathlib.Path(sys.argv[1])
pr = pathlib.Path(sys.argv[2]).read_text()
ath79 = top / "target/linux/ath79"


def block(text, name):
    """Return (start, end) of the node called `name`, or None."""
    m = re.search(r"^[ \t]*(?:\w+:[ \t]*)?%s[ \t]*\{" % re.escape(name), text, re.M)
    if not m:
        return None
    depth = 0
    for i in range(m.end() - 1, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return m.start(), text.index(";", i) + 1
    return None


# --- Device tree ---
base = ath79 / "dts/qca9563_comfast_cf-e375ac.dts"
if not base.exists():
    sys.exit("CF-E375AC device tree not found in this source tree")
dts = base.read_text().replace("cf-e375ac", "cf-wa350").replace("CF-E375AC", "CF-WA350")

leds = []
span = block(pr, "leds")
if span:
    body = pr[span[0]:span[1]]
    for name, inner in re.findall(r"([\w-]+)\s*\{([^{}]*)\}", body):
        gpio = re.search(r"\bgpios\s*=\s*<&gpio\s+[^>]+>", inner)
        if gpio:
            leds.append((name, gpio.group(0)))
if not leds:
    print("::warning::No LED GPIOs found, building without LEDs")

button = "gpios = <&gpio 2 GPIO_ACTIVE_LOW>"
m = re.search(r"\bgpios\s*=\s*<&gpio\s+2\s+\w+>", pr)
if m:
    button = m.group(0)

for node in ("leds", "keys"):
    span = block(dts, node)
    if span:
        dts = dts[:span[0]] + dts[span[1]:]
dts = re.sub(r"^[ \t]*led-(?:boot|failsafe|running|upgrade)[ \t]*=.*\n", "", dts, flags=re.M)

extra = "\n/ {\n"
if leds:
    extra += "\taliases {\n"
    for alias in ("boot", "failsafe", "running", "upgrade"):
        extra += "\t\tled-%s = &wa350_led0;\n" % alias
    extra += "\t};\n\n\tleds {\n\t\tcompatible = \"gpio-leds\";\n"
    for i, (name, gpio) in enumerate(leds):
        label = re.sub(r"^led[-_]", "", name)
        extra += "\n\t\twa350_led%d: wa350-%d {\n\t\t\tlabel = \"%s\";\n\t\t\t%s;\n\t\t};\n" % (i, i, label, gpio)
    extra += "\t};\n\n"
extra += """\tkeys {
\t\tcompatible = "gpio-keys";

\t\treset {
\t\t\tlabel = "reset";
\t\t\tlinux,code = <KEY_RESTART>;
\t\t\t%s;
\t\t\tdebounce-interval = <60>;
\t\t};
\t};
};
""" % button

if "&pinmux" not in dts:
    span = block(pr, "&pinmux")
    if span:
        extra += "\n" + pr[span[0]:span[1]] + "\n"

(ath79 / "dts/qca9563_comfast_cf-wa350.dts").write_text(dts + extra)

# --- Image definition ---
with (ath79 / "image/generic.mk").open("a") as f:
    f.write("""
define Device/comfast_cf-wa350
  SOC := qca9563
  DEVICE_VENDOR := COMFAST
  DEVICE_MODEL := CF-WA350
  DEVICE_PACKAGES := kmod-ath10k-ct ath10k-firmware-qca9888-ct -uboot-envtools
  IMAGE_SIZE := 16000k
endef
TARGET_DEVICES += comfast_cf-wa350
""")

# --- Network: both switch ports are LAN ---
net = ath79 / "generic/base-files/etc/board.d/02_network"
text, n = re.subn(
    r'(case "\$board" in\n)',
    r'\1\tcomfast,cf-wa350)\n\t\tucidef_add_switch "switch0" \\\n'
    r'\t\t\t"0@eth0" "1:lan" "2:lan"\n\t\t;;\n',
    net.read_text(), count=1)
if n != 1:
    sys.exit("Could not patch 02_network")
net.write_text(text)

# --- Wi-Fi calibration data: same location as CF-E375AC ---
found = 0
for path in (ath79 / "generic/base-files/etc/hotplug.d/firmware").iterdir():
    text = path.read_text()
    text, n = re.subn(r"^([ \t]*)(comfast,cf-e375ac)(?=[|)])",
                      r"\1comfast,cf-wa350|\\\n\1\2", text, flags=re.M)
    if n:
        path.write_text(text)
        found += n
print("Calibration entries patched:", found)
