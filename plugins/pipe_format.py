"""Example trusted plugin. Parses SENSOR|name|value packets."""
def parse(line):
    parts = line.strip().split("|")
    if len(parts) != 3 or parts[0] != "SENSOR":
        return None
    try:
        return {parts[1]: float(parts[2])}
    except ValueError:
        return None
